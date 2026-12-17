# Accuracy test: Bedrock vs the true numbers

Real photos of BP machine screens, taken by the team after real readings. No faces, no names.

1. Put photos in `eval/photos/` (git-ignored; they stay off GitHub).
2. Write the true numbers, read by a person from the screen, in `eval/labels.csv`:
   `file,systolic,diastolic,pulse,machine,light,taken_by`
3. Run `python eval/run_eval.py`. Results go to `eval/results.csv` and `eval/summary.md`; commit both.

Metrics: exact match on all three numbers; per-field exact %; mean absolute error; how often it correctly asks for a retake instead of guessing. Each photo also runs through the Rekognition fallback.
