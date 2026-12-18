# Cost

**About 1 US cent per elder per morning, and near zero when idle.** Everything is on-demand. Nothing runs when nobody uses it.

## Unit prices
AWS public price list for ap-southeast-2 (Sydney), read 18 Dec 2026. On-demand, before any free tier.

| Item | Price |
|---|---|
| Nova Lite, input / output | $0.000063 / $0.000252 per 1K tokens |
| Nova Pro, input / output (second reader) | $0.00084 / $0.00336 per 1K tokens |
| Rekognition DetectText (last reader) | $0.0012 per image |
| Polly neural | $16 per 1M characters |
| Step Functions Standard | $0.000025 per transition |
| Lambda arm64 | $0.0000133334 per GB-second |
| DynamoDB on-demand, write / read | $0.71 / $0.1425 per 1M units |

## One yellow morning (photo, answer, walk watch)
| Step | Amount | Cost |
|---|---|---|
| Bedrock reads the photo | 826 tokens in, 61 out (measured) | $0.00007 |
| Polly: reminder, answer, "walk now" | about 100 + 209 (measured) + 200 characters | $0.0081 |
| Step Functions | about 5 transitions | $0.0001 |
| Lambda | about 10 s at 512 MB | $0.00007 |
| DynamoDB | about 12 writes, 12 reads | $0.00001 |
| **Total** | | **about $0.008** |

**The voice is 97% of it; the AI reading is under 1%.** A month of mornings is about $0.25 per elder. S3, API Gateway and logs are not itemised; they are too small to change the total.

**Judging, 4 weeks:** a full red demo on the page costs under $0.01, so 1,000 of them is under $10. The account has $120 of credits.

## Guards
- Judge page: 40 tries per network per day; 500 AI photo reads per day in total; API throttled at 10 requests a second (burst 20).
- Two small in-region models only. The account's fixed limits are 10 Nova Lite and 13 Nova Pro requests a minute; a throttled read moves to the next reader instead of failing.
- Budget alarms at $5 / $10 / $25 are proposed and wait for the team's OK.
