"""Verify PSS/E channels against network KCL and two independent energy integrals."""

import csv
import json
import math
import re
import sys
from pathlib import Path


def analyze(root):
    import dyntools

    cfg = json.loads((root / "init.json").read_text())
    a = cfg["test"]
    log = (root / "progress.txt").read_text(errors="replace") + (
        root / "alert.txt"
    ).read_text(errors="replace")
    errors = re.findall("network not converged", log, re.I)
    ok_init = (
        "INITIAL CONDITIONS CHECK O.K." in log
        and "INITIAL CONDITIONS SUSPECT" not in log
    )
    _, ids, channels = dyntools.CHNF(str(root / "trace.out")).get_data()
    t = channels["time"]
    data = {ids[i]: c for i, c in channels.items() if i != "time"}
    fail = []
    if cfg.get("base_Hz") != 50 or cfg.get("final_base_Hz") != 50:
        raise ValueError("Expected 50 Hz at load and end of run")
    for bus in (2, 15, 16, 17, 18):
        data[f"F{bus}_HZ"] = [cfg["base_Hz"] * (1 + d) for d in data[f"DF{bus}"]]
    if errors:
        fail.append("network")
    if not ok_init:
        fail.append("init")
    if not all(map(math.isfinite, t)) or not t or abs(t[-1] - a["stop"]) > 2 * a["dt"]:
        fail.append("time")
    for k, c in data.items():
        if len(c) != len(t) or not all(map(math.isfinite, c)):
            fail.append(k)
    out = dict(
        base_Hz=cfg["base_Hz"],
        name=a["name"],
        duration=t[-1],
        n=len(t),
        network_errors=len(errors),
        fail=fail,
    )
    if not fail:
        i25 = min(range(len(t)), key=lambda i: abs(t[i] - 0.25))
        for b in [15, 17]:
            key = f"B{b}_"

            def v(label):
                return data[key + label]

            netP = list(v("LINEMW"))
            netQ = list(v("LINEMVAR"))
            if cfg["gfl"] == b:
                netP = [p - 100 * r for p, r in zip(netP, data["REF_P_PU"])]
                netQ = [q - 100 * r for q, r in zip(netQ, data["REF_Q_PU"])]
            data[key + "NET_MW"] = netP
            data[key + "NET_MVAR"] = netQ
            # All powers refer to the same terminal. J=1 kg m2, C=0.01 F, B=0.
            rotor = [
                pa - pcu - pe for pa, pcu, pe in zip(v("PAERO"), v("PCU"), v("PE"))
            ]
            dc = [pe - pch - pg * 1e6 for pe, pch, pg in zip(v("PE"), v("PCHOP"), netP)]

            def integrate(power, storage):
                work = 0.0
                err = 0.0
                for i in range(1, len(t)):
                    h = t[i] - t[i - 1]
                    work += 0.5 * h * (power[i] + power[i - 1])
                    err = max(err, abs(work - (storage[i] - storage[0])))
                return round(err, 5)

            r = dict(
                f_min_Hz=min(data[f"F{b}_HZ"]),
                f_max_Hz=max(data[f"F{b}_HZ"]),
                omega_end=v("OMEGA_RAD_S")[-1],
                vdc_min=min(v("VDC")),
                vdc_max=max(v("VDC")),
                vdc_end=v("VDC")[-1],
                P25_MW=v("P_MW")[i25],
                net25_MW=netP[i25],
                Q25_Mvar=v("Q_MVAR")[i25],
                vdc25=v("VDC")[i25],
                order25_W=v("P_ORDER")[i25],
                scale_min=min(v("SCALE")),
                peak_brake_W=max(v("PCHOP")),
                Imax=max(v("IPU")),
                df_peak=max(map(abs, v("DF_HZ"))),
                v_min=min(v("VPU")),
                v_max=max(v("VPU")),
                shaft_W=max(map(abs, v("RESIDUAL_W"))),
                peak_kcl_W=max(abs(p - q) * 1e6 for p, q in zip(netP, v("P_MW"))),
                peak_kcl_var=max(abs(p - q) * 1e6 for p, q in zip(netQ, v("Q_MVAR"))),
                rotor_J=integrate(rotor, [0.5 * w * w for w in v("OMEGA_RAD_S")]),
                dc_J=integrate(dc, [0.005 * u * u for u in v("VDC")]),
            )
            out[str(b)] = r

            def check(condition, why):
                if not condition:
                    fail.append(key + why)

            p0, q0 = cfg["points"][str(b)]
            check(min(v("VALID")) == 1 and not any(v("ERROR")), "status")
            check(
                abs(v("P_MW")[0] - p0) < 1e-5 and abs(v("Q_MVAR")[0] - q0) < 1e-5,
                "initial_PQ",
            )
            check(r["shaft_W"] < 0.1, "shaft")
            check(r["Imax"] < 1.1001, "Imax")
            check(r["peak_kcl_W"] < 50 and r["peak_kcl_var"] < 50, "KCL")
            check(r["rotor_J"] < 50 and r["dc_J"] < 100, "energy")
            check(
                1800 <= r["vdc_min"] <= r["vdc_max"] < 2200
                and abs(r["vdc_end"] - 2000) < 40,
                "Vdc",
            )
            check(r["v_min"] > 0.9 and r["v_max"] < 1.1, "V")
            if b == a["bus"]:
                if a["event"] == "clip":
                    check(
                        r["scale_min"] < 0.95
                        and r["peak_brake_W"] > 0
                        and r["vdc_max"] > 2060,
                        "clip_response",
                    )
                if a["event"] == "wind":
                    check(max(v("WIND")) - min(v("WIND")) > 0.05, "wind_input")
                if a["event"] == "load":
                    check(max(v("LINEMW")) - min(v("LINEMW")) > 0.008, "load_input")
                if a["event"] == "q":
                    check(
                        max(v("Q_MVAR")) > 1.0 and r["scale_min"] < 0.99, "Q_response"
                    )
        with (root / "samples.csv").open("w", newline="") as f:
            w = csv.writer(f)
            w.writerow(["time_s", *data])
            for i in sorted(set(range(0, len(t), 10)) | {i25, len(t) - 1}):
                w.writerow([t[i]] + [c[i] for c in data.values()])
    (root / "stats.json").write_text(json.dumps(out, indent=2, allow_nan=False))
    print(a["name"], fail or "PASS", out.get(str(a["bus"]), {}), flush=True)
    return not fail


if __name__ == "__main__":
    import psse35

    psse35.set_minor(5)
    if len(sys.argv) < 2:
        sys.exit("Pass one or more run directories")
    results = [analyze(Path(d).resolve()) for d in sys.argv[1:]]
    if not all(results):
        sys.exit(2)
