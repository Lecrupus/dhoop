"""Make a one-time link for one real, consenting elder. Only people who join through such a
link count in the published "real mornings" numbers.

    python scripts/pilot_link.py [how_many]
"""
import sys
from pathlib import Path

import boto3

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))
from dhoop.store import Store  # noqa: E402

REGION = "ap-southeast-2"
out = {o["OutputKey"]: o["OutputValue"] for o in
       boto3.client("cloudformation", region_name=REGION).describe_stacks(StackName="dhoop")["Stacks"][0]["Outputs"]}
store = Store(boto3.resource("dynamodb", region_name=REGION).Table(out["Table"]))
bot = boto3.client("ssm", region_name=REGION).get_parameter(Name="/dhoop/telegram/username")["Parameter"]["Value"]
for _ in range(int(sys.argv[1]) if len(sys.argv) > 1 else 1):
    print(f"https://t.me/{bot}?start=pilot_{store.new_pilot_code()}")
