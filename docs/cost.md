# Cost

**About 1 US cent per elder per morning, and near zero when idle.** Everything is on-demand. Nothing runs when nobody uses it.

## Unit prices
AWS public price list for ap-southeast-2 (Sydney), read 18 Dec 2026. On-demand, before any free tier.

| Item | Price |
|---|---|
| Qwen3-VL 235B, input / output | $0.0005459 / $0.0027398 per 1K tokens |
| Nova Lite, input / output (backup reader) | $0.000063 / $0.000252 per 1K tokens |
| Rekognition DetectText (last reader) | $0.0012 per image |
| Polly neural | $16 per 1M characters |
| Step Functions Standard | $0.000025 per transition |
| Lambda arm64 | $0.0000133334 per GB-second |
| DynamoDB on-demand, write / read | $0.71 / $0.1425 per 1M units |

## One yellow morning (photo, answer, walk watch)
| Step | Amount | Cost |
|---|---|---|
| Bedrock reads the photo, twice | about 2 × (1,160 in, 67 out), measured average | $0.0016 |
| Polly: reminder, answer, "walk now" | about 100 + 209 (measured) + 200 characters | $0.0081 |
| Step Functions | about 5 transitions | $0.0001 |
| Lambda | about 10 s at 512 MB | $0.00007 |
| DynamoDB | about 12 writes, 12 reads | $0.00001 |
| **Total** | | **about $0.010** |

**The voice is about 80% of it, the AI reading about 16%.** A month of mornings is about $0.30 per elder. S3, API Gateway and logs are not itemised; they are too small to change the total.

**Judging, 4 weeks:** a full red demo on the page costs under $0.01, so 1,000 of them is under $10. The account has $120 of credits.

## Guards
- Judge page: 40 tries per network per day; 500 AI photo reads per day in total; API throttled at 10 requests a second (burst 20).
- In-region models only. The account's fixed limits are 100 Qwen3-VL and 10 Nova Lite requests a minute, so about 50 photos a minute; beyond that the backup reader steps in.
- Four CloudWatch alarms read 14 metrics in total. CloudWatch bills standard alarms per metric, at roughly $0.10 a month each before the free tier: under $2 a month.
- Budget alarms at $5 / $10 / $25 are proposed and wait for the team's OK.
