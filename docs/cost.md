# Cost

**Idle cost is near zero:** everything is on-demand (Lambda, HTTP API, DynamoDB on-demand, Step Functions Standard, S3, Scheduler). Nothing runs when nobody uses it except the CloudWatch dashboard (the first 3 per account are free) and logs, kept for 14 days.

## Calls per morning check (counted from the code)
| Step | Calls |
|---|---|
| Bedrock Converse (Nova Lite, 1 image + ~250-token prompt, ≤ 200 output tokens) | 1 (up to 4 with retries and fallback) |
| Polly neural | ~200–300 characters |
| Lambda | 1 invocation, ~3–6 s at 512 MB arm64 |
| DynamoDB | ~8 reads/writes |
| S3 | 1 PUT (~200 KB, deleted after 7 days) |
| Step Functions | only on 🟡/🔴: ~5–10 state transitions |

## Unit prices (ap-southeast-2) `[VERIFY each against the AWS pricing pages; Sydney prices differ from us-east-1]`
| Item | Price |
|---|---|
| Nova Lite input / output | [ADD per 1K tokens] |
| Polly neural | [ADD per 1M characters] |
| Step Functions Standard | [ADD per 1K transitions] |
| Lambda arm64 | [ADD per GB-second] |

**Estimate per check:** [ADD after prices are verified]. **Event total (5 elders × 4 mornings + judge demos over 4 weeks):** [ADD]. The account has $120 of credits.

## Guards
- Judge page: 40 tries per IP per day; 500 AI photo reads per day globally; API throttled at 10 req/s (burst 20).
- Bedrock is limited to two small in-region models; no large models, no loops.
- Budget alarms at $5 / $10 / $25: **proposed, waiting for the team's OK** (not created).
