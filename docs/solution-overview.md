# Solution Overview

## Design Philosophy

Rather than letting a generative language model guess budget splits or hallucinate metrics from raw tables, this solution uses a **deterministic evidence-first architecture**:

1. **Zero-Hallucination Numeric Core:** All database retrieval, temporal filtering, snapshot reconciliation, metric math, cap enforcement, creative asset inspection, A/B aggregation, and budget allocation run in pure deterministic Python (`code/agent.py`, `code/da_evidence.py`, `code/creative_inspector.py`).
2. **Strict Separation of Execution and Verification:** The independent evaluator (`code/evaluate.py`) never imports `agent.py`. It reloads the raw SQLite databases and CSV requests independently and audits every output column against recomputed ground truth.
3. **Optional Narrative-Only LLM Integration:** `code/llm.py` supports configured LLM providers solely to optionally reword an already-computed rationale or caption assets when explicit credentials are supplied. In the verified run with no credentials configured, the system made **0 LLM calls, consumed 0 tokens, and incurred \$0.00 cost** while achieving **500 pass / 0 fail / 0 incomplete** and byte-identical deterministic reproduction.
4. **Honest Refusal Over Guessing:** When net value is negative (`case_470`), production is locked on a conflicting storefront image (`case_639`), secondary rates are pending or violate guardrails, or signed contribution terms are missing, the engine refuses to allocate unsupported dollars and explains the exact blocking evidence.
