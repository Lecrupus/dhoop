# Accuracy results

64 synthetic screens (drawn by eval/make_synthetic.py, not photos), run 2026-12-18 18:12, region ap-southeast-2.

| Reader | Exact (all 3) | Wrong but acted on | Asked for retake | SYS exact | DIA exact | PUL exact | Mean abs error SYS |
|---|---|---|---|---|---|---|---|
| qwen.qwen3-vl-235b-a22b | 64/64 (100%) | 0 | 0 | 100% | 100% | 100% | 0.0 |
| amazon.nova-lite-v1:0 | 59/64 (92%) | 2 | 3 | 92% | 95% | 95% | 0.5 |
| amazon.nova-pro-v1:0 | 58/64 (91%) | 6 | 0 | 95% | 97% | 98% | 2.8 |
| rekognition | 16/64 (25%) | 0 | 48 | 25% | 25% | 25% | 0.0 |
| dhoop (full chain) | 64/64 (100%) | 0 | 0 | 100% | 100% | 100% | 0.0 |

"Wrong but acted on" is the number that matters for safety: a confident misread. Retakes are safe.

## Exact readings by condition (wrong but acted on, in brackets)

| Condition | qwen.qwen3-vl-235b-a22b | amazon.nova-lite-v1:0 | amazon.nova-pro-v1:0 | rekognition | dhoop (full chain) |
|---|---|---|---|---|---|
| clean | 8/8 (0) | 8/8 (0) | 7/8 (1) | 1/8 (0) | 8/8 (0) |
| tilt | 8/8 (0) | 5/8 (2) | 8/8 (0) | 3/8 (0) | 8/8 (0) |
| blur | 8/8 (0) | 7/8 (0) | 8/8 (0) | 4/8 (0) | 8/8 (0) |
| glare | 8/8 (0) | 8/8 (0) | 8/8 (0) | 1/8 (0) | 8/8 (0) |
| dim | 8/8 (0) | 8/8 (0) | 8/8 (0) | 2/8 (0) | 8/8 (0) |
| far | 8/8 (0) | 8/8 (0) | 4/8 (4) | 1/8 (0) | 8/8 (0) |
| noisy | 8/8 (0) | 7/8 (0) | 8/8 (0) | 1/8 (0) | 8/8 (0) |
| tilt+glare+dim | 8/8 (0) | 8/8 (0) | 7/8 (1) | 3/8 (0) | 8/8 (0) |
