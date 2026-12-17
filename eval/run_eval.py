"""Run every labelled photo through the reader and compare with the human-read truth.

    python eval/run_eval.py [--models amazon.nova-lite-v1:0,amazon.nova-pro-v1:0]
"""
from __future__ import annotations

import argparse
import csv
import statistics
import sys
import time
from pathlib import Path

import boto3

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "backend"))
from dhoop.reader import read_bp  # noqa: E402

FIELDS = ("systolic", "diastolic", "pulse")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--models", default="amazon.nova-lite-v1:0,amazon.nova-pro-v1:0")
    args = ap.parse_args()
    region = "ap-southeast-2"
    bedrock = boto3.client("bedrock-runtime", region_name=region)
    rek = boto3.client("rekognition", region_name=region)
    labels = list(csv.DictReader(open(HERE / "labels.csv", encoding="utf-8")))
    if not labels:
        sys.exit("eval/labels.csv has no rows yet.")
    rows = []
    variants = [(m, [m], bedrock, None) for m in args.models.split(",")] + [("rekognition", [], None, rek)]
    for lab in labels:
        img = (HERE / "photos" / lab["file"]).read_bytes()
        truth = {f: int(lab[f]) if lab.get(f) else None for f in FIELDS}
        for name, models, br, rk in variants:
            r = read_bp(img, bedrock=br, rekognition=rk, models=models)
            got = {f: getattr(r, f) for f in FIELDS}
            rows.append({"file": lab["file"], "reader": name, "ok": r.ok, "problem": r.problem or "",
                         "confidence": r.confidence, "latency_ms": r.latency_ms,
                         **{f"true_{f}": truth[f] for f in FIELDS}, **{f"read_{f}": got[f] for f in FIELDS},
                         "exact": r.ok and all(got[f] == truth[f] for f in FIELDS if truth[f] is not None)})
            time.sleep(0.2)
    with open(HERE / "results.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader(); w.writerows(rows)

    out = [f"# Accuracy results\n\n{len(labels)} real photos, run {time.strftime('%Y-%m-%d %H:%M')} IST, region {region}.\n",
           "| Reader | Exact (all 3) | Wrong but acted on | Asked for retake | SYS exact | DIA exact | PUL exact | Mean abs error SYS | Median latency |",
           "|---|---|---|---|---|---|---|---|---|"]
    for name, *_ in variants:
        rs = [r for r in rows if r["reader"] == name]
        n = len(rs)
        acted = [r for r in rs if r["ok"]]
        exact = sum(r["exact"] for r in rs)
        wrong = sum(1 for r in acted if not r["exact"])
        pct = lambda k: f"{100 * k / n:.0f}%"
        field = lambda f: pct(sum(1 for r in acted if r[f"read_{f}"] == r[f"true_{f}"]))
        mae = statistics.mean([abs(r["read_systolic"] - r["true_systolic"]) for r in acted]) if acted else float("nan")
        lat = statistics.median([r["latency_ms"] for r in rs])
        out.append(f"| {name} | {exact}/{n} ({pct(exact)}) | {wrong} | {n - len(acted)} | {field('systolic')} | "
                   f"{field('diastolic')} | {field('pulse')} | {mae:.1f} | {lat:.0f} ms |")
    out.append("\n\"Wrong but acted on\" is the number that matters for safety: a confident misread. Retakes are safe.")
    (HERE / "summary.md").write_text("\n".join(out) + "\n", encoding="utf-8")
    print("\n".join(out))


if __name__ == "__main__":
    main()
