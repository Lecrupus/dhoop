"""Run every labelled picture through each reader and compare with the truth.

    python eval/run_eval.py                  # real photos      -> results.csv, summary.md
    python eval/run_eval.py --set synthetic  # drawn screens    -> synthetic_results.csv, synthetic_summary.md
    python eval/run_eval.py --set holdout    # used to choose the model
    python eval/run_eval.py --set final      # drawn after every change; the published result

Readers: each Bedrock model alone, Rekognition alone (the "no generative AI" baseline), and
"dhoop": the exact chain the product runs (Qwen3-VL read twice, both must match; Nova Lite, then Rekognition, only if it is down).
"""
from __future__ import annotations

import argparse
import csv
import statistics
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import boto3
from botocore.config import Config

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "backend"))
from dhoop.reader import read_bp  # noqa: E402

FIELDS = ("systolic", "diastolic", "pulse")


class Paced:
    """Stay under this account's fixed limits per minute: Qwen3-VL 100, Nova Lite 10, Nova Pro 13."""
    GAP = {"qwen.qwen3-vl-235b-a22b": 0.8, "amazon.nova-lite-v1:0": 6.8, "amazon.nova-pro-v1:0": 5.2}

    def __init__(self, client):
        self.client, self.next, self.lock = client, {}, threading.Lock()

    def converse(self, **kw):
        m = kw["modelId"]
        with self.lock:
            at = max(time.time(), self.next.get(m, 0))
            self.next[m] = at + self.GAP.get(m, 6.8)
        time.sleep(max(0, at - time.time()))
        return self.client.converse(**kw)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--models", default="qwen.qwen3-vl-235b-a22b,amazon.nova-lite-v1:0,amazon.nova-pro-v1:0")
    ap.add_argument("--set", choices=("synthetic", "holdout", "final"))
    ap.add_argument("--product-only", action="store_true", help="re-run only the full product chain, keep the other rows")
    args = ap.parse_args()
    kind, folder, prefix = ("synthetic screens (drawn by eval/make_synthetic.py, not photos)", args.set, args.set + "_") \
        if args.set else ("real photos", "photos", "")
    region = "ap-southeast-2"
    patient = Config(retries={"max_attempts": 15, "mode": "adaptive"}, read_timeout=60)      # wait out throttling
    bedrock = Paced(boto3.client("bedrock-runtime", region_name=region, config=patient))
    rek = boto3.client("rekognition", region_name=region, config=patient)
    labels = list(csv.DictReader(open(HERE / f"{prefix}labels.csv", encoding="utf-8")))
    if not labels:
        sys.exit("eval/labels.csv has no rows yet.")
    rows = []
    variants = [(m, [m], bedrock, None) for m in args.models.split(",")] + [("rekognition", [], None, rek), ("dhoop (full chain)", ["qwen.qwen3-vl-235b-a22b", "amazon.nova-lite-v1:0"], bedrock, rek)]

    def one(job):
            lab, (name, models, br, rk) = job
            img = (HERE / folder / lab["file"]).read_bytes()
            truth = {f: int(lab[f]) if lab.get(f) else None for f in FIELDS}
            r = read_bp(img, bedrock=br, rekognition=rk, models=models, reads=2 if name.startswith("dhoop") else 1)
            got = {f: getattr(r, f) for f in FIELDS}
            errs = [a["error"] for a in r.attempts if a.get("error") and not a["error"].startswith("schema")]
            if errs:      # throttling or an outage is not a misread
                raise RuntimeError(f"{lab['file']} / {name}: {errs[0]}")
            return {"file": lab["file"], "condition": lab.get("condition", ""), "reader": name, "ok": r.ok, "problem": r.problem or "",
                         "confidence": r.confidence, "read_by": r.model_id if r.ok else "",
                         **{f"true_{f}": truth[f] for f in FIELDS}, **{f"read_{f}": got[f] for f in FIELDS},
                         "exact": r.ok and all(got[f] == truth[f] for f in FIELDS if truth[f] is not None)}

    with ThreadPoolExecutor(10) as ex:
        run = [v for v in variants if not args.product_only or v[0].startswith("dhoop")]
        rows = list(ex.map(one, [(lab, v) for v in run for lab in labels]))
    if args.product_only:
        fix = lambda k, v: v == "True" if k in ("ok", "exact") else int(v) if v and k.startswith(("true_", "read_")) and k != "read_by" else v
        old = [{k: fix(k, v) for k, v in r.items()} for r in csv.DictReader(open(HERE / f"{prefix}results.csv", encoding="utf-8"))]
        rows = [r for r in old if not r["reader"].startswith("dhoop")] + rows
        variants = [v for v in variants if any(r["reader"] == v[0] for r in rows)]
    with open(HERE / f"{prefix}results.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader(); w.writerows(rows)

    out = [f"# Accuracy results\n\n{len(labels)} {kind}, run {time.strftime('%Y-%m-%d %H:%M')}, region {region}.\n",
           "| Reader | Exact (all 3) | Wrong but acted on | Asked for retake | SYS exact | DIA exact | PUL exact | Mean abs error SYS |",
           "|---|---|---|---|---|---|---|---|"]
    for name, *_ in variants:
        rs = [r for r in rows if r["reader"] == name]
        n = len(rs)
        acted = [r for r in rs if r["ok"]]
        exact = sum(r["exact"] for r in rs)
        wrong = sum(1 for r in acted if not r["exact"])
        pct = lambda k: f"{100 * k / n:.0f}%"
        field = lambda f: pct(sum(1 for r in acted if r[f"read_{f}"] == r[f"true_{f}"]))
        mae = statistics.mean([abs(r["read_systolic"] - r["true_systolic"]) for r in acted]) if acted else float("nan")
        out.append(f"| {name} | {exact}/{n} ({pct(exact)}) | {wrong} | {n - len(acted)} | {field('systolic')} | "
                   f"{field('diastolic')} | {field('pulse')} | {'–' if mae != mae else f'{mae:.1f}'} |")
    out.append("\n\"Wrong but acted on\" is the number that matters for safety: a confident misread. Retakes are safe.")
    if args.set:
        conds = list(dict.fromkeys(r["condition"] for r in rows))
        out += ["\n## Exact readings by condition (wrong but acted on, in brackets)\n", "| Condition | " + " | ".join(v[0] for v in variants) + " |",
                "|---|" + "---|" * len(variants)]
        for c in conds:
            cells = []
            for name, *_ in variants:
                rs = [r for r in rows if r["reader"] == name and r["condition"] == c]
                cells.append(f"{sum(r['exact'] for r in rs)}/{len(rs)} ({sum(r['ok'] and not r['exact'] for r in rs)})")
            out.append(f"| {c} | " + " | ".join(cells) + " |")
    (HERE / f"{prefix}summary.md").write_text("\n".join(out) + "\n", encoding="utf-8")
    print("\n".join(out))


if __name__ == "__main__":
    main()
