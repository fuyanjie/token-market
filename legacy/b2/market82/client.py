"""JSON Lines client. One process represents a single buyer in one wallet."""

import json
import os
import sys
import subprocess
from pathlib import Path


def serve(policy):
    for line in sys.stdin:
        view = json.loads(line)
        print(json.dumps(policy.select(view), ensure_ascii=False, allow_nan=False), flush=True)


class External:
    def __init__(self, source):
        parent = Path(__file__).resolve().parents[1]
        path = Path(source).resolve()
        if path.is_dir():
            command = [sys.executable, "-I", "-S", "-B", "-u", "buyer.py", "model.json"]
        else:
            command = [sys.executable, "-u", str(path)]
        self.process = subprocess.Popen(
            command,
            cwd=path if path.is_dir() else None,
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            text=True,
            encoding="utf-8",
            env={**os.environ, "PYTHONPATH": str(parent)},
        )
        self.calls = 0

    def select(self, view):
        proc = self.process
        proc.stdin.write(
            json.dumps(view, ensure_ascii=False, allow_nan=False, separators=(",", ":")) + "\n"
        )
        proc.stdin.flush()
        reply = proc.stdout.readline()
        if not reply:
            raise RuntimeError("The external policy ended before sending an action")
        self.calls += 1
        return json.loads(reply)

    def close(self):
        self.process.stdin.close()
        code = self.process.wait()
        self.process.stdout.close()
        if code:
            raise RuntimeError("Buyer process exited with status " + str(code))

    def __enter__(self):
        return self

    def __exit__(self, *args):
        self.close()


class Trace:
    """Store only the decision views and actions of the buyer who requested the trace."""

    def __init__(self, bot, f):
        self.bot = bot
        self.f = f

    def select(self, v):
        action = self.bot.select(v)
        self.f.write(
            json.dumps(
                dict(view=v, action=action), ensure_ascii=False, allow_nan=False, separators=(",", ":")
            )
            + "\n"
        )
        return action
