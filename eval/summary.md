# Accuracy results

2 real photos, run 2026-12-18 18:16, region ap-southeast-2.

| Reader | Exact (all 3) | Wrong but acted on | Asked for retake | SYS exact | DIA exact | PUL exact | Mean abs error SYS |
|---|---|---|---|---|---|---|---|
| qwen.qwen3-vl-235b-a22b | 2/2 (100%) | 0 | 0 | 100% | 100% | 100% | 0.0 |
| amazon.nova-lite-v1:0 | 2/2 (100%) | 0 | 0 | 100% | 100% | 100% | 0.0 |
| amazon.nova-pro-v1:0 | 2/2 (100%) | 0 | 0 | 100% | 100% | 100% | 0.0 |
| rekognition | 0/2 (0%) | 0 | 2 | 0% | 0% | 0% | – |
| dhoop (full chain) | 2/2 (100%) | 0 | 0 | 100% | 100% | 100% | 0.0 |

"Wrong but acted on" is the number that matters for safety: a confident misread. Retakes are safe.
