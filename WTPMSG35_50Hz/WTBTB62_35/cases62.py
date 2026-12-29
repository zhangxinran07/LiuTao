"""Topologies and disturbance inputs for WTBTB62 (50 Hz only)."""

import re
from pathlib import Path

HERE = Path(__file__).resolve().parent
SOURCE = HERE.parent / "voltage_adjusted.raw"
BASE_DYR = HERE.parent / "original_4_7_1.dyr"
V0 = {2: 0.98762434721, 3: 0.9928725958}
PQ = {2: (0.304, 0.510), 3: (1.319, 0.630)}
LINES = {2: [1, 3, 4, 5], 3: [2, 4, 14]}
# First two terminals come from the solved flow. Other values are study assumptions.
DEF = [
    0.70,
    0.23,
    0.0,
    0.0,
    1500.0,
    1 / 7,
    0.035,
    6.0,
    2.0,
    8.0,
    0.25,
    1.7,
    0.42,
    0.0024,
    0.0005,
    0.0005,
    10000.0,
    100.0,
    10300.0,
    11000.0,
    1.0,
    0.02,
    0.05,
    320.0,
    1000.0,
    0.005,
    0.32,
    0.55,
    12.0,
    20.0,
    0.0,
    0.0,
    1.1,
    120.0,
]
# event, final time, integration step, island. Pulses start at 0.2 s.
CASES = {
    "base": ("none", 3, 0.0001, False),
    "gust": ("gust", 6, 0.0001, False),
    "gradient": ("gradient", 6, 0.0001, False),
    "pose": ("pose", 6, 0.0001, False),
    "uniform": ("none", 1, 0.0001, False),
    "fine": ("gradient", 6, 0.00005, False),
    "island": ("none", 3, 0.0001, True),
    "island_load": ("load", 5, 0.0001, True),
    "island_wind": ("gust", 6, 0.0001, True),
    "clip": ("clip", 2, 0.0001, False),
    "short": ("gradient", 6, 0.0001, False),
    "flat": ("gradient", 6, 0.0001, False),
    "prepared": ("gradient", 6, 0.0001, False),
}
# One-based CON indices. Applied to site 2 only.
PULSES = {
    "none": {},
    "gust": {3: 0.05},
    "gradient": {4: 0.08},
    "pose": {31: 6.0, 32: 5.0},
    "clip": {33: 0.42},
    "load": {},
}


def network(island):
    lines = SOURCE.read_text(encoding="ascii").splitlines()
    section = "SYSTEM"
    out = []
    plant = []
    for b in (2, 3):
        vm = 1 if island else V0[b]
        plant.append(
            f"{b},'2 ',0.70,0.230079,1.2,-1.2,{vm},0,0,1.5,0,.10,0,0,1,1,100,1.2,0,0,1,1."
        )
    for line in lines:
        if line.startswith("0 / END OF"):
            if section == "GENERATOR":
                out.extend(plant)
            if island and section == "LOAD":
                for b in [4, 5]:
                    out.append(f"{b},'1 ',1,1,1,.7,.23,0,0,0,0,1,1,0,0,0,0,' '")
            if island and section == "BRANCH":
                for b in [2, 3]:
                    out.append(
                        f"{b},{b + 2},'1 ',0,.05,0,' ',0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,1,1,0,1,1."
                    )
            section = line.split("BEGIN ")[-1].split(" DATA")[0]
        elif line.startswith("@!") or line.strip() in ("", "Q") or section == "SYSTEM":
            pass
        elif section == "VSC DC LINE":
            continue
        elif section in ("BUS", "BRANCH", "GENERATOR"):
            a = line.split(",")
            b = int(a[0])
            if b in (15, 16, 17, 18):
                continue
            if island:
                if section != "BUS" or b not in (2, 3, 4, 5):
                    continue
                a[3:9] = ["3" if b <= 3 else "1", "1", "1", "1", "1.0", "0."]
                line = ",".join(a)
            elif section == "BUS" and b in V0:
                a[3] = "2"
                a[7] = str(V0[b])
                line = ",".join(a)
        elif not island and section == "SWITCHED SHUNT":
            # Both devices solve to 0 Mvar in the original 50 Hz SAV.
            # Hold that base dispatch and omit the invalid continuous bands.
            if int(line.split(",")[0]) not in (9, 14):
                raise ValueError(line)
            continue
        elif island and section == "AREA":
            if int(line.split(",")[0]) != 1:
                continue
            line = "1, 0, 0.,999.99,'MICROGRID'"
        elif island and section not in ("AREA", "OWNER", "ZONE"):
            continue
        out.append(line)
    raw = "\n".join(out) + "\n"
    if "VDC1" in raw or "VDC2" in raw or len(plant) != 2:
        raise ValueError("Topology")
    return raw


def dyr(points, island, name):
    records = (
        []
        if island
        else [
            p.strip() + " /"
            for p in BASE_DYR.read_text("ascii").split("/")
            if p.strip() and not re.search(r"'(?:VSCDCT|WT4G1|WT4E1)'", p)
        ]
    )
    for b in (2, 3):
        c = DEF.copy()
        c[:2] = points[b]
        if name == "uniform":
            c[5:9] = [0.0, 0.0, 0.0, 0.0]
            c[10] = 0.0
        if name == "short":
            c[11] = 1.5
        if name == "flat":
            c[28:30] = [0.0, 0.0]
        records.append(
            f"{b} 'USRMDL' '2' 'WTBTB62' 1 1 1 34 34 126\n{int(island)}\n"
            + "\n".join(
                " ".join(f"{u:.12g}" for u in c[i : i + 5]) for i in range(0, len(c), 5)
            )
            + " /"
        )
    data = "\n".join(records) + "\n"
    if "VSCDCT" in data or data.count("'WTBTB62'") != 2 or "WT4" in data:
        raise ValueError("DYR")
    return data
