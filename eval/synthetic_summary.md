# Accuracy results

64 synthetic screens (drawn by eval/make_synthetic.py, not photos), run 2026-12-18 18:16, region ap-southeast-2.

| Reader | Exact (all 3) | Wrong but acted on | Asked for retake | SYS exact | DIA exact | PUL exact | Mean abs error SYS |
|---|---|---|---|---|---|---|---|
| amazon.nova-lite-v1:0 | 62/64 (97%) | 1 | 1 | 97% | 97% | 97% | 0.7 |
| amazon.nova-pro-v1:0 | 59/64 (92%) | 5 | 0 | 97% | 95% | 97% | 1.7 |
| rekognition | 14/64 (22%) | 1 | 49 | 23% | 23% | 22% | 0.0 |
| dhoop (full chain) | 63/64 (98%) | 0 | 1 | 98% | 98% | 98% | 0.0 |

"Wrong but acted on" is the number that matters for safety: a confident misread. Retakes are safe.

## Exact readings by condition (wrong but acted on, in brackets)

| Condition | amazon.nova-lite-v1:0 | amazon.nova-pro-v1:0 | rekognition | dhoop (full chain) |
|---|---|---|---|---|
| clean | 8/8 (0) | 8/8 (0) | 3/8 (0) | 7/8 (0) |
| tilt | 8/8 (0) | 8/8 (0) | 1/8 (0) | 8/8 (0) |
| blur | 6/8 (1) | 7/8 (1) | 1/8 (0) | 8/8 (0) |
| glare | 8/8 (0) | 8/8 (0) | 0/8 (0) | 8/8 (0) |
| dim | 8/8 (0) | 8/8 (0) | 2/8 (0) | 8/8 (0) |
| far | 8/8 (0) | 6/8 (2) | 1/8 (0) | 8/8 (0) |
| noisy | 8/8 (0) | 7/8 (1) | 2/8 (0) | 8/8 (0) |
| tilt+glare+dim | 8/8 (0) | 7/8 (1) | 4/8 (1) | 8/8 (0) |
