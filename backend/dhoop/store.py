"""DynamoDB single-table access.

Keys (PK / SK):
  USER#<key>      PROFILE              consent, chat_id, step, lat/lon (city level), walk time, normal BP, family
  USER#<key>      READING#<iso>        one reading + decision (no photo; the photo is in S3 for 7 days)
  USER#<key>      TOKEN#<kind>         a Step Functions task token waiting on this person
  FAMCODE#<code>  LINK                 one-time family link code -> elder key (expires in 2 days)
  FAMILY#<key>    PROFILE              a family member: chat_id + which elders they watch
  UPDATE#<id>     SEEN                 Telegram update de-duplication (expires in 1 day)
  PILOTCODE#<c>   LINK                 one-time link for a real, consenting elder (expires in 7 days)
  STATS           PILOT|VISITOR|TEST   counters: pilot elders (published) | anyone else | team testers
  STATS           FIRST                which pilot morning may be shown, and whose (never published as a key)
  DEMO#<id>       RUN                  a judge-page demo run (expires in 1 day)
  RATE#<ip>#<day> COUNT                judge-page rate limit
"""
from __future__ import annotations

import hashlib
import secrets
import statistics
import time
from decimal import Decimal
from typing import Optional

from boto3.dynamodb.conditions import Key


def _dec(v):
    if isinstance(v, float):
        return Decimal(str(v))
    if isinstance(v, dict):
        return {k: _dec(x) for k, x in v.items() if x is not None}
    if isinstance(v, list):
        return [_dec(x) for x in v]
    return v


def plain(v):
    """DynamoDB Decimals back to int/float for JSON."""
    if isinstance(v, Decimal):
        return int(v) if v == v.to_integral_value() else float(v)
    if isinstance(v, dict):
        return {k: plain(x) for k, x in v.items()}
    if isinstance(v, list):
        return [plain(x) for x in v]
    return v


def user_key(chat_id, salt: str) -> str:
    """A stable pseudonymous key; the raw Telegram ID is never used as a key."""
    return hashlib.sha256(f"{salt}:{chat_id}".encode()).hexdigest()[:20]


class Store:
    def __init__(self, table):
        self.t = table

    # -- idempotency ----------------------------------------------------------
    def first_time_seen(self, update_id) -> bool:
        try:
            self.t.put_item(Item={"PK": f"UPDATE#{update_id}", "SK": "SEEN", "ttl": int(time.time()) + 86400},
                            ConditionExpression="attribute_not_exists(PK)")
            return True
        except self.t.meta.client.exceptions.ConditionalCheckFailedException:
            return False

    # -- profiles -------------------------------------------------------------
    def get_profile(self, key: str, family: bool = False) -> Optional[dict]:
        pk = ("FAMILY#" if family else "USER#") + key
        item = self.t.get_item(Key={"PK": pk, "SK": "PROFILE"}).get("Item")
        return plain(item) if item else None

    def put_profile(self, key: str, profile: dict, family: bool = False):
        pk = ("FAMILY#" if family else "USER#") + key
        self.t.put_item(Item=_dec({**profile, "PK": pk, "SK": "PROFILE", "updated": int(time.time())}))

    def delete_user(self, key: str) -> int:
        """/delete: remove every item under this person. Returns how many were removed."""
        n = 0
        for pk in (f"USER#{key}", f"FAMILY#{key}"):
            resp = self.t.query(KeyConditionExpression=Key("PK").eq(pk))
            with self.t.batch_writer() as bw:
                for it in resp.get("Items", []):
                    bw.delete_item(Key={"PK": it["PK"], "SK": it["SK"]})
                    n += 1
        return n

    # -- readings -------------------------------------------------------------
    def add_reading(self, key: str, iso: str, item: dict):
        self.t.put_item(Item=_dec({**item, "PK": f"USER#{key}", "SK": f"READING#{iso}"}))

    def recent_readings(self, key: str, limit: int = 10) -> list:
        resp = self.t.query(KeyConditionExpression=Key("PK").eq(f"USER#{key}") & Key("SK").begins_with("READING#"),
                            ScanIndexForward=False, Limit=limit)
        return [plain(i) for i in resp.get("Items", [])]

    def own_normal_systolic(self, key: str, profile: Optional[dict]) -> Optional[int]:
        """Median systolic of his last 7 green/yellow readings (needs 3), else what he told us."""
        vals = [r["systolic"] for r in self.recent_readings(key, 7)
                if r.get("level") in ("green", "yellow") and r.get("systolic")]
        if len(vals) >= 3:
            return int(statistics.median(vals))
        return (profile or {}).get("normal_systolic")

    # -- task tokens ----------------------------------------------------------
    def put_token(self, key: str, kind: str, token: str, execution: str = "", why: str = ""):
        self.t.put_item(Item={"PK": f"USER#{key}", "SK": f"TOKEN#{kind}", "token": token,
                              "execution": execution, "why": why, "ttl": int(time.time()) + 6 * 3600})

    def get_token(self, key: str, kind: str) -> Optional[dict]:
        """The waiting token's item (token, why), without taking it."""
        return self.t.get_item(Key={"PK": f"USER#{key}", "SK": f"TOKEN#{kind}"}).get("Item")

    def pop_token(self, key: str, kind: str) -> Optional[str]:
        resp = self.t.delete_item(Key={"PK": f"USER#{key}", "SK": f"TOKEN#{kind}"}, ReturnValues="ALL_OLD")
        return (resp.get("Attributes") or {}).get("token")

    # -- family link codes ----------------------------------------------------
    def new_family_code(self, elder_key: str) -> str:
        code = secrets.token_urlsafe(6).replace("-", "x").replace("_", "y")
        self.t.put_item(Item={"PK": f"FAMCODE#{code}", "SK": "LINK", "elder": elder_key,
                              "ttl": int(time.time()) + 2 * 86400})
        return code

    def use_family_code(self, code: str) -> Optional[str]:
        resp = self.t.delete_item(Key={"PK": f"FAMCODE#{code}", "SK": "LINK"}, ReturnValues="ALL_OLD")
        item = resp.get("Attributes")
        if not item or int(item.get("ttl", 0)) < time.time():
            return None
        return item["elder"]

    # -- pilot links -----------------------------------------------------------
    def new_pilot_code(self) -> str:
        code = secrets.token_urlsafe(9).replace("-", "x").replace("_", "y")
        self.t.put_item(Item={"PK": f"PILOTCODE#{code}", "SK": "LINK", "ttl": int(time.time()) + 7 * 86400})
        return code

    def use_pilot_code(self, code: str) -> bool:
        item = self.t.delete_item(Key={"PK": f"PILOTCODE#{code}", "SK": "LINK"}, ReturnValues="ALL_OLD").get("Attributes")
        return bool(item) and int(item.get("ttl", 0)) >= time.time()

    # -- the first real morning, shown on the public page only with his yes -------
    def offer_first_morning(self, key: str) -> bool:
        """Point the public card at his earliest morning reading, unless someone is already there."""
        resp = self.t.query(KeyConditionExpression=Key("PK").eq(f"USER#{key}") & Key("SK").begins_with("READING#"))
        sk = next((i["SK"] for i in resp.get("Items", []) if i.get("pilot_morning")), None)
        if not sk:
            return False
        try:
            self.t.put_item(Item={"PK": "STATS", "SK": "FIRST", "owner": key, "reading": sk},
                            ConditionExpression="attribute_not_exists(PK)")
            return True
        except self.t.meta.client.exceptions.ConditionalCheckFailedException:
            return False

    def withdraw_first_morning(self, key: str):
        try:
            self.t.delete_item(Key={"PK": "STATS", "SK": "FIRST"}, ConditionExpression="#o = :k",
                               ExpressionAttributeNames={"#o": "owner"}, ExpressionAttributeValues={":k": key})
        except self.t.meta.client.exceptions.ConditionalCheckFailedException:
            pass        # the card is someone else's, or empty

    def set_waited(self, key: str, reading_sk: str, waited: bool):
        self.t.update_item(Key={"PK": f"USER#{key}", "SK": reading_sk}, UpdateExpression="SET waited = :w",
                           ConditionExpression="attribute_exists(PK)", ExpressionAttributeValues={":w": waited})

    def first_morning(self) -> Optional[dict]:
        """What the page may show: no name, no key, no BP numbers, no place."""
        ref = self.t.get_item(Key={"PK": "STATS", "SK": "FIRST"}).get("Item")
        if not ref:
            return None
        r = plain(self.t.get_item(Key={"PK": f"USER#{ref['owner']}", "SK": ref["reading"]}).get("Item") or {})
        if not r.get("pilot_morning"):
            return None
        s, di, iso = r["systolic"], r["diastolic"], r["SK"][len("READING#"):]
        walk_h, usual, at_walk = r.get("walk_after_hour"), r.get("temp_at_usual_c"), r.get("temp_at_walk_c")
        moved = walk_h is not None and r.get("usual_hour") is not None and walk_h > r["usual_hour"]
        return {"date": iso[:10], "time": iso[11:16], "level": r["level"],
                "bp_level": "very_high" if s >= 180 or di >= 110 else "high" if s >= 160 or di >= 100 else
                            "low" if s < 90 else "below_limit",
                "from_photo": r.get("read_path") != "typed", "usual_hour": r.get("usual_hour"), "temp_usual_c": usual,
                "walk_after_hour": walk_h, "temp_walk_c": at_walk,
                "warmer_c": round(at_walk - usual, 1) if moved and None not in (at_walk, usual) else None,
                "waited": r.get("waited")}

    # -- counters -------------------------------------------------------------
    def bump(self, counters: dict, pk: str = "STATS", sk: str = "VISITOR"):
        if not counters:
            return
        names = {f"#k{i}": k for i, k in enumerate(counters)}
        values = {f":v{i}": _dec(v) for i, v in enumerate(counters.values())}
        expr = "ADD " + ", ".join(f"#k{i} :v{i}" for i in range(len(counters)))
        self.t.update_item(Key={"PK": pk, "SK": sk}, UpdateExpression=expr,
                           ExpressionAttributeNames=names, ExpressionAttributeValues=values)

    def stats(self) -> dict:
        """Published numbers: pilot elders only, plus how many other people tried the bot."""
        get = lambda sk: plain(self.t.get_item(Key={"PK": "STATS", "SK": sk}).get("Item") or {})
        out = {k: v for k, v in get("PILOT").items() if k not in ("PK", "SK")}
        first = self.first_morning()
        if first:
            out["first_morning"] = first
        out["visitors"] = max(0, int(get("VISITOR").get("elders_onboarded", 0)))
        return out

    def rate_ok(self, bucket: str, limit: int) -> bool:
        day = time.strftime("%Y-%m-%d")
        resp = self.t.update_item(Key={"PK": f"RATE#{bucket}#{day}", "SK": "COUNT"},
                                  UpdateExpression="ADD n :one SET #ttl = :ttl",
                                  ExpressionAttributeNames={"#ttl": "ttl"},
                                  ExpressionAttributeValues={":one": 1, ":ttl": int(time.time()) + 2 * 86400},
                                  ReturnValues="UPDATED_NEW")
        return int(resp["Attributes"]["n"]) <= limit

    # -- demo runs ------------------------------------------------------------
    def put_demo(self, demo_id: str, item: dict):
        self.t.put_item(Item=_dec({**item, "PK": f"DEMO#{demo_id}", "SK": "RUN", "ttl": int(time.time()) + 86400}))

    def get_demo(self, demo_id: str) -> Optional[dict]:
        item = self.t.get_item(Key={"PK": f"DEMO#{demo_id}", "SK": "RUN"}).get("Item")
        return plain(item) if item else None

    def update_demo(self, demo_id: str, **fields):
        names = {f"#f{i}": k for i, k in enumerate(fields)}
        values = {f":v{i}": _dec(v) for i, v in enumerate(fields.values())}
        self.t.update_item(Key={"PK": f"DEMO#{demo_id}", "SK": "RUN"},
                           UpdateExpression="SET " + ", ".join(f"#f{i} = :v{i}" for i in range(len(fields))),
                           ExpressionAttributeNames=names, ExpressionAttributeValues=values)
