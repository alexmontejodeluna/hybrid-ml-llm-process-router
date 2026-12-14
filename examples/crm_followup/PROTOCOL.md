# Should the CRM draft a follow-up? · Evaluation plan

A **draft** is a suggestion for an operator. Nothing is sent to a customer. We test one explicit policy on synthetic data. Label an action open only if the agent has made a definite future commitment and the customer still wants it. An unmet condition, a customer promise and a cancelled request carry no pending agent action under this policy.

## Matched cases

Ten invented service actions, each written in Spanish and English, each with five two-turn variants.

| Variant | Speaker order | Expected |
| --- | --- | --- |
| accepted | agent commits, customer acknowledges | open |
| requested | customer asks, agent commits | open |
| cancelled | agent commits, customer cancels | none |
| customer | customer commits, agent acknowledges | none |
| conditional | agent makes a conditional offer, customer acknowledges without satisfying it | none |

The first and fourth variants differ only in speaker metadata. The first and third have identical agent text and different replies. The first, second and third share the same agent-only input. The labels come from the design, not an external annotation panel.

## Predefined comparisons

1. Give Qwen2.5 1.5B the whole two-turn transcript with trusted role labels and order.
2. Keep the same system prompt and only the turns whose speaker is the agent.
3. Compare the decisions. For an exploratory handoff policy, draft on two open votes, skip on two none votes, and request review if they differ. This is correlated evidence from the same model.

Score missed commitments out of 40, unnecessary drafts out of 60, and cancellation errors out of 20. Report each language and paired changes. Count review items separately. Do not treat unresolved items as correct. Measure how often both halves of each acceptance/cancellation pair are correct. A deterministic rule given only the agent's text cannot solve both halves of those pairs.

One inference per unique serialized input. The 100 dialogues produce 200 decisions and 160 distinct model inputs. The cache is scoped to the run. Only speaker labels and text reach the model. The ordered messages, settings and fixture are fingerprinted in run.py. Live inference uses the model digest pinned in that file. No issue tracker, recordings or customer data.

**Limits.** Same templates translated across languages. This does not estimate live prevalence, performance on arbitrary CRM histories, speech recognition or legal commitments. No prompt tuning against these outputs.
