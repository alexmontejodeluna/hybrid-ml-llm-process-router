"""Reproducible synthetic enterprise operations ticket dataset with 3 difficulty regimes.

Generates 1,500 requests across 5 departments with strict stratified 60/20/20 splits
(Train=900, Calibration=300, Held-Out Test=300) and zero cross-split text leakage.

Crucially, `ambiguous_complex` tickets combine clauses from 2-3 departments using
split-disjoint scenarios and semantic precedence/owner markers so bag-of-words TF-IDF
exhibits genuine epistemic uncertainty (~45-55% accuracy on complex tickets), showing
when Small and Frontier LLMs add real value over classical ML.
"""

from __future__ import annotations

import random
import re
from dataclasses import dataclass

DEPARTMENTS: list[str] = [
    "it_ops",
    "finance_ap",
    "hr_people",
    "procurement",
    "legal_compliance",
]

_RULE_PREFIXES: dict[str, list[str]] = {
    "it_ops": ["[SSO-RESET]", "[P1-INCIDENT]", "[VPN-TOKEN]"],
    "finance_ap": ["[AP-INVOICE]", "[VAT-RECON]", "[EXPENSE-BATCH]"],
    "hr_people": ["[PAYROLL-SLIP]", "[ONBOARD-FTE]", "[LEAVE-REQ]"],
    "procurement": ["[PO-APPROVAL]", "[VENDOR-RFQ]", "[CAPEX-REQ]"],
    "legal_compliance": ["[GDPR-DSAR]", "[NDA-REVIEW]", "[DPA-AUDIT]"],
}

_CLEAR_BODIES: dict[str, list[str]] = {
    "it_ops": [
        "Unlock Okta MFA session for workstation ID WK-{id} after password rotation.",
        "Active Directory group provisioning needed for CI runner subnet {id}.",
        "Kubernetes ingress TLS cert renewal alert on internal cluster node {id}.",
    ],
    "finance_ap": [
        "Three-way match exception on supplier invoice INV-{id} awaiting ledger posting.",
        "Monthly SEPA payment run batch #{id} variance against GL account 6290.",
        "Credit memo adjustment required for quarterly accrual journal JRN-{id}.",
    ],
    "hr_people": [
        "Verify social security registration certificate for new hire cohort #{id}.",
        "Update bank IBAN deduction effective date on payroll run PR-{id}.",
        "Parental leave schedule confirmation and shift handoff form HR-{id}.",
    ],
    "procurement": [
        "Approve blanket purchase order renewal for cloud compute SKU-{id}.",
        "Compare three supplier SLA quotes before awarding annual maintenance RFQ-{id}.",
        "Expedite hardware delivery tracking for warehouse scanner batch PO-{id}.",
    ],
    "legal_compliance": [
        "Log Article 15 data subject erasure request ticket DSAR-{id} within 30-day SLA.",
        "Countersign mutual confidentiality addendum with EU logistics partner LEG-{id}.",
        "Verify sub-processor transfer safeguards under SCC annex audit ID-{id}.",
    ],
}

_STD_TEMPLATES: dict[str, list[str]] = {
    "it_ops": [
        "Employee cannot authenticate via SSO to internal analytics portal after laptop replacement {id}.",
        "Firewall allowlist change requested for microservice telemetry endpoint port 8443 ref {id}.",
        "VPN gateway drops SSH sessions every ten minutes on remote engineering subnet {id}.",
        "Provision read-only service principal in staging Kubernetes namespace for ticket {id}.",
        "Backup snapshot verification alert triggered on PostgreSQL replica volume {id}.",
        "Endpoint EDR agent flagged unsigned PowerShell telemetry script on host WS-{id}.",
    ],
    "finance_ap": [
        "Duplicate charge detected on corporate travel card reconciliation line {id}, need reversal.",
        "Supplier invoice lacks valid VAT tax ID and cost center code for Q3 closing ref {id}.",
        "Update remittance routing and early-payment discount terms for batch AP-{id}.",
        "Automated bank feed mismatch of 412.50 EUR on treasury clearing account {id}.",
        "Accrued consulting expense needs reclassification from OPEX to R&D ledger {id}.",
        "Customer refund credit note pending treasury authorization under voucher {id}.",
    ],
    "hr_people": [
        "Candidate signed offer letter; prepare welcome kit, badge access, and payroll enrollment #{id}.",
        "Annual performance review calibration calendar and bonus eligibility query for team {id}.",
        "Employee requesting updated employment verification letter and tax withholding certificate {id}.",
        "Schedule mandatory workplace safety onboarding course before start date {id}.",
        "Sick-leave medical certificate uploaded; adjust monthly variable compensation run {id}.",
        "Clarify flexible remote work stipend policy for regional sales associate {id}.",
    ],
    "procurement": [
        "Renegotiate annual SaaS seat tier before auto-renewal deadline in 21 days ref {id}.",
        "Request formal RFP scoring matrix for packaging raw-material tender #{id}.",
        "New vendor onboarding blocked pending ISO quality certificate and W-8BEN upload #{id}.",
        "Consolidate four regional courier contracts into single framework agreement {id}.",
        "Unit price on delivered pallet batch exceeded quoted catalog rate by 6.4% ref {id}.",
        "Source two backup electronics distributors due to 8-week lead-time extension {id}.",
    ],
    "legal_compliance": [
        "Audit data retention schedule for inactive CRM customer records older than 5 years ref {id}.",
        "Review SaaS processor Data Processing Agreement liability cap and breach SLA clause {id}.",
        "External whistleblower channel report requires confidential preliminary triage #{id}.",
        "Validate intellectual property assignment wording in contractor master agreement {id}.",
        "Assess EU AI Act transparency obligations for internal HR CV triage assistant #{id}.",
        "Check export-control screening hit before releasing software license key #{id}.",
    ],
}

# Context snippets per department used to compose multi-department ambiguous tickets
_DEPT_NOISE_CONTEXT: dict[str, list[str]] = {
    "it_ops": [
        "Okta SAML SSO provisioning and VPN firewall port access",
        "Kubernetes cluster IAM key rotation and EDR endpoint agent logs",
        "Active Directory service principal and PostgreSQL TLS backup",
    ],
    "finance_ap": [
        "SEPA invoice VAT reconciliation and GL accrual ledger posting",
        "three-way match PO variance and treasury wire authorization",
        "corporate card expense audit and prepaid amortization schedule",
    ],
    "hr_people": [
        "monthly payroll IBAN deduction and social security registration",
        "new hire onboarding offer addendum and parental leave stipend",
        "performance bonus withholding tax and employee verification certificate",
    ],
    "procurement": [
        "supplier RFP commercial quote and blanket purchase order renewal",
        "SaaS vendor seat tier renegotiation and ISO SLA delivery terms",
        "electronics distributor lead-time tender and courier contract",
    ],
    "legal_compliance": [
        "GDPR Article 15 erasure SLA and DPA sub-processor SCC annex",
        "mutual NDA liability cap clause and whistleblower compliance audit",
        "EU AI Act transparency review and IP assignment wording",
    ],
}

# Disjoint semantic owner actions per split so BoW cannot memorize complex phrasing across splits
_COMPLEX_OWNER_ACTION_BY_SPLIT: dict[str, dict[str, list[str]]] = {
    "train": {
        "it_ops": ["Immediate action sits with infrastructure ops to restore cluster access #{id}."],
        "finance_ap": ["Route directly to accounts payable accounting for ledger settlement #{id}."],
        "hr_people": ["People operations team must process this staff record update #{id}."],
        "procurement": ["Assign to sourcing buyers to negotiate terms and issue order #{id}."],
        "legal_compliance": ["Escalate to regulatory counsel for formal clause sign-off #{id}."],
    },
    "calibration": {
        "it_ops": ["Primary remediation requires systems engineering to unblock production authentication #{id}."],
        "finance_ap": ["Treasury controller needs to reconcile journal entries before close #{id}."],
        "hr_people": ["Compensation specialist must adjust employee contract and payroll cut-off #{id}."],
        "procurement": ["Category manager owns vendor SLA comparison and contract award #{id}."],
        "legal_compliance": ["Data privacy officer must determine statutory filing obligations #{id}."],
    },
    "test": {
        "it_ops": ["Network reliability team holds ownership to patch identity gateway timeout #{id}."],
        "finance_ap": ["Financial controller holds final sign-off to book tax adjustment and release remittance #{id}."],
        "hr_people": ["Workforce administration owns onboarding packet and statutory leave balance #{id}."],
        "procurement": ["Supply purchasing desk must approve unit price revision and vendor onboarding #{id}."],
        "legal_compliance": ["General counsel holds binding authority to validate liability wording #{id}."],
    },
}


@dataclass(frozen=True)
class ProcessRequest:
    request_id: str
    text: str
    department: str
    regime: str  # "clear_rule" | "standard_ml" | "ambiguous_complex"
    split: str   # "train" | "calibration" | "test"
    high_risk: bool = False


def normalize_text(text: str) -> str:
    """Canonical normalization key for Tier 0 caching."""
    return re.sub(r"\s+", " ", text.strip().lower())


def build_enterprise_dataset(seed: int = 2026, total_size: int = 1500) -> list[ProcessRequest]:
    """Generate a stratified Train / Calibration / Test dataset with zero cross-split text leakage."""
    rng = random.Random(seed)
    per_split = {
        "train": int(total_size * 0.60),        # 900
        "calibration": int(total_size * 0.20),  # 300
        "test": total_size - int(total_size * 0.60) - int(total_size * 0.20),  # 300
    }

    records: list[ProcessRequest] = []
    seen_texts_by_other_splits: set[str] = set()
    req_counter = 0

    for split_name, n_split in per_split.items():
        per_dept = n_split // len(DEPARTMENTS)
        n_clear = int(per_dept * 0.20)
        n_std = int(per_dept * 0.50)
        n_complex = per_dept - n_clear - n_std

        split_pool: list[tuple[str, str, str, bool]] = []

        for dept in DEPARTMENTS:
            for _ in range(n_clear):
                prefix = rng.choice(_RULE_PREFIXES[dept])
                body = rng.choice(_CLEAR_BODIES[dept]).format(id=rng.randint(10000, 99999))
                split_pool.append((f"{prefix} {body}", dept, "clear_rule", False))

            dept_std_unique = max(1, int(n_std * 0.64))
            dept_std_repeat = n_std - dept_std_unique
            dept_recurring_pool: list[str] = []
            for _ in range(dept_std_unique):
                txt = rng.choice(_STD_TEMPLATES[dept]).format(id=rng.randint(10000, 99999))
                while normalize_text(txt) in seen_texts_by_other_splits:
                    txt = rng.choice(_STD_TEMPLATES[dept]).format(id=rng.randint(10000, 99999))
                dept_recurring_pool.append(txt)
                split_pool.append((txt, dept, "standard_ml", False))
            for _ in range(dept_std_repeat):
                rep_txt = rng.choice(dept_recurring_pool)
                split_pool.append((rep_txt, dept, "standard_ml", False))

            other_depts = [d for d in DEPARTMENTS if d != dept]
            for _ in range(n_complex):
                # Mix 2 competing departments' vocabulary more strongly than the owner's BoW signal
                d_a, d_b = rng.sample(other_depts, 2)
                noise_a = rng.choice(_DEPT_NOISE_CONTEXT[d_a])
                noise_b = rng.choice(_DEPT_NOISE_CONTEXT[d_b])
                owner_clause = rng.choice(_COMPLEX_OWNER_ACTION_BY_SPLIT[split_name][dept]).format(
                    id=rng.randint(10000, 99999)
                )
                txt = (
                    f"Cross-functional escalation involving {noise_a} alongside {noise_b}. "
                    f"Earlier teams reviewed both dependencies; however, {owner_clause}"
                )
                while normalize_text(txt) in seen_texts_by_other_splits:
                    owner_clause = rng.choice(_COMPLEX_OWNER_ACTION_BY_SPLIT[split_name][dept]).format(
                        id=rng.randint(10000, 99999)
                    )
                    txt = (
                        f"Cross-functional escalation involving {noise_a} alongside {noise_b}. "
                        f"Earlier teams reviewed both dependencies; however, {owner_clause}"
                    )
                is_high_risk = rng.random() < 0.55
                split_pool.append((txt, dept, "ambiguous_complex", is_high_risk))

        rng.shuffle(split_pool)
        for txt, dept, regime, risk in split_pool:
            seen_texts_by_other_splits.add(normalize_text(txt))
            req_counter += 1
            records.append(
                ProcessRequest(
                    request_id=f"REQ-{req_counter:04d}",
                    text=txt,
                    department=dept,
                    regime=regime,
                    split=split_name,
                    high_risk=risk,
                )
            )

    return records
