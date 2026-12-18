# How well does it read?

Two kinds of pictures, never mixed:

- **Real photos** (`photos/`, git-ignored; labels in `labels.csv`): 2 so far. Results: [summary.md](summary.md).
- **Drawn screens** (synthetic, made by `make_synthetic.py` with fixed seeds): 3 rounds of 64, eight conditions each. Results: [round 1](synthetic_summary.md), [round 2](holdout_summary.md), [round 3](final_summary.md).

**Product as deployed, all rounds: 191/192 exact, 0 wrong, 1 asked again. Rekognition alone: 53/192.**

## Read this before quoting the numbers
- Rounds 1 and 2 were used to find faults and choose the model, so they are not independent tests.
- Round 3 was drawn after that. Run once, the product got 63/64, misreading 110 as 100. We then added reading twice and re-ran all three rounds. So the final 64/64 is also not fully independent.
- In rounds 1 and 2 the Nova and Rekognition rows are from before the model change; the "dhoop" row is the current product.
- Five vision models were tried on the 13 screens Nova Lite got wrong, 8 it got right, and both real photos: Qwen3-VL 23/23 (median 1.7 s), Kimi K2.5 23/23 (7.4 s), Mistral Large 3 12/23. Nova Lite and Nova Pro were measured on full rounds.
- Drawn digits are cleaner than some real LCDs. Real photos are what count, and we need more of them.

## Run it
```bash
python eval/make_synthetic.py final && python eval/run_eval.py --set final
python eval/run_eval.py        # real photos: put them in eval/photos/ and label them in labels.csv
```
"Wrong but acted on" matters most: a confident misread. Asking again is safe.
