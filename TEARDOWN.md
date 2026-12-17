# Teardown (after judging, about mid-January 2027)

Keep the stack up for 3–4 weeks after submission. Then, from the repo root:

```bash
# 1. Stop the morning nudges and the bot
aws scheduler list-schedules --region ap-southeast-2 --group-name dhoop-nudges --query "Schedules[].Name" --output text
#    (delete each: aws scheduler delete-schedule --region ap-southeast-2 --group-name dhoop-nudges --name <name>)
curl -s "https://api.telegram.org/bot<TOKEN>/deleteWebhook"

# 2. Empty the photo bucket (CloudFormation can't delete a non-empty bucket)
aws s3 rm s3://<PhotoBucket> --recursive --region ap-southeast-2

# 3. Delete the stack: Lambda, API, DynamoDB, Step Functions, Scheduler group, roles, logs, dashboard
aws cloudformation delete-stack --region ap-southeast-2 --stack-name dhoop

# 4. Remove the deploy artifacts bucket and the SSM parameters
aws s3 rb s3://dhoop-artifacts-<account>-ap-southeast-2 --force
aws ssm delete-parameters --region ap-southeast-2 --names /dhoop/telegram/token /dhoop/telegram/webhook-secret
```

Deleting is irreversible: the DynamoDB table (elders' readings) goes with the stack. Export anything you want to keep first.
