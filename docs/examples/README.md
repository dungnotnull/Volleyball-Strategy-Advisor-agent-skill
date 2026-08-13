# Examples - Volleyball Strategy Advisor

Captured runtime outputs to demonstrate the skill's structured, RAG-grounded,
guardrail-wrapped results.

| File | Description |
|---|---|
| `sample-compact-output.json` | A compact-mode advisory (`output_mode="compact"`) for a blocking-scheme request, showing the trimmed MCDA options, citations, and verbatim RAG grounding. |
| `../examples/../scripts/examples/sample_profile.json` | A full roster/profile usable with `python scripts/run.py "<req>" --profile scripts/examples/sample_profile.json`. |

## Reproducing

```bash
python scripts/run.py "Recommend a blocking scheme against a fast predictable setter" \
  --profile scripts/examples/sample_profile.json --output out.json
```

Or programmatically with an output mode / token budget:

```python
from tools.runner import advise
result = advise("Build a complete game plan", roster_profile={...},
                output_mode="compact", token_budget=2000)
print(result["output_mode"], result["estimated_tokens"])
```