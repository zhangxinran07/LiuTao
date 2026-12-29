"""Replace ONLY the two WTPMSG60 records produced by calibrate60.py.

Run with Python 3.9 on Windows. A new file is created beside the source.
The original file and all non-target bytes are left untouched.
"""
from pathlib import Path
import importlib.util
import math
import re
import sys

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("btb_cal", str(HERE / "calibrate_btb.py"))
cal = importlib.util.module_from_spec(spec)
spec.loader.exec_module(cal)

# Machine bases from the existing case60_solved.sav (not internal BTB ratings).
MBASE = {15: 55.0, 17: 50.0}
BTB_MVA = 1.5  # 1 MW example in the supplied guide
SEP = rb"[\s,]+"
TARGET = re.compile(
    rb"(?im)^[ \t]*(15|17)[\s,]+['\"]USRMDL['\"][\s,]+(?:['\"]\s*2\s*['\"]|2)"
    rb"[\s,]+['\"](WTPMSG60|WTBTB60)['\"]([^/]*)/"
)


def fit(p_mw, q_mvar, mbase):
    """Solve for constant wind at 500 m using the original 50-unit BTB curve."""
    if not (math.isfinite(p_mw) and math.isfinite(q_mvar) and 0 < p_mw <= 1.0):
        raise ValueError(f"Outside the 1 MW template: {p_mw} MW, {q_mvar} Mvar")
    if math.hypot(p_mw, q_mvar) > BTB_MVA:
        raise ValueError("Apparent power exceeds 1.5 MVA; inspect SAV and Q limits.")
    low, high = 0.01, 12.5
    for _ in range(55):
        wind = (low + high) * 0.5
        if cal.calibrate(vwind=wind)["p_gsc"] < p_mw * 1e6:
            low = wind
        else:
            high = wind
    # The adapter multiplies CON[J+20] by MBASE/SBASE, not by P_rated.
    point = cal.calibrate(vwind=(low + high) * 0.5, q_ref=q_mvar * 1e6,
                          i_max=1.1 * BTB_MVA / mbase)
    if abs(point["p_gsc"] - p_mw * 1e6) > 0.01:
        raise ValueError("Wind calibration failed.")
    return point


def render(bus, pt, nl):
    # Keep USRMDL fields in the supplied generator's order. Wrap CON lines.
    header, icons, values = cal.record(bus, "2", pt).strip().splitlines()
    fields = values[:-1].split()
    if len(fields) != 42 or len(icons.split()) != 6:
        raise ValueError("Unexpected WTBTB60 model layout.")
    rows = [header, "    " + icons]
    for i in range(0, 42, 5):
        rows.append("    " + "  ".join(fields[i:i + 5]))
    return nl.join(row.encode("ascii") for row in rows) + b" /"


def convert(data):
    matches = list(TARGET.finditer(data))
    if len(matches) != 2 or {int(m[1]) for m in matches} != set(MBASE):
        raise ValueError("Expected exactly one USRMDL per bus 15/17, ID 2.")
    parts, info, start = [], {}, 0
    for m in matches:
        bus = int(m[1])
        fields = re.split(SEP, m[3].strip())
        if m[2].upper() != b"WTPMSG60" or len(fields) != 19 or \
                list(map(int, fields[:6])) != [1, 1, 2, 11, 2, 17]:
            raise ValueError(f"Bus {bus}: expected WTPMSG60 1 1 2 11 2 17.")
        con = [float(s.upper().replace(b"D", b"E")) for s in fields[8:]]
        if not all(map(math.isfinite, con)) or abs(con[7]-60.0) > .001:
            raise ValueError(f"Bus {bus}: invalid 60 Hz record.")
        p, q = con[8:10]  # WTPMSG60 J+8 MW, J+9 Mvar
        pt = fit(p, q, MBASE[bus])
        nl = b"\r\n" if b"\r\n" in m[0] else b"\n"
        parts.extend([data[start:m.start()], render(bus, pt, nl)])
        info[bus] = (p, q, pt)
        start = m.end()
    return b"".join(parts + [data[start:]]), info


def save_copy(src):
    src = Path(src).resolve()
    if src.suffix.lower() != ".dyr":
        raise ValueError("Select the original WTPMSG60 .dyr file.")
    result, info = convert(src.read_bytes())
    for index in range(1, 10000):
        suffix = "" if index == 1 else "_" + str(index)
        out = src.with_name(src.stem + "_WTBTB60" + suffix + ".dyr")
        try:
            with out.open("xb") as stream:
                stream.write(result)
            return out, info
        except FileExistsError:
            continue
    raise FileExistsError("Too many previous copies in this folder.")


if __name__ == "__main__":
    if len(sys.argv) > 2:
        raise SystemExit("Drop one WTPMSG60 .dyr file at a time.")
    source = Path(sys.argv[1]) if len(sys.argv) == 2 else HERE.parent / "case60_solved.dyr"
    output, details = save_copy(source)
    for b, (p, q, pt) in details.items():
        print("Bus %d ID 2: %.9f MW, %.9f Mvar, wind %.6f m/s" %
              (b, p, q, pt["vwind"]))
    print("Created:", output)
