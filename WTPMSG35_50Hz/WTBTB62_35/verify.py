"""Check physical power and energy from the actual PSS/E OUT file at ~0.5 ms."""

import csv
import json
import math
import re
import sys
from pathlib import Path

from cases62 import CASES, LINES, PQ


def read(d):
    import dyntools

    cfg = json.loads((d / "init.json").read_text())
    _, labels, arrays = dyntools.CHNF(str(d / "trace.out")).get_data()
    return cfg, arrays["time"], {labels[i]: a for i, a in arrays.items() if i != "time"}


def check(d):
    cfg, t, a = read(d)
    log = "\n".join(
        (d / f).read_text(errors="replace") for f in ["progress.txt", "alert.txt"]
    )
    failed = []
    name = cfg["name"]

    def test(condition, reason):
        if not condition:
            failed.append(reason)

    test(
        "INITIAL CONDITIONS CHECK O.K." in log
        and "INITIAL CONDITIONS SUSPECT" not in log,
        "initial",
    )
    test(
        not re.search(
            r"network not converged|ERROR:|WTBTB62 invalid|terminated due", log, re.I
        ),
        "network/log",
    )
    test(
        cfg["hz"] == cfg["final_hz"] == 50 and abs(t[-1] - cfg["stop"]) < 2 * cfg["dt"],
        "frequency/time",
    )
    test(
        all(
            len(col) == len(t) and all(map(math.isfinite, col))
            for col in [t, *a.values()]
        ),
        "channels",
    )
    result = dict(name=name, fail=failed, n=len(t), stop=t[-1])
    for b in (2, 3):

        def v(s):
            return a[f"B{b}_{s}"]

        def near(s):
            return max(abs(x - v(s)[0]) for x in v(s))

        def each(s):
            return [v(f"{s}{i:02d}") for i in range(1, 13)]

        def peak(seq):
            return max(map(abs, seq))

        def total(s):
            return list(map(sum, zip(*each(s))))

        # Independently reconstruct P,Q from all outgoing branches and local converted load.
        # CONL specifies active constant current and reactive constant admittance.
        kcl = []
        for k, key in enumerate(["P", "Q"]):
            nbr = [b + 2] if cfg["island"] else LINES[b]
            net = list(map(sum, zip(*(a[f"{key}{b}_{n}"] for n in nbr))))
            if not cfg["island"]:
                net = [
                    x + PQ[b][k] * (u / cfg["volts"][str(b)]) ** (k + 1)
                    for x, u in zip(net, v("VPU"))
                ]
            kcl.append(
                peak((x - y) * 1e6 for x, y in zip(net, v(["P_MW", "Q_MVAR"][k])))
            )
            a[f"B{b}_NET_{key}"] = net
        f = [50 * (1 + df) for df in a[f"DF{b}"]]
        a[f"B{b}_F_HZ"] = f

        def integrate(power, e):
            work = err = 0
            for i in range(1, len(t)):
                work += (t[i] - t[i - 1]) * 0.5 * (power[i] + power[i - 1])
                err = max(err, abs(work - e[i] + e[0]))
            return err

        # Use individual speeds, current and both link voltages. Read actual line constants.
        data = (d / "case62.dyr").read_text()
        rec = re.findall(r"'WTBTB62'\s+1 1 1 34 34 126\s+[01]\s+([^/]+)", data)[b - 2]
        c = list(map(float, rec.split()))
        r = c[11] * c[12]
        inductance = c[11] * c[13]
        ek = [0.05 * sum(w * w for w in row) for row in zip(*each("W"))]
        ed = [
            0.5 * (c[14] * x * x + c[15] * y * y + inductance * i * i)
            for x, y, i in zip(v("VA"), v("VG"), v("IL"))
        ]
        pa = total("PA")
        pe = total("PE")
        cu = [0.03 * sum(x * x for x in row) for row in zip(*each("IQ"))]
        rotor = integrate([x - y - z for x, y, z in zip(pa, pe, cu)], ek)
        dc = integrate(
            [
                x - y * 1e6 - z - r * i * i
                for x, y, z, i in zip(pe, a[f"B{b}_NET_P"], v("BRAKE"), v("IL"))
            ],
            ed,
        )
        cable = integrate(
            [(x - y - r * i) * i for x, y, i in zip(v("VA"), v("VG"), v("IL"))],
            [0.5 * inductance * i * i for i in v("IL")],
        )
        # Check each rotor and each DC terminal separately so errors cannot cancel.
        rotor_single = max(
            integrate(
                [pa_i - pe_i - 0.03 * iq_i**2 for pa_i, pe_i, iq_i in zip(aa, ee, ii)],
                [0.05 * w * w for w in ww],
            )
            for aa, ee, ii, ww in zip(each("PA"), each("PE"), each("IQ"), each("W"))
        )
        air = integrate(
            [p - u * i for p, u, i in zip(pe, v("VA"), v("IL"))],
            [0.5 * c[14] * u * u for u in v("VA")],
        )
        ground = integrate(
            [
                u * i - 1e6 * p - brake
                for u, i, p, brake in zip(
                    v("VG"), v("IL"), a[f"B{b}_NET_P"], v("BRAKE")
                )
            ],
            [0.5 * c[15] * u * u for u in v("VG")],
        )
        test(max(air, ground) < 100 and rotor_single < 10, f"B{b}_split_energy")
        test(
            abs(v("VG")[0] - c[16]) < 0.5
            and abs(v("VA")[0] - v("VG")[0] - r * v("IL")[0]) < 0.5,
            f"B{b}_drop",
        )
        test(
            max(abs(x - r * i * i) for x, i in zip(v("LOSS"), v("IL"))) < 0.1,
            f"B{b}_loss",
        )
        test(
            max(abs(u - i * j) for u, i, j in zip(v("RECV"), v("VG"), v("IL"))) < 1,
            f"B{b}_receive",
        )
        s = dict(
            air_J=air,
            ground_J=ground,
            rotor_single_J=rotor_single,
            p0=v("P_MW")[0],
            q0=v("Q_MVAR")[0],
            pmin=min(v("P_MW")),
            pmax=max(v("P_MW")),
            hub=v("HUB")[0],
            minwind=min(v("VMIN")),
            maxwind=max(v("VMAX")),
            spread0=v("VMAX")[0] - v("VMIN")[0],
            pitch=near("PITCH"),
            roll=near("ROLL"),
            va0=v("VA")[0],
            vg0=v("VG")[0],
            va_min=min(v("VA")),
            va_max=max(v("VA")),
            vg_min=min(v("VG")),
            vg_max=max(v("VG")),
            vg_end=v("VG")[-1],
            il0=v("IL")[0],
            loss0=v("LOSS")[0],
            lossmax=max(v("LOSS")),
            brake=max(v("BRAKE")),
            minscale=min(v("SCALE")),
            fmin=min(f),
            fmax=max(f),
            umax=max(v("VPU")),
            umin=min(v("VPU")),
            imax=max(v("IPU")),
            rotor_J=rotor,
            dc_J=dc,
            cable_J=cable,
            kcl_W=kcl[0],
            kcl_var=kcl[1],
            max_dw=max(near(f"W{i:02d}") for i in range(1, 13)),
        )
        result[str(b)] = s
        label = f"B{b}_"
        test(min(v("VALID")) == 1 and not any(v("ERR")), label + "valid")
        test(
            max(abs(s[k] - p) for k, p in zip(["p0", "q0"], cfg["points"][str(b)]))
            < 1e-5,
            label + "initPQ",
        )
        test(max(kcl) < 50, label + "KCL")
        test(rotor < 60 and dc < 100 and cable < 10, label + "energy")
        test(
            min(s["va_min"], s["vg_min"]) > 9000
            and max(s["va_max"], s["vg_max"]) < 11000
            and abs(s["vg_end"] - 10000) < 100,
            label + "dc",
        )
        test(
            s["imax"] < 1.1001
            and 0.9 < s["umin"] <= s["umax"] < 1.1
            and 49 < s["fmin"] <= s["fmax"] < 51,
            label + "grid",
        )
        test(
            (s["spread0"] < 1e-5 if name == "uniform" else s["spread0"] > 0.5),
            label + "wind",
        )
        if CASES[name][0] == "none":
            test(s["max_dw"] < 0.1 and near("VG") < 2, label + "drift")
        if b == 2:
            ev = CASES[name][0]
            if ev == "load":
                test(s["pmax"] > s["p0"] + 0.02 and s["fmin"] < 49.995, "load_response")
            if ev == "gust":
                test(s["pitch"] > 0.1 and near("VMEAN") > 0.3, "gust")
            if ev == "pose":
                test(s["pitch"] > 1 and s["roll"] > 1 and near("V01") > 0.01, "pose")
            if ev == "gradient":
                test(
                    (s["roll"] > 0.2 if name != "flat" else s["roll"] < 0.001)
                    and near("V01") > 0.5,
                    "gradient",
                )
            if ev == "clip":
                test(s["minscale"] < 0.98 and s["brake"] > 0, "clip")
    (d / "stats.json").write_text(json.dumps(result, indent=2, allow_nan=False))
    with (d / "samples.csv").open("w", newline="") as stream:
        w = csv.writer(stream)
        w.writerow(["time", *a])
        for i in sorted(set(range(0, len(t), 20)) | {len(t) - 1}):
            w.writerow([t[i]] + [col[i] for col in a.values()])
    print(
        name,
        failed or "PASS",
        *[
            round(result["2"][k], 4)
            for k in [
                "vg_min",
                "vg_max",
                "rotor_J",
                "dc_J",
                "cable_J",
                "kcl_W",
                "kcl_var",
            ]
        ],
        flush=True,
    )
    return not failed


if __name__ == "__main__":
    import psse35

    psse35.set_minor(5)
    if not sys.argv[1:]:
        raise SystemExit("Specify run directories")
    sys.exit(0 if all([check(Path(x)) for x in sys.argv[1:]]) else 2)
