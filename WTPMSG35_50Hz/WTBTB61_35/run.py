"""Python 3.9 x64, PSS/E 35.5. Runs in new directory with unmodified inputs."""

import argparse
import json
import os
import re
import shutil
import tempfile
from pathlib import Path

from calibrate_btb import calibrate

HERE = Path(__file__).resolve().parent
BASE_HZ = 50.0
LEGACY = HERE.parent / "WTBTB60_35"


def ok(a):
    err = a[0] if isinstance(a, tuple) else a
    if err:
        raise RuntimeError(f"PSS/E ierr={err}")
    return a[1] if isinstance(a, tuple) else None


def fit(p, q):
    left, right = 0.1, 12.5
    for _ in range(52):
        v = (left + right) / 2
        x = calibrate(vwind=v, q_ref=q * 1e6)
        if x["pe"] < p * 1e6:
            left = v
        else:
            right = v
    if abs(x["pe"] - p * 1e6) > 0.1:
        raise ValueError("Outside 50-unit template")
    return x


def generate(points, gfl):
    data = (LEGACY / "case50_WTBTB60.dyr").read_bytes()

    def record(m):
        b = int(m[1])
        p, q = points[b]
        x = fit(p, q)
        values = x["con"] + [p, BASE_HZ * 0.02, 0.02, 0.05]
        rows = [
            f"{b} 'USRMDL' '2' 'WTBTB61' 1 1 7 46 11 55",
            " ".join(map(str, x["icons"] + [int(b != gfl)])),
        ]
        rows.extend(
            " ".join("%.12g" % u for u in values[i : i + 5]) for i in range(0, 46, 5)
        )
        return ("\n".join(rows) + " /").encode()

    data, n = re.subn(rb"(?m)^(15|17)\s+'USRMDL'\s+'2'\s+'WTBTB60'[^/]+/", record, data)
    assert n == 2 and data.count(b"'VSCDCT'") == 2
    if gfl:
        data += f"\n{gfl} 'GENCLS' '3' 0 0 /\n".encode()
    return data


def simulate(a, root):
    os.chdir(root)
    import psse35

    psse35.set_minor(5)
    import psspy as p

    ok(p.psseinit(2000))
    for fn, key in [
        (p.progress_output, "progress"),
        (p.alert_output, "alert"),
        (p.report_output, "report"),
    ]:
        ok(fn(2, key + ".txt", [0, 0]))
    ok(p.case("case61_50.sav" if a.prepared else "input.sav"))
    base_hz = ok(p.base_frequency())
    if base_hz != BASE_HZ:
        raise ValueError(f"Expected 50 Hz SAV, got {base_hz} Hz")
    print("PSS/E network base (Hz)", base_hz)
    ok(p.solved())
    ri = p.getdefaultint()
    rf = p.getdefaultreal()
    gfl = a.bus if a.name.startswith("ref") else 0
    points = {}
    for b in (15, 17):
        points[b] = [ok(p.macdat(b, "2", k)) for k in ("P", "Q")]
        if a.prepared:
            continue
        ok(
            p.machine_chng_2(
                b,
                "2",
                [ri] * 6,
                [rf, rf, 1.1, -1.1, 1.0, 0.0, 1.5, 0.0, a.x] + [rf] * 8,
            )
        )
    if gfl:
        ok(
            p.machine_data_2(
                gfl,
                "3",
                [1] + [ri] * 5,
                [0.0, 0.0, 10.0, -10.0, 10.0, -10.0, 10.0, 0.0, 0.2] + [rf] * 8,
            )
        )
    ok(p.solved())
    if not a.prepared:
        ok(p.save("case61_50.sav"))
        Path("case61_50.dyr").write_bytes(generate(points, gfl))
    dllpath = os.add_dll_directory(str(root))
    ok(p.addmodellibrary(str(root / "btb61_50.dll")))
    ok(p.dyre_new([1, 1, 1, 1], "case61_50.dyr", "", "", ""))
    ok(p.cong(0))
    for n in (1, 2, 3):
        ok(p.conl(0, 1, n, [0, 0], [100.0, 0.0, 0.0, 100.0]))
    ok(p.ordr(0))
    ok(p.fact())
    ok(p.tysl(0))
    ok(p.delete_all_plot_channels())
    js = {}
    for b in (15, 17):
        j, k, l = [ok(p.mdlind(b, "2", "GEN", t)) for t in ("CON", "STATE", "VAR")]
        js[b] = j
        for i, key in {
            0: "ID",
            1: "IQ",
            2: "TE",
            3: "PE",
            4: "PCU",
            5: "TD",
            7: "PAERO",
            8: "PG",
            9: "QG",
            10: "PCHOP",
            12: "RESIDUAL_W",
            13: "VALID",
            14: "VPU",
            15: "P_MW",
            16: "Q_MVAR",
            17: "ERROR",
            23: "WIND",
            30: "PITCH",
            34: "P_ORDER",
            35: "Q_ORDER",
            36: "SCALE",
            38: "DF_HZ",
            39: "MSC_W",
            40: "DC_ERR",
            41: "IPU",
            42: "RAW_W",
            53: "OMEGA_RAD_S",
            54: "VDC",
        }.items():
            ok(p.var_channel([-1, l + i], f"B{b}_{key}"))
        for i, key in [(0, "D_OMEGA"), (1, "D_VDC"), (9, "DELTA"), (10, "D_EMAG")]:
            ok(p.state_channel([-1, k + i], f"B{b}_{key}"))
        ok(
            p.branch_p_and_q_channel(
                [-1, -1, -1, b, b + 1], "1", [f"B{b}_LINEMW", f"B{b}_LINEMVAR"]
            )
        )
    if gfl:
        for i, key in [(2, "REF_P_PU"), (3, "REF_Q_PU")]:
            ok(p.machine_array_channel([-1, i, gfl], "3", key))
    for b in (2, 15, 16, 17, 18):
        ok(p.voltage_and_angle_channel([-1, -1, -1, b], [f"V{b}", f"A{b}"]))
        ok(p.bus_frequency_channel([-1, b], f"DF{b}"))
    ok(
        p.dynamics_solution_param_2(
            [a.niter] + [ri] * 7, [a.acc, 1e-7, a.dt] + [rf] * 5
        )
    )
    ok(p.strt_2([1, 0], "trace.out"))
    if ok(p.base_frequency()) != BASE_HZ:
        raise ValueError("Dynamic frequency mismatch")
    meta = dict(base_Hz=base_hz, test=vars(a), points=points, gfl=gfl, times=[])

    def go(t):
        ok(p.run(0, t, 10000, max(1, round(0.0005 / a.dt)), 0))
        t = ok(p.dsrval("TIME", 0))
        print("Time", t, p.busdat(a.bus, "PU"))
        meta["times"].append(t)

    go(0.2)
    if a.event in ("wind", "clip", "q"):
        j = js[a.bus] + dict(wind=8, clip=20, q=16)[a.event]
        v = ok(p.dsrval("CON", j))
        new = {"wind": v * (1 + a.amp), "clip": v * a.amp, "q": v + a.amp}[a.event]
        ok(p.change_con(j, new))
        meta["change"] = [j, v, ok(p.dsrval("CON", j))]
    if a.event == "load":
        ok(p.dist_bus_fault(a.bus + 1, 1, 0.0, [a.amp, 0.0]))
    go(0.3)
    if a.event == "load":
        ok(p.dist_clear_fault(1))
    if a.event in ("wind", "clip", "q"):
        ok(p.change_con(j, v))
    go(a.stop)
    meta["final_base_Hz"] = ok(p.base_frequency())
    Path("init.json").write_text(json.dumps(meta, indent=2))
    ok(p.pssehalt_2())
    dllpath.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("name")
    parser.add_argument("event", choices=["base", "wind", "clip", "q", "load"])
    for key, d, t in [
        ("dt", 0.0001, float),
        ("stop", 2.0, float),
        ("amp", 0.01, float),
        ("acc", None, float),
        ("bus", 15, int),
        ("niter", 100, int),
        ("x", 0.1, float),
    ]:
        parser.add_argument(key, nargs="?", default=d, type=t)
    parser.add_argument(
        "--prepared",
        action="store_true",
        help="Use shipped GFM SAV/DYR without changing the case",
    )
    a = parser.parse_args()
    if a.acc is None:
        a.acc = 0.35 if a.event == "q" else 0.1
    if a.prepared and (a.name.startswith("ref") or a.x != 0.1):
        parser.error("prepared case requires default GFM configuration")
    if a.bus not in (15, 17) or min(a.x, a.dt, a.niter) <= 0 or a.stop <= 0.3:
        parser.error("bad test")
    root = Path(tempfile.mkdtemp(prefix="btb61_")).resolve()
    print(root, flush=True)
    if a.prepared:
        for f in ("case61_50.sav", "case61_50.dyr"):
            shutil.copy2(HERE / f, root / f)
    else:
        shutil.copy2(HERE.parent / "case50_solved.sav", root / "input.sav")
    for f in ("libifcoremd.dll", "libmmd.dll"):
        shutil.copy2(LEGACY / f, root / f)
    shutil.copy2(HERE / "btb61_50.dll", root / "btb61_50.dll")
    simulate(a, root)
