"""One isolated buyer per wallet, speaking UTF-8 JSON Lines."""

import json
import os
import select
import subprocess
import time

from market82.engine import InvalidOrder as InvalidAction
from .isolation import launch

MAX_REPLY = 4096
TIMEOUT = 5.0


def exchange(proc, data, timeout=TIMEOUT):
    """Bound both writes and reads, including an unterminated line or a buyer that stops reading."""
    left = memoryview(data)
    result = bytearray()
    deadline = time.monotonic() + timeout
    while True:
        delay = deadline - time.monotonic()
        if delay <= 0:
            raise InvalidAction("Buyer timeout")
        ready, writable, _ = select.select([proc.stdout], [proc.stdin] if left else [], [], delay)
        if ready:
            chunk = os.read(proc.stdout.fileno(), MAX_REPLY + 1)
            if not chunk:
                raise InvalidAction("Buyer exited before replying")
            if left:
                raise InvalidAction("Buyer sent an unsolicited reply")
            result.extend(chunk)
            if len(result) > MAX_REPLY:
                raise InvalidAction("Action exceeds the line limit")
            if b"\n" in result:
                if result.index(b"\n") != len(result) - 1:
                    raise InvalidAction("Multiple replies to one view")
                return json.loads(result)
        if writable:
            try:
                left = left[os.write(proc.stdin.fileno(), left[:4096]) :]
            except BrokenPipeError as exc:
                raise InvalidAction("Buyer closed its input") from exc


class Entrant:
    def __init__(self, folder):
        self.p = launch(folder.resolve())
        self.first = True
        self.calls = 0

    def select(self, view):
        payload = (
            json.dumps(view, ensure_ascii=False, separators=(",", ":"), allow_nan=False).encode() + b"\n"
        )
        move = exchange(self.p, payload, 15.0 if self.first else TIMEOUT)
        self.first = False
        self.calls += 1
        return move

    def __enter__(self):
        return self

    def __exit__(self, kind, exc, tb):
        p = self.p
        try:
            if kind is None:
                p.stdin.close()
                try:
                    status = p.wait(timeout=TIMEOUT)
                except subprocess.TimeoutExpired as err:
                    raise InvalidAction("Buyer did not exit after the wallet") from err
                if status or p.stdout.read(1):
                    raise InvalidAction("Buyer exited unsuccessfully or emitted extra output")
        finally:
            if p.poll() is None:
                p.kill()
                p.wait()
            p.stdin.close()
            p.stdout.close()
