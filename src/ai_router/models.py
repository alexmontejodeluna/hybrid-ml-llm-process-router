"""Tier implementations: Normalized Cache, Rule Engine, Calibrated TF-IDF Logistic ML, Small & Frontier LLMs."""

from __future__ import annotations

import hashlib
import json
import math
import random
import re
import time
import urllib.request
from collections import OrderedDict
from dataclasses import dataclass
from typing import Protocol

import numpy as np

from ai_router.dataset import DEPARTMENTS, ProcessRequest, normalize_text


class NormalizedCache:
    """Exact normalized-text LRU cache with TTL (Tier 0)."""

    def __init__(self, max_items: int = 2048, ttl_seconds: float = 3600.0) -> None:
        self.max_items = max_items
        self.ttl_seconds = ttl_seconds
        self._store: OrderedDict[str, tuple[str, float, float]] = OrderedDict()
        self.hits = 0
        self.misses = 0

    def get(self, text: str) -> tuple[str, float] | None:
        key = normalize_text(text)
        entry = self._store.get(key)
        if entry is None:
            self.misses += 1
            return None
        dept, conf, ts = entry
        if (time.time() - ts) > self.ttl_seconds:
            del self._store[key]
            self.misses += 1
            return None
        self._store.move_to_end(key)
        self.hits += 1
        return dept, conf

    def put(self, text: str, department: str, confidence: float) -> None:
        key = normalize_text(text)
        self._store[key] = (department, confidence, time.time())
        self._store.move_to_end(key)
        while len(self._store) > self.max_items:
            self._store.popitem(last=False)

    def clear(self) -> None:
        self._store.clear()
        self.hits = 0
        self.misses = 0


class RuleEngine:
    """Deterministic regex rule engine for high-precision operational tags (Tier 1)."""

    _RULES: list[tuple[str, re.Pattern[str]]] = [
        ("it_ops", re.compile(r"\[(?:SSO-RESET|P1-INCIDENT|VPN-TOKEN)\]", re.IGNORECASE)),
        ("finance_ap", re.compile(r"\[(?:AP-INVOICE|VAT-RECON|EXPENSE-BATCH)\]", re.IGNORECASE)),
        ("hr_people", re.compile(r"\[(?:PAYROLL-SLIP|ONBOARD-FTE|LEAVE-REQ)\]", re.IGNORECASE)),
        ("procurement", re.compile(r"\[(?:PO-APPROVAL|VENDOR-RFQ|CAPEX-REQ)\]", re.IGNORECASE)),
        ("legal_compliance", re.compile(r"\[(?:GDPR-DSAR|NDA-REVIEW|DPA-AUDIT)\]", re.IGNORECASE)),
    ]

    def predict(self, text: str) -> tuple[str, float] | None:
        for dept, pat in self._RULES:
            if pat.search(text):
                return dept, 1.0
        return None


_TOKEN_RE = re.compile(r"[a-z0-9_]+")


def _extract_ngrams(text: str) -> list[str]:
    tokens = _TOKEN_RE.findall(text.lower())
    grams = list(tokens)
    grams.extend(f"{tokens[i]}_{tokens[i + 1]}" for i in range(len(tokens) - 1))
    return grams


def compute_ece(probs: np.ndarray, y_true: np.ndarray, n_bins: int = 10) -> float:
    """Expected Calibration Error (ECE) on predicted max probabilities."""
    confidences = np.max(probs, axis=1)
    preds = np.argmax(probs, axis=1)
    correct = (preds == y_true).astype(float)
    bins = np.linspace(0.0, 1.0, n_bins + 1)
    ece = 0.0
    n = len(y_true)
    for lo, hi in zip(bins[:-1], bins[1:]):
        if hi == 1.0:
            mask = (confidences >= lo) & (confidences <= hi)
        else:
            mask = (confidences >= lo) & (confidences < hi)
        if np.any(mask):
            ece += (np.sum(mask) / n) * abs(float(np.mean(correct[mask])) - float(np.mean(confidences[mask])))
    return round(float(ece), 4)


def _softmax(logits: np.ndarray) -> np.ndarray:
    shifted = logits - np.max(logits, axis=1, keepdims=True)
    exp = np.exp(shifted)
    return exp / np.sum(exp, axis=1, keepdims=True)


class CalibratedTfidfLogistic:
    """Pure-NumPy TF-IDF + L2 Multinomial Logistic Regression + Temperature Scaling (Tier 2)."""

    def __init__(self, max_features: int = 2500, l2_reg: float = 0.25) -> None:
        self.max_features = max_features
        self.l2_reg = l2_reg
        self.classes = list(DEPARTMENTS)
        self.vocab: dict[str, int] = {}
        self.idf: np.ndarray = np.array([])
        self.W: np.ndarray = np.array([])
        self.b: np.ndarray = np.array([])
        self.temperature: float = 1.0
        self.ece_before_cal: float = 0.0
        self.ece_after_cal: float = 0.0

    def _fit_vectorizer(self, texts: list[str]) -> None:
        df: dict[str, int] = {}
        for t in texts:
            for gram in set(_extract_ngrams(t)):
                df[gram] = df.get(gram, 0) + 1
        # Deterministic sort: highest doc frequency, tie-broken alphabetically
        ranked = sorted(df.items(), key=lambda kv: (-kv[1], kv[0]))[: self.max_features]
        self.vocab = {gram: idx for idx, (gram, _) in enumerate(ranked)}
        n_docs = len(texts)
        self.idf = np.array([math.log((1 + n_docs) / (1 + df[g])) + 1.0 for g, _ in ranked], dtype=np.float64)

    def transform(self, texts: list[str]) -> np.ndarray:
        X = np.zeros((len(texts), len(self.vocab)), dtype=np.float64)
        for row, t in enumerate(texts):
            counts: dict[int, int] = {}
            for gram in _extract_ngrams(t):
                idx = self.vocab.get(gram)
                if idx is not None:
                    counts[idx] = counts.get(idx, 0) + 1
            if not counts:
                continue
            for idx, c in counts.items():
                X[row, idx] = (1.0 + math.log(c)) * self.idf[idx]
            norm = float(np.linalg.norm(X[row]))
            if norm > 0:
                X[row] /= norm
        return X

    def fit(self, train_records: list[ProcessRequest], cal_records: list[ProcessRequest]) -> None:
        train_texts = [r.text for r in train_records]
        y_train = np.array([self.classes.index(r.department) for r in train_records], dtype=np.int64)
        self._fit_vectorizer(train_texts)
        X_train = self.transform(train_texts)

        n_samples, n_features = X_train.shape
        n_classes = len(self.classes)
        Y_onehot = np.eye(n_classes)[y_train]

        self.W = np.zeros((n_features, n_classes), dtype=np.float64)
        self.b = np.zeros(n_classes, dtype=np.float64)

        # Full-batch gradient descent with momentum for fast, deterministic convergence
        lr = 0.85
        vW = np.zeros_like(self.W)
        vb = np.zeros_like(self.b)
        for _ in range(260):
            logits = X_train @ self.W + self.b
            probs = _softmax(logits)
            diff = (probs - Y_onehot) / n_samples
            gW = (X_train.T @ diff) + (self.l2_reg / n_samples) * self.W
            gb = np.sum(diff, axis=0)
            vW = 0.9 * vW - lr * gW
            vb = 0.9 * vb - lr * gb
            self.W += vW
            self.b += vb

        # Temperature Scaling on held-out Calibration split only
        X_cal = self.transform([r.text for r in cal_records])
        y_cal = np.array([self.classes.index(r.department) for r in cal_records], dtype=np.int64)
        cal_logits = X_cal @ self.W + self.b

        raw_probs = _softmax(cal_logits)
        self.ece_before_cal = compute_ece(raw_probs, y_cal)

        best_t = 1.0
        best_nll = float("inf")
        for t in np.linspace(0.35, 3.0, 107):
            scaled = _softmax(cal_logits / t)
            nll = -float(np.mean(np.log(np.clip(scaled[np.arange(len(y_cal)), y_cal], 1e-9, 1.0))))
            if nll < best_nll:
                best_nll = nll
                best_t = float(t)

        self.temperature = round(best_t, 4)
        cal_probs = _softmax(cal_logits / self.temperature)
        self.ece_after_cal = compute_ece(cal_probs, y_cal)

    def predict_proba(self, texts: list[str]) -> np.ndarray:
        X = self.transform(texts)
        logits = (X @ self.W + self.b) / self.temperature
        return _softmax(logits)

    def predict_one(self, text: str) -> tuple[str, float]:
        probs = self.predict_proba([text])[0]
        idx = int(np.argmax(probs))
        return self.classes[idx], float(probs[idx])


@dataclass(frozen=True)
class LLMResponse:
    department: str
    confidence: float
    api_cost_eur: float
    simulated_latency_ms: float


class LLMBackend(Protocol):
    name: str
    cost_per_req_eur: float

    def classify(self, text: str, *, true_department: str | None = None, regime: str = "standard_ml") -> LLMResponse: ...


class SimulatedLLMBackend:
    """Offline realistic LLM backend parameterized by latency, API unit cost, and regime accuracy."""

    def __init__(
        self,
        name: str,
        cost_per_req_eur: float,
        latency_median_ms: float,
        latency_sigma: float,
        accuracy_by_regime: dict[str, float],
        seed: int = 2026,
    ) -> None:
        self.name = name
        self.cost_per_req_eur = cost_per_req_eur
        self.latency_median_ms = latency_median_ms
        self.latency_sigma = latency_sigma
        self.accuracy_by_regime = accuracy_by_regime
        self.seed = seed
        self._rng = random.Random(seed)

    def classify(
        self,
        text: str,
        *,
        true_department: str | None = None,
        regime: str = "standard_ml",
    ) -> LLMResponse:
        # Infer difficulty regime from text structure if called interactively via API
        if true_department is None:
            if any(p.search(text) for _, p in RuleEngine._RULES):
                inferred_regime = "clear_rule"
                fallback_dept = next(d for d, p in RuleEngine._RULES if p.search(text))
            elif len(text) > 125 or ("Legal" in text and "Procurement" in text) or ("Payroll" in text.lower() or "gdpr" in text.lower()):
                inferred_regime = "ambiguous_complex"
                fallback_dept = self._keyword_guess(text)
            else:
                inferred_regime = "standard_ml"
                fallback_dept = self._keyword_guess(text)
            target_dept = fallback_dept
            use_regime = inferred_regime
        else:
            target_dept = true_department
            use_regime = regime

        # Deterministic cross-process seed via SHA-256 (avoids PYTHONHASHSEED drift)
        req_seed = int.from_bytes(
            hashlib.sha256(f"{self.seed}:{self.name}:{text}".encode("utf-8")).digest()[:8],
            "big",
        )
        local_rng = random.Random(req_seed)
        acc = self.accuracy_by_regime.get(use_regime, 0.90)
        if local_rng.random() <= acc:
            pred = target_dept
            conf = round(local_rng.uniform(0.84, 0.99) if use_regime != "ambiguous_complex" else local_rng.uniform(0.76, 0.95), 4)
        else:
            others = [d for d in DEPARTMENTS if d != target_dept]
            pred = local_rng.choice(others)
            conf = round(local_rng.uniform(0.48, 0.77), 4)

        lat = round(self.latency_median_ms * math.exp(local_rng.gauss(0.0, self.latency_sigma)), 1)
        return LLMResponse(
            department=pred,
            confidence=conf,
            api_cost_eur=self.cost_per_req_eur,
            simulated_latency_ms=lat,
        )

    @staticmethod
    def _keyword_guess(text: str) -> str:
        t = text.lower()
        scores = {
            "it_ops": sum(k in t for k in ("sso", "vpn", "okta", "kubernetes", "firewall", "ssh", "edr", "s3", "iam")),
            "finance_ap": sum(k in t for k in ("invoice", "vat", "sepa", "ledger", "accrual", "reimbursement", "fx", "gl ")),
            "hr_people": sum(k in t for k in ("payroll", "hire", "onboarding", "leave", "bonus", "employee", "candidate")),
            "procurement": sum(k in t for k in ("vendor", "rfp", "rfq", "purchase order", "po ", "saas", "supplier", "courier")),
            "legal_compliance": sum(k in t for k in ("gdpr", "nda", "dpa", "liability", "clause", "compliance", "audit", "scc")),
        }
        best = max(scores.items(), key=lambda kv: kv[1])
        return best[0] if best[1] > 0 else "it_ops"


class OpenAICompatibleLLMBackend:
    """Live production client for any OpenAI-compatible /chat/completions endpoint."""

    def __init__(self, name: str, base_url: str, api_key: str, model: str, cost_per_req_eur: float, timeout: float = 30.0) -> None:
        self.name = name
        self.url = base_url.rstrip("/") + "/chat/completions"
        self.api_key = api_key
        self.model = model
        self.cost_per_req_eur = cost_per_req_eur
        self.timeout = timeout

    def classify(self, text: str, *, true_department: str | None = None, regime: str = "standard_ml") -> LLMResponse:
        system_prompt = (
            f"Classify this enterprise operations request into exactly one department from {DEPARTMENTS}. "
            'Return JSON: {"department": "<name>", "confidence": 0.0-1.0}.'
        )
        payload = json.dumps(
            {
                "model": self.model,
                "messages": [{"role": "system", "content": system_prompt}, {"role": "user", "content": text}],
                "temperature": 0.0,
            }
        ).encode("utf-8")
        t0 = time.perf_counter()
        req = urllib.request.Request(
            self.url,
            data=payload,
            headers={"Content-Type": "application/json", "Authorization": f"Bearer {self.api_key}"},
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=self.timeout) as resp:  # noqa: S310
            data = json.loads(resp.read().decode("utf-8"))
        latency_ms = round((time.perf_counter() - t0) * 1000, 1)
        raw = data["choices"][0]["message"]["content"]
        parsed = json.loads(raw)
        dept = parsed.get("department", "it_ops")
        if dept not in DEPARTMENTS:
            dept = "it_ops"
        conf = float(parsed.get("confidence", 0.85))
        return LLMResponse(department=dept, confidence=conf, api_cost_eur=self.cost_per_req_eur, simulated_latency_ms=latency_ms)


def build_default_llm_pair(seed: int = 2026) -> tuple[SimulatedLLMBackend, SimulatedLLMBackend]:
    """Construct calibrated Small LLM (~260ms, €0.00045) & Frontier LLM (~1350ms, €0.0085) backends."""
    small_llm = SimulatedLLMBackend(
        name="small_llm",
        cost_per_req_eur=0.00045,
        latency_median_ms=260.0,
        latency_sigma=0.35,
        accuracy_by_regime={"clear_rule": 0.985, "standard_ml": 0.920, "ambiguous_complex": 0.760},
        seed=seed,
    )
    frontier_llm = SimulatedLLMBackend(
        name="frontier_llm",
        cost_per_req_eur=0.00850,
        latency_median_ms=1350.0,
        latency_sigma=0.34,
        accuracy_by_regime={"clear_rule": 0.995, "standard_ml": 0.980, "ambiguous_complex": 0.945},
        seed=seed + 1,
    )
    return small_llm, frontier_llm
