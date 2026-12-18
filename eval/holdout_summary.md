# Accuracy results

64 synthetic screens (drawn by eval/make_synthetic.py, not photos), run 2026-12-18 18:14, region ap-southeast-2.

| Reader | Exact (all 3) | Wrong but acted on | Asked for retake | SYS exact | DIA exact | PUL exact | Mean abs error SYS |
|---|---|---|---|---|---|---|---|
| amazon.nova-lite-v1:0 | 53/64 (83%) | 9 | 2 | 92% | 92% | 92% | 1.1 |
| amazon.nova-pro-v1:0 | 49/64 (77%) | 13 | 2 | 92% | 89% | 88% | 2.0 |
| rekognition | 23/64 (36%) | 7 | 34 | 44% | 42% | 36% | 3.9 |
| dhoop (full chain) | 64/64 (100%) | 0 | 0 | 100% | 100% | 100% | 0.0 |

"Wrong but acted on" is the number that matters for safety: a confident misread. Retakes are safe.

## Exact readings by condition (wrong but acted on, in brackets)

| Condition | amazon.nova-lite-v1:0 | amazon.nova-pro-v1:0 | rekognition | dhoop (full chain) |
|---|---|---|---|---|
| clean | 8/8 (0) | 6/8 (2) | 3/8 (0) | 8/8 (0) |
| tilt | 5/8 (2) | 7/8 (1) | 4/8 (0) | 8/8 (0) |
| blur | 8/8 (0) | 7/8 (0) | 3/8 (0) | 8/8 (0) |
| glare | 7/8 (1) | 7/8 (1) | 2/8 (2) | 8/8 (0) |
| dim | 7/8 (1) | 5/8 (2) | 2/8 (2) | 8/8 (0) |
| far | 7/8 (1) | 7/8 (1) | 4/8 (1) | 8/8 (0) |
| noisy | 7/8 (1) | 5/8 (3) | 2/8 (2) | 8/8 (0) |
| tilt+glare+dim | 4/8 (3) | 5/8 (3) | 3/8 (0) | 8/8 (0) |
