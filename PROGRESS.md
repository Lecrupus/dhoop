# PROGRESS: Dhoop build log (IST)

Newest entries at the top. Every decision, what shipped, what's next, blockers.

## Thu 17 Dec 2026

**08:10**: Clock started at 08:00. Repo created; first commit.
- **Region decision: ap-southeast-2 (Sydney).** Pre-flight at 02:40 found the AWS account's organisation policy (SCP) denies every region except Sydney; ap-south-1, us-east-1, us-west-2, ap-southeast-1 and eu-west-1 are all denied. In Sydney: Polly Kajal hi-IN neural (real audio generated), Transcribe, S3, Lambda, DynamoDB, Step Functions, EventBridge Scheduler, API Gateway v2, CloudFormation, SNS, SSM, Rekognition and Textract all answer. Details in `ARCHITECTURE.md` → Region.
- **Blocker: Bedrock Converse returns "Operation not allowed"** (new-account verification). Re-tested at 08:02 on apac.amazon.nova-lite-v1:0, au.anthropic.claude-haiku-4-5, global.amazon.nova-2-lite: still blocked. Retrying hourly. If still blocked at 12:00, the user contacts AWS (aws-verification@amazon.com or a free Account-and-billing Support case).
- **Decision:** the reader is built with a second AWS AI path (Rekognition DetectText) so the loop works end to end even while Bedrock is blocked. Bedrock stays the primary reader; the fallback is labelled in the app and logs.
- Next: decision engine + unit tests (offline), Bedrock reader, Polly voice, Telegram handlers, SAM template, first deploy.
