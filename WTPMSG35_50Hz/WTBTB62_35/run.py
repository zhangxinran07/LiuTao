"""Run one integrated PSS/E 35.5 case in isolation. Use suite.py to verify."""

import json
import os
import shutil
import sys
import tempfile
from pathlib import Path

from cases62 import CASES, HERE, LINES, PULSES, dyr, network

KEYS = "VALID ERR P_MW Q_MVAR VA VG IL LOSS BRAKE PA CU PE PITCH ROLL VMIN VMAX VMEAN DF_HZ PREF SCALE EK EDC HUB SEND RECV IMAX".split()


def ok(a):
    ierr = a[0] if isinstance(a, tuple) else a
    if ierr:
        raise RuntimeError(f"PSS/E ierr={ierr}")
    return a[1] if isinstance(a, tuple) else None


def run(name):
    event, stop, dt, island = CASES[name]
    work = Path(tempfile.mkdtemp(prefix="wind62_")).resolve()
    print(work, flush=True)
    os.chdir(work)
    for f in ["libifcoremd.dll", "libmmd.dll"]:
        shutil.copy2(HERE.parent / "WTBTB60_35" / f, work)
    shutil.copy2(HERE / "btb62_50.dll", work)
    import psse35

    psse35.set_minor(5)
    import psspy as p

    ok(p.psseinit(2000))
    lib = os.add_dll_directory(str(work))
    for f, s in [
        (p.progress_output, "progress"),
        (p.alert_output, "alert"),
        (p.report_output, "report"),
    ]:
        ok(f(2, s + ".txt", [0, 0]))
    if name == "prepared":
        for f in ["case62.sav", "case62.dyr"]:
            shutil.copy2(HERE / f, work)
        ok(p.case("case62.sav"))
    else:
        Path("case62.raw").write_text(network(island), "ascii")
        ok(p.base_frequency(50.0))
        ok(p.read(0, "case62.raw"))
        ok(p.fnsl([0, 0, 0, 1, 1, 0, 99, 0]))
    ok(p.solved())
    hz = ok(p.base_frequency())
    buses = ok(p.abusint(-1, 2, "NUMBER"))[0]
    if hz != 50 or sorted(buses) != (
        list(range(2, 6)) if island else list(range(1, 15))
    ):
        raise ValueError((hz, buses))
    points = {b: [ok(p.macdat(b, "2", k)) for k in ("P", "Q")] for b in (2, 3)}
    volts = {b: ok(p.busdat(b, "PU")) for b in buses}
    print("ports", points, "buses", buses, flush=True)
    if name != "prepared":
        ok(p.save("case62.sav"))
        Path("case62.dyr").write_text(dyr(points, island, name), "ascii")
    ok(p.addmodellibrary(str(work / "btb62_50.dll")))
    ok(p.dyre_new([1, 1, 1, 1], "case62.dyr", "", "", ""))
    ok(p.cong(0))
    for i in (1, 2, 3):
        ok(p.conl(0, 1, i, [0, 0], [100.0, 0.0, 0.0, 100.0]))
    ok(p.ordr(0))
    ok(p.fact())
    ok(p.tysl(0))
    ok(p.delete_all_plot_channels())
    js = {}
    for b in (2, 3):
        js[b], var_start = [ok(p.mdlind(b, "2", "GEN", k)) for k in ("CON", "VAR")]
        keys = (
            KEYS
            + [
                f"{key}{i:02d}"
                for key in ["V", "W", "PE", "Z", "IQ", "PA"]
                for i in range(1, 13)
            ]
            + ["IPU", "VPU"]
        )
        for i, key in enumerate(keys):
            ok(p.var_channel([-1, var_start + i], f"B{b}_{key}"))
        ok(p.bus_frequency_channel([-1, b], f"DF{b}"))
        for n in [b + 2] if island else LINES[b]:
            ok(
                p.branch_p_and_q_channel(
                    [-1, -1, -1, b, n],
                    "2" if n == 14 else "1",
                    [f"P{b}_{n}", f"Q{b}_{n}"],
                )
            )
    ri = p.getdefaultint()
    rf = p.getdefaultreal()
    ok(
        p.dynamics_solution_param_2(
            [200] + [ri] * 7, [0.2 if island else 1.0, 1e-7, dt] + [rf] * 5
        )
    )
    ok(p.strt_2([1, 0], "trace.out"))
    meta = dict(
        name=name,
        island=island,
        points=points,
        volts=volts,
        hz=hz,
        dt=dt,
        stop=stop,
        changes={},
        times=[],
    )

    def go(t):
        ok(p.run(0, t, 10000, round(0.0005 / dt), 0))
        meta["times"].append(ok(p.dsrval("TIME", 0)))

    go(0.2)
    for i, val in PULSES[event].items():
        j = js[2] + i - 1
        old = ok(p.dsrval("CON", j))
        ok(p.change_con(j, val))
        meta["changes"][i] = [old, ok(p.dsrval("CON", j))]
    if event == "load":
        ok(p.dist_bus_fault(4, 1, 0.0, [0.025, 0.0]))
    go(0.35 if event == "clip" else 0.7)
    for i, (v, _) in meta["changes"].items():
        ok(p.change_con(js[2] + i - 1, v))
    if event == "load":
        ok(p.dist_clear_fault(1))
    go(stop)
    meta["final_hz"] = ok(p.base_frequency())
    Path("init.json").write_text(json.dumps(meta, indent=2))
    ok(p.pssehalt_2())
    lib.close()


if __name__ == "__main__":
    run(sys.argv[1])
