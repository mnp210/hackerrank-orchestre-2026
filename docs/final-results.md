# Final Results

All metrics below are directly measured from the final verified execution (`python code/main.py`, `python code/evaluate.py`, `python code/usage_report.py`, and `tests/independent_500_verifier.py`) on Windows (`CPython 3.14.7`) with a **CONDITIONAL GO** readiness verdict (see [Limitations](./limitations.md)).

## Benchmark Summary

| Metric | Result |
|---|---:|
| Marketing requests | 500 |
| Passed | 500 |
| Failed | 0 |
| Incomplete | 0 |
| Per-case evaluator checks | 14/14 |
| Global evaluator checks | 3/3 |
| Independent raw-DB verification | 500/500 |
| Total budget | $70,136.00 |
| Allocated budget | $63,468.15 |
| Unallocated budget | $6,667.85 |
| LLM calls in final execution | 0 |
| LLM tokens in final execution | 0 |
| Model cost | $0.0000 |

## Adversarial, Unit & Determinism Suites

- **`code/test_agent.py`:** `4 / 4` passed (`test_parse_defaults`, `test_real_request`, `test_missing_evidence_is_honest`, `test_deterministic`).
- **`code/test_evaluator.py`:** `33 / 33` injected adversarial defects caught; `0` false failures on 20 random clean rows.
- **`code/final_verify.py`:** Exited `0` (`VERIFICATION PASSED: 500 pass / 0 fail / 0 incomplete`).
- **`tests/independent_tests.py`:** `16 / 16` passed.
- **`tests/remediation_regression_tests.py`:** `7 / 7` regression groups passed (all 20 price/deadline cases, 96 analyzed comparisons, 14 multi-delivery comparisons, 11 pending-secondary cases, creative/OCR gates, 10 `net_value` cases, 10 indivisible blocks).
- **`tests/independent_500_verifier.py`:** `500 / 500` passed with `0` failures.
- **Clean-room reproduction (Windows `CPython 3.14.7` venv):** Produced byte-identical `output.csv` (`1,598,926` bytes, SHA-256 `f0d152f586b9f0840cd211ba77e9f035b81ba5ac3bf4ac0f5699d1469bdcf655`).

## Honest Zero-Allocation Decisions (`$0` Allocated Is Valid)

When no option satisfies financial, secondary, or creative placement constraints, allocating `$0` is the required outcome rather than forcing spend:
- **`case_429` (`$145.00` unallocated):** No candidate met the confirmed outcome and secondary constraints.
- **`case_470` (`$135.00` unallocated):** After signed replacement reconciliation (`108` replacing `198`) and cutoff-valid `ad_limits` finance terms, both candidates project negative net value (`-$232.47` and `-$286.47`).
- **`case_639` (`$150.00` unallocated):** Storefront image contains a conflicting non-Panchvati CIDCO Waluj address confirmed by OCR, and production is locked against cropping.
