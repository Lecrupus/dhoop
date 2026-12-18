#!/usr/bin/env bash
# One-command deploy to ap-southeast-2. Uses plain AWS CLI (SAM transform runs in CloudFormation).
#   scripts/deploy.sh [BotUsername]
#   ALERT_EMAIL=you@example.com scripts/deploy.sh    # once; later deploys keep it
set -euo pipefail
export MSYS_NO_PATHCONV=1 AWS_PAGER=""
cd "$(dirname "$0")/.."
REGION=ap-southeast-2
STACK=${STACK:-dhoop}
AWS=${AWS:-aws}
ACCOUNT=$("$AWS" sts get-caller-identity --query Account --output text)
ARTIFACTS="dhoop-artifacts-${ACCOUNT}-${REGION}"
"$AWS" s3api head-bucket --bucket "$ARTIFACTS" --region "$REGION" >/dev/null 2>&1 || \
  "$AWS" s3api create-bucket --bucket "$ARTIFACTS" --region "$REGION" \
    --create-bucket-configuration LocationConstraint="$REGION" >/dev/null

rm -rf build && mkdir -p build .aws-sam
cp -r backend/dhoop build/dhoop
cp -r web build/web
find build -name __pycache__ -prune -exec rm -rf {} +

"$AWS" cloudformation package --region "$REGION" --template-file infra/template.yaml \
  --s3-bucket "$ARTIFACTS" --s3-prefix "$STACK" --output-template-file .aws-sam/packaged.yaml >/dev/null
PARAMS=("Version=$(git rev-parse --short HEAD)")
BOT=${1:-$("$AWS" ssm get-parameter --region "$REGION" --name /dhoop/telegram/username --query Parameter.Value --output text 2>/dev/null || true)}
if [ -n "${ALERT_EMAIL:-}" ]; then PARAMS+=("AlertEmail=$ALERT_EMAIL"); fi
if [ -n "$BOT" ]; then PARAMS+=("BotUsername=$BOT"); fi
"$AWS" cloudformation deploy --region "$REGION" --stack-name "$STACK" --template-file .aws-sam/packaged.yaml \
  --capabilities CAPABILITY_IAM CAPABILITY_AUTO_EXPAND --no-fail-on-empty-changeset \
  --parameter-overrides "${PARAMS[@]}"
"$AWS" cloudformation describe-stacks --region "$REGION" --stack-name "$STACK" \
  --query "Stacks[0].Outputs[].[OutputKey,OutputValue]" --output text
