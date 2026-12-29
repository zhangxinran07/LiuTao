"""PSS/E 35.5 x64. Create and run a new isolated 50 Hz case."""

import os, sys, shutil, tempfile, runpy
from pathlib import Path

HERE = Path(__file__).resolve().parent


def run(mode):
    scripts = {
        "original": "run_in_psse.py",
        "pmsg": "run_in_psse_voltage.py",
        "voltage": "verify_voltage_psse35.py",
        "legacy": "WTBTB60_35/check_init.py",
    }
    if mode not in scripts:
        raise ValueError(mode)
    root = Path(tempfile.mkdtemp(prefix="psse50_" + mode + "_"))
    print(root, flush=True)
    legacy = root / "WTBTB60_35"
    legacy.mkdir()
    for item in (HERE / "WTBTB60_35").iterdir():
        if item.suffix in (".dll", ".dyr", ".py"):
            shutil.copy2(item, legacy / item.name)
    for pattern in ["*.raw", "*.csv", "*.py", "original_4_7_1.dyr", "WTPMSG50.dll"]:
        for f in HERE.glob(pattern):
            shutil.copy2(f, root / f.name)
    if mode == "legacy":
        shutil.copy2(HERE / "case50_solved.sav", root)
    os.chdir(root)
    import psse35

    psse35.set_minor(5)
    import psspy

    if psspy.psseinit(2000) != 0:
        raise RuntimeError("psseinit failed")
    with os.add_dll_directory(str(legacy)):
        runpy.run_path(
            str(root / scripts[mode]),
            init_globals=dict(WTPMSG50_ROOT=str(root), BTB_ROOT=str(legacy)),
        )
        ierr, hz = psspy.base_frequency()
        if ierr != 0 or hz != 50.0:
            raise RuntimeError(f"Expected 50 Hz, got {hz}")
        psspy.pssehalt_2()
    if mode in ("original", "pmsg"):
        log = (root / "psse_progress.txt").read_text(errors="replace")
        if (
            "INITIAL CONDITIONS CHECK O.K." not in log
            or "INITIAL CONDITIONS SUSPECT" in log
            or "network not converged" in log.lower()
        ):
            raise RuntimeError("Invalid PSS/E solution. Inspect " + str(root))
    print(mode, "PASS", hz, "Hz")


if __name__ == "__main__":
    run(sys.argv[1] if len(sys.argv) > 1 else "pmsg")
