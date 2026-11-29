# v6 reproducibility

Run from the repository root using the cache-backed Python environment. Use a fresh checkout for T4 and T5 because their scripts write result files beside the scripts. The downstream studies use the frozen v1.1 model implementations.

| Study | Archived result | Reproduction |
|---|---|---|
| Buyer feedback | [20 paired markets and the single-step trace](feedback/RESULTS.md) | Run the feedback commands below. |
| Disclosure | [Four public signals at matched spend](quality_disclosure/RESULTS.md) | Run the disclosure command below. |
| T4 | [Budgeted audit replay](t4/RESULTS.md) | Replay the archived predictions and order logs. |
| T5 | [Budget-matched seller recommendation](t5/RESULTS.md) | Verify the frozen order stream or rerun calibration and evaluation. |

```bash
OUTPUT_DIR=results/_smoke/v6-feedback bash scripts/run_feedback.sh
python results/v6/feedback/aggregate.py results/_smoke/v6-feedback
python scripts/run_disclosure.py --out results/_smoke/v6-disclosure
python results/v6/t4/replay.py
python results/v6/t5/verify.py
python results/v6/t5/run.py
```

To refit the archived T4 risk scores, extract the synthetic logs into the input directory and run the scorer from the repository root.

```bash
tar -xzf results/v6/t4/inputs/raw_logs.tar.gz -C results/v6/t4/inputs
python results/v6/t4/inputs/run_risk.py
```
