"""Start each case in a new PSS/E process and verify the recorded channels."""

import csv
import json
import subprocess
import sys
import tempfile
from pathlib import Path

from cases62 import CASES, HERE


def report(runs, dest):
    data = {}
    for d in runs:
        row = json.loads((d / "stats.json").read_text())
        data[row["name"]] = row
    fields = list(next(iter(data.values()))["2"])
    with (dest / "results.csv").open("w", newline="", encoding="utf-8-sig") as f:
        out = csv.writer(f)
        out.writerow(["case", "status", "seconds", "bus", *fields])
        for name, row in data.items():
            for b in ["2", "3"]:
                out.writerow(
                    [
                        name,
                        ",".join(row["fail"]) or "PASS",
                        row["stop"],
                        b,
                        *[row[b][k] for k in fields],
                    ]
                )
    if not all(not row["fail"] for row in data.values()):
        return False
    if "gradient" in data:
        ref = data["gradient"]["2"]
        for alt in ["fine", "prepared"]:
            if alt in data:
                s = data[alt]["2"]
                if (
                    abs(ref["vg_max"] - s["vg_max"]) > 0.5
                    or abs(ref["pmax"] - s["pmax"]) > 0.001
                ):
                    print("Grid time step or saved case mismatch:", alt)
                    return False
        if "short" in data and not ref["loss0"] > data["short"]["2"]["loss0"]:
            return False
    return True


def main(names):
    if names == ["all"]:
        names = list(CASES)
    if not names:
        names = ["prepared", "pose", "island_load", "clip"]
    if set(names) - CASES.keys():
        raise ValueError(list(CASES))
    out = Path(tempfile.mkdtemp(prefix="report62_"))
    print("Logs and results:", out, flush=True)
    runs = []
    for n in names:
        log = out / (n + ".log")
        with log.open("w") as f:
            subprocess.run(
                [sys.executable, "-u", str(HERE / "run.py"), n],
                stdout=f,
                stderr=subprocess.STDOUT,
                check=True,
            )
        d = Path(log.read_text(errors="replace").splitlines()[0])
        if not (d / "init.json").is_file():
            raise RuntimeError(log)
        print(n, d, flush=True)
        runs.append(d)
    proc = subprocess.run([sys.executable, str(HERE / "verify.py"), *map(str, runs)])
    if not all((d / "stats.json").exists() for d in runs):
        return 1
    return 0 if report(runs, out) and not proc.returncode else 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
