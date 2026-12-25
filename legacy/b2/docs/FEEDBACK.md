# PILOT feedback experiments

Existing commands keep their original disclosure and routing behavior. For an online experiment use
`python scripts/run_v1.py --methods pilot --seeds 200 --resample-roster --pi-grid .2 --feedback-delay 1 --feedback-rule wrong_priority --out results/_smoke/wrong`.
Choose uniform, wrong_priority or correct_priority. YAML equivalents are market.feedback.rule and v1.feedback_delay for the grid runner. The simulator also accepts market.feedback.mode and delay_L directly. The priority class has three times the disclosure probability of the other class. The expected overall probability is calibrated to market.feedback.correctness_prior (default 0.7972320077638494 from the historical PILOT runs). Impossible probabilities raise an error.

Enable `--single-step-trace` or market.pilot_v1.single_step_trace for PILOT v1 alone. Each run writes a separate *.pairs.jsonl under --out. A row compares the next choice with and without the most recently delivered label, keeping earlier updates intact, recording the affected seller's score difference when eligible for scoring. Runs without a new label between decisions produce no pair for that decision. Trace rows accumulate in memory per run.

For the 60-condition reproduction set OUTPUT_DIR to a fresh directory and run `bash scripts/run_feedback.sh`. TOKEN_MARKET_ROOT defaults to the script's repository, PYTHON defaults to python3; CONFIG_FILE, CACHE_FILE, SEEDS, JOBS and OPENBLAS_NUM_THREADS can also be set. Supply an absolute PYTHON path or a command available on PATH.
