"""Run the selected cases in separate processes and verify full channel traces."""

import json
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent


def main(names):
    cases = json.loads((HERE / "cases.json").read_text())
    names = names or ["base", "wind", "wind17", "load", "ref_clip", "ref_q_fast"]
    if names == ["all"]:
        names = list(cases)
    if names == ["regression"]:
        names = [k for k in cases if k != "ref_q"]
    if set(names) - cases.keys():
        raise ValueError("Unknown case")
    report = Path(tempfile.mkdtemp(prefix="suite61_"))
    print("Logs:", report, flush=True)
    runs = []
    for name in names:
        log = report / (name + ".log")
        with log.open("w") as dest:
            proc = subprocess.run(
                [
                    sys.executable,
                    "-u",
                    str(HERE / "run.py"),
                    name,
                    *cases[name].split(),
                ],
                stdout=dest,
                stderr=subprocess.STDOUT,
            )
        if proc.returncode:
            raise RuntimeError("See " + str(log))
        root = Path(log.read_text(errors="replace").splitlines()[0])
        if not (root / "init.json").exists():
            raise RuntimeError("Incomplete run: " + str(log))
        runs.append(root)
        print(name, root, flush=True)
    return subprocess.call([sys.executable, str(HERE / "verify.py"), *map(str, runs)])


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
