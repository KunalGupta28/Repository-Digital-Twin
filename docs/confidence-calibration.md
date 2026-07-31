# Confidence & Risk Score Calibration Notes

This document describes the exact formulas used to compute `risk_score` and `confidence` in API responses, and their calibration status.

## Status: Uncalibrated Heuristic

> **Warning:** These scores have NOT been calibrated against the evaluation dataset. They are hand-tuned formulas intended as relative ordinal indicators ("higher means more structural exposure"), not as probabilities. Do not interpret `confidence: 0.85` as "85% chance the answer is correct."

---

## Risk Score Formula

Used in both `/api/impact/{node_id}` and the mock LLM fallback in `src/reasoning/llm_client.py`:

```
risk = 0.1                                          # Base risk for any indexed node
risk += min(0.15 * len(callers), 0.5)               # More callers = more blast radius
risk += min(0.1 * len(subclasses), 0.3)             # Subclasses inherit breaking changes (impact endpoint only)
risk += 0.1 if file_path is not None                # Source file contributes base structural context
risk += 0.2 if "test" not in file_path              # Non-test files get higher risk (mock fallback only)
risk = min(risk, 1.0)                               # Clamped to [0, 1]
```

**Rationale:** Caller count is the strongest static signal for blast radius. A function with 10 callers is more dangerous to change than one with 0. The specific weight (0.15 per caller, capped at 0.5) was chosen to produce risk scores in the 0.3–0.8 range for typical Click functions. It was not derived from data.

## Confidence Score Formula

```python
# In /api/impact/{node_id}:
confidence = 0.90 if node_type in ["Function", "Class"] else 0.70

# In mock LLM fallback (src/reasoning/llm_client.py):
confidence = 0.85  # Fixed constant
```

**Rationale:** These are fixed constants indicating that the system has *some* structural data to reason about. They do not reflect actual answer correctness. When the LLM is used (Gemini/OpenAI/Anthropic), the confidence value comes from the LLM's own output and is similarly uncalibrated.

---

## Calibration Check (Not Yet Performed)

A proper calibration would:
1. Run impact predictions for all 40 ground-truth commits
2. Bucket predictions by their reported confidence/risk score
3. Check whether higher-confidence predictions actually correlate with higher precision/recall
4. Adjust thresholds empirically

This calibration has not been performed for v1. It is deferred to Phase 2 as a quality improvement.

---

## Recommendation for Users

Treat `risk_score` as a relative ranking tool ("this function has more structural exposure than that one"), not as a probability. Treat `confidence` as a signal about data availability, not answer correctness.
