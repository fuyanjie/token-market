"""Exercise the same mount, environment and process boundaries that the judge uses."""

import json
import os
from pathlib import Path
import tempfile

from .isolation import launch

PROGRAM = r"""
import json, math, os, random, statistics, sys
from pathlib import Path
# Only these two files are staged for the buyer. No host credentials or previous wallet state.
sentinel = json.loads(Path('model.json').read_text())["sentinel"]
assert not Path(sentinel).exists()
assert "TM_OPERATOR_MARKER" not in os.environ
assert set(os.listdir("/buyer")) == {"buyer.py", "model.json"}
assert not Path("/proc").exists() and not Path("/home").exists()
assert not Path("/tmp/last_wallet").exists()
Path("/tmp/last_wallet").write_text("test")
try:
    Path("model.json").write_text("bad")
except OSError:
    pass
else:
    raise AssertionError("Model is writable")
print(json.dumps({"runtime": sys.version.split()[0], "ok": True}))
"""


def check():
    os.environ["TM_OPERATOR_MARKER"] = "operator"
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp)
        (path / "buyer.py").write_text(PROGRAM)
        (path / "private-marker").write_text("unexposed file")
        (path / "model.json").write_text(json.dumps({"sentinel": str(path / "private-marker")}))
        for n in range(2):
            p = launch(path)
            data, _ = p.communicate(timeout=15)
            if p.returncode or not json.loads(data)["ok"]:
                raise RuntimeError(
                    "Cannot isolate policies. Check bwrap, user namespaces and the Python runtime."
                )
            print("Wallet", n + 1, "isolated", data.decode().strip())
    del os.environ["TM_OPERATOR_MARKER"]


if __name__ == "__main__":
    check()
