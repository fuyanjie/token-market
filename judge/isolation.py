"""Linux operator launcher. Only a staged buyer and the standard library enter the sandbox."""

from pathlib import Path
import shutil
import subprocess
import sys
import sysconfig


def launch(folder):
    if sys.platform != "linux":
        raise RuntimeError("The blind runner needs Linux with unprivileged user namespaces")
    wrap = shutil.which("bwrap")
    prlimit = shutil.which("prlimit")
    if not wrap or not prlimit:
        raise RuntimeError("Install bubblewrap and util-linux on a dedicated Linux evaluator")
    version = f"python{sys.version_info.major}.{sys.version_info.minor}"
    stdlib = Path(sysconfig.get_path("stdlib")).resolve()
    binary = Path(sys.executable).resolve()
    runtime = "/runtime/lib/" + version
    args = [
        prlimit,
        "--cpu=30",
        "--as=536870912",
        "--fsize=1048576",
        "--",
        wrap,
        "--die-with-parent",
        "--new-session",
        "--unshare-all",
        "--clearenv",
        "--setenv",
        "LANG",
        "C.UTF-8",
        "--setenv",
        "PYTHONHASHSEED",
        "0",
        "--setenv",
        "PYTHONUTF8",
        "1",
        "--ro-bind",
        "/usr/lib",
        "/usr/lib",
        "--symlink",
        "usr/lib",
        "/lib",
    ]
    if Path("/usr/lib64").exists():
        args += ["--ro-bind", "/usr/lib64", "/usr/lib64", "--symlink", "usr/lib64", "/lib64"]
    args += [
        "--ro-bind",
        str(binary),
        "/runtime/bin/" + version,
        "--ro-bind",
        str(stdlib),
        runtime,
        "--tmpfs",
        runtime + "/site-packages",
        "--dev",
        "/dev",
        "--tmpfs",
        "/tmp",
        "--ro-bind",
        str(folder / "buyer.py"),
        "/buyer/buyer.py",
        "--ro-bind",
        str(folder / "model.json"),
        "/buyer/model.json",
        "--chdir",
        "/buyer",
        "--",
        "/runtime/bin/" + version,
        "-S",
        "-B",
        "-u",
        "/buyer/buyer.py",
        "/buyer/model.json",
    ]
    return subprocess.Popen(
        args,
        cwd="/",
        env={"PATH": "/usr/bin:/bin"},
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL,
        bufsize=0,
        close_fds=True,
    )
