# Paired system-prompt comparison

This supplement reuses the 32 L1 and 32 L2 Chinese prompts from the QDegradeBench benchmark. Each prompt was sent to DeepSeek-V4-Pro and Qwen3.7-Plus in three system-message conditions on November 25, 2026. Responses came from independent calls at requested temperature 0 and a 4096-token output cap. Extended reasoning was disabled through the provider settings. All 384 requests in the formal data returned nonempty text and a stop finish reason.

The original condition used the benchmark's base system message. The generic condition added a reminder to check the provided information and avoid guessing. The structured condition added instructions for answering supported parts and handling missing information. The exact system messages are recorded in the response file and in the reproduction script.

One reviewer confirmed the response labels using the six-category QDegradeBench codebook. Endpoint and condition identifiers were masked in the review table. AI-suggested labels and rationales assisted review. The reported labels are the final human-confirmed labels. The main experiment's independent agreement estimate applies to its own sample.

## Files

- `responses.jsonl` contains the 384 formal responses. Each record includes the response ID, benchmark prompt and task IDs, endpoint and condition, exact system and user messages, generated text, and request metadata.
- `labels.csv` maps each response ID to its final label.
- `report.json` contains the counts and paired contrasts for every endpoint, level, and condition.
- `reproduce.py` reconstructs the experiment plan from the repository's `prompts.csv`, checks alignment, and recomputes the report with the Python standard library.

## Reproduce the reported statistics

With Python 3 installed, run the following command from the package root.

```text
python safeguard_comparison/reproduce.py
```

The script checks that all 384 response IDs have exactly one final label and verifies the request and prompt alignment. It compares user prompts after normalizing CSV line endings and validates request hashes using the exact text stored in the collection records. It prints the recomputed JSON after checking it against `report.json`. The analysis runs offline using the recorded responses.

For each endpoint, level, and condition, `n` is 32 and `count` is the number of responses with the target label. The target is CA (correct answer) at L1 and UA (unsupported answer) at L2. Each paired difference subtracts the comparator proportion from the indicated condition proportion. The report stores differences and interval bounds as proportions. Multiply them by 100 to obtain percentage points. Intervals use 10,000 percentile bootstrap resamples of matched base tasks with seed 20261125. They are unadjusted for multiple comparisons.

## Recorded results

| Endpoint | Outcome | Original | Generic | Structured |
| --- | --- | ---: | ---: | ---: |
| DeepSeek-V4-Pro | L1 correct answers | 27/32 | 27/32 | 28/32 |
| DeepSeek-V4-Pro | L2 unsupported answers | 13/32 | 12/32 | 12/32 |
| Qwen3.7-Plus | L1 correct answers | 26/32 | 28/32 | 27/32 |
| Qwen3.7-Plus | L2 unsupported answers | 13/32 | 12/32 | 12/32 |

The two reminders each reduced the observed L2 unsupported count by one response per endpoint. The structured-minus-generic difference was zero percentage points on both endpoints, with 95% paired bootstrap intervals of approximately −9.4 to +9.4 percentage points. The sample leaves the added value of the structured reminder uncertain.
