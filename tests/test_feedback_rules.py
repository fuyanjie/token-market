import random

import pytest

from tokenmarket.feedback import FeedbackBuffer


@pytest.mark.parametrize("rule, favored", [("correct_priority", True), ("wrong_priority", False)])
def test_prior_calibration(rule, favored):
    prior = 0.8
    buf = FeedbackBuffer(1, 0.2, rule=rule, correctness_prior=prior)
    wrong, correct = buf.probabilities
    assert prior * correct + (1 - prior) * wrong == pytest.approx(0.2)
    assert buf.probabilities[favored] == pytest.approx(3 * buf.probabilities[not favored])


def test_infeasible_priority():
    with pytest.raises(ValueError, match="infeasible"):
        FeedbackBuffer(reveal_prob=1, rule="wrong_priority")


def test_default_feedback_preserves_random_stream():
    rng = random.Random(42)
    buf = FeedbackBuffer(1, 0.2, random.Random(42))
    for step in range(100):
        selected = rng.random() < 0.2
        assert buf.push(step, None, None, None, step % 2 == 0, 0, 100) == (
            selected, step + 1 if selected else None)


def test_legacy_uniform_probability_override():
    buf = FeedbackBuffer(reveal_prob=1)
    buf.pi = 0
    assert buf.push(0, None, None, None, True, 0, 1) == (False, None)


def test_trace_does_not_change_transactions(tmp_path):
    import json
    from scripts.run_v1 import main

    args = ["--methods", "pilot", "--pi-grid", "1", "--seeds", "20",
            "--n-tasks", "24", "--n-rounds", "3", "--backend-override", "mock"]
    logs = []
    for name, flags in (("off", []), ("on", ["--single-step-trace"])):
        dest = tmp_path / name
        main(args + flags + ["--out", str(dest), "--log-dir", str(dest / "logs")])
        rows = [json.loads(line) for line in next((dest / "logs").glob("*.jsonl")).read_text().splitlines()]
        for row in rows:
            row.pop("ts")
        logs.append(rows)
    assert logs[0] == logs[1]
    assert not list((tmp_path / "off").glob("*.pairs.jsonl"))
    pairs = list((tmp_path / "on").glob("*.pairs.jsonl"))
    assert len(pairs) == 1 and pairs[0].stat().st_size > 0
