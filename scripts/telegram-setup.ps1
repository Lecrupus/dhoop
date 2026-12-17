# One-time Telegram setup. Run in PowerShell from the repo root:
#   .\scripts\telegram-setup.ps1
# It asks for the BotFather token (input hidden), stores it in AWS SSM as a SecureString,
# and points the bot at Dhoop's webhook. The token never goes into chat, files or git.
$ErrorActionPreference = "Stop"
$Region = "ap-southeast-2"
$aws = (Get-Command aws -ErrorAction SilentlyContinue).Source
if (-not $aws) { $aws = "$env:LOCALAPPDATA\Programs\Amazon\AWSCLIV2\aws.exe" }

$secure = Read-Host -AsSecureString "Paste the token from @BotFather (hidden)"
$token = [System.Net.NetworkCredential]::new("", $secure).Password.Trim()
if ($token -notmatch '^\d+:[A-Za-z0-9_-]{30,}$') { throw "That doesn't look like a BotFather token." }

$me = Invoke-RestMethod "https://api.telegram.org/bot$token/getMe"
if (-not $me.ok) { throw "Telegram rejected the token." }
$username = $me.result.username

& $aws ssm put-parameter --region $Region --name "/dhoop/telegram/token" --type SecureString --value $token --overwrite | Out-Null
& $aws ssm put-parameter --region $Region --name "/dhoop/telegram/username" --type String --value $username --overwrite | Out-Null

$api = & $aws cloudformation describe-stacks --region $Region --stack-name dhoop --query "Stacks[0].Outputs[?OutputKey=='WebhookUrl'].OutputValue" --output text
$secret = & $aws ssm get-parameter --region $Region --name "/dhoop/telegram/webhook-secret" --with-decryption --query Parameter.Value --output text
$body = @{ url = $api; secret_token = $secret; allowed_updates = @("message", "callback_query"); drop_pending_updates = $true } | ConvertTo-Json
$hook = Invoke-RestMethod -Method Post -ContentType "application/json" -Body $body "https://api.telegram.org/bot$token/setWebhook"
if (-not $hook.ok) { throw "setWebhook failed: $($hook.description)" }

$cmds = @{ commands = @(
  @{ command = "start";  description = "शुरू कीजिए" },
  @{ command = "family"; description = "परिवार के लिए लिंक" },
  @{ command = "delete"; description = "मेरा सारा डेटा मिटाइए" },
  @{ command = "help";   description = "मदद" }) } | ConvertTo-Json -Depth 4
Invoke-RestMethod -Method Post -ContentType "application/json; charset=utf-8" -Body ([Text.Encoding]::UTF8.GetBytes($cmds)) "https://api.telegram.org/bot$token/setMyCommands" | Out-Null

$token = $null
Write-Host "Done. Bot @$username is connected to Dhoop. Tell Claude: 'token done'." -ForegroundColor Green
