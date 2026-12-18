"""Draw labelled SYNTHETIC BP screens to stress the readers. Not real photos, and never counted as such.

    python eval/make_synthetic.py            # -> eval/synthetic/ + synthetic_labels.csv  (used to find faults)
    python eval/make_synthetic.py holdout    # used to choose the model
    python eval/make_synthetic.py final      # drawn after every change; the published result

Eight conditions x eight readings = 64 images: seven-segment digits, with the clutter real machines
show (date, time, memory number) and the faults real photos have (tilt, blur, glare, dim light, distance).
"""
import csv
import random
import sys
from pathlib import Path

import cv2
import numpy as np

HERE = Path(__file__).resolve().parent
SET = sys.argv[1] if len(sys.argv) > 1 else "synthetic"
SEED = {"synthetic": 1812, "holdout": 2012, "final": 2112}[SET]
OUT = HERE / SET
SEG = {0: "abcdef", 1: "bc", 2: "abged", 3: "abgcd", 4: "fgbc", 5: "afgcd", 6: "afgedc", 7: "abc", 8: "abcdefg", 9: "abcdfg"}
CONDITIONS = ("clean", "tilt", "blur", "glare", "dim", "far", "noisy", "tilt+glare+dim")


def digit(img, n, x, y, w, h, ink):
    t, g = max(3, int(w * .17)), max(1, int(w * .03))
    m = y + h // 2
    bars = {"a": ((x + g + t // 2, y), (x + w - g - t // 2, y + t)), "g": ((x + g + t // 2, m - t // 2), (x + w - g - t // 2, m + t // 2)),
            "d": ((x + g + t // 2, y + h - t), (x + w - g - t // 2, y + h)), "f": ((x, y + g + t // 2), (x + t, m - g)),
            "b": ((x + w - t, y + g + t // 2), (x + w, m - g)), "e": ((x, m + g), (x + t, y + h - g - t // 2)),
            "c": ((x + w - t, m + g), (x + w, y + h - g - t // 2))}
    for s in SEG[n]:
        cv2.rectangle(img, *bars[s], ink, -1)


def number(img, n, right, y, w, h, ink):
    for i, ch in enumerate(reversed(str(n))):
        digit(img, int(ch), right - (i + 1) * w - i * int(w * .28), y, w, h, ink)


def screen(s, d, p, rng):
    """One of three layouts, so the reader can't rely on a single machine's look."""
    body, lcd, ink = (228, 230, 232), rng.choice([(150, 168, 158), (168, 178, 170), (140, 160, 150)]), (38, 44, 40)
    img = np.full((1000, 900, 3), body, np.uint8)
    cv2.rectangle(img, (110, 120), (790, 800), (70, 72, 74), -1)
    cv2.rectangle(img, (135, 145), (765, 775), lcd, -1)
    lay = rng.randrange(3)
    labels = [("SYS", "mmHg"), ("DIA", "mmHg"), ("PULSE", "/min")] if lay != 1 else [("SYS.", "kPa/mmHg"), ("DIA.", ""), ("PUL", "")]
    for (a, b), y in zip(labels, (200, 400, 620)):
        cv2.putText(img, a, (155, y + 40), 0, .85, ink, 2, cv2.LINE_AA)
        cv2.putText(img, b, (155, y + 72), 0, .55, ink, 1, cv2.LINE_AA)
    number(img, s, 735, 185, 95, 170, ink)
    number(img, d, 735, 385, 95, 170, ink)
    number(img, p, 735, 610, 66, 118, ink)
    if lay == 0:      # date and time
        cv2.putText(img, f"{rng.randint(1, 12)}/{rng.randint(1, 28)}  {rng.randint(5, 8)}:{rng.randint(10, 59)} AM", (160, 755), 0, .7, ink, 2, cv2.LINE_AA)
    elif lay == 2:    # memory slot
        cv2.putText(img, f"M {rng.randint(10, 60)}", (160, 755), 0, .8, ink, 2, cv2.LINE_AA)
    cv2.circle(img, (450, 890), 48, (150, 110, 70), -1)
    cv2.putText(img, "START", (408, 897), 0, .7, (255, 255, 255), 2, cv2.LINE_AA)
    return img


def spoil(img, how, rng, np_rng):
    h, w = img.shape[:2]
    if "tilt" in how:
        a, k = rng.choice([-1, 1]) * rng.uniform(12, 20), rng.uniform(.05, .11)
        img = cv2.warpAffine(img, cv2.getRotationMatrix2D((w / 2, h / 2), a, .82), (w, h), borderValue=(120, 135, 150))
        src = np.float32([[0, 0], [w, 0], [w, h], [0, h]])
        img = cv2.warpPerspective(img, cv2.getPerspectiveTransform(src, np.float32([[w * k, h * k], [w, 0], [w * (1 - k), h], [0, h * (1 - k)]])), (w, h), borderValue=(120, 135, 150))
    if "glare" in how:
        m = np.zeros((h, w), np.float32)
        cv2.ellipse(m, (rng.randint(300, 620), rng.randint(250, 620)), (rng.randint(90, 150), rng.randint(40, 80)), rng.randint(0, 180), 0, 360, 1, -1)
        m = cv2.GaussianBlur(m, (0, 0), 28)[..., None] * .85
        img = (img * (1 - m) + 255 * m).astype(np.uint8)
    if "dim" in how:
        img = np.clip(img * rng.uniform(.22, .32) * np.array([.8, .95, 1.1]), 0, 255).astype(np.uint8)
        img = np.clip(img + np_rng.normal(0, 5, img.shape), 0, 255).astype(np.uint8)
    if how == "blur":
        img = cv2.GaussianBlur(img, (0, 0), rng.uniform(7, 10))
    if how == "far":
        small = cv2.resize(img, None, fx=.2, fy=.2, interpolation=cv2.INTER_AREA)
        img = np.full((h, w, 3), (120, 135, 150), np.uint8)
        y, x = rng.randint(80, h - small.shape[0] - 80), rng.randint(60, w - small.shape[1] - 60)
        img[y:y + small.shape[0], x:x + small.shape[1]] = small
    if how == "noisy":
        img = np.clip(img + np_rng.normal(0, 38, img.shape), 0, 255).astype(np.uint8)
    return img


def main():
    OUT.mkdir(exist_ok=True)
    rng, np_rng, rows = random.Random(SEED), np.random.default_rng(SEED), []
    for how in CONDITIONS:
        for i in range(8):
            s = rng.randint(98, 208)
            d = rng.randint(55, min(120, s - 25))
            p = rng.randint(52, 118)
            name = f"{how.replace('+', '-')}-{i + 1}.jpg"
            q = 35 if how == "noisy" else 88
            cv2.imwrite(str(OUT / name), spoil(screen(s, d, p, rng), how, rng, np_rng), [cv2.IMWRITE_JPEG_QUALITY, q])
            rows.append({"file": name, "systolic": s, "diastolic": d, "pulse": p, "condition": how})
    with open(HERE / f"{SET}_labels.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
    print(len(rows), SET, "screens")


if __name__ == "__main__":
    main()
