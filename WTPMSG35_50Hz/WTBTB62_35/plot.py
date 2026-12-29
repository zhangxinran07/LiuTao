"""Optional matplotlib plot. Pass the report directory created by suite.py all."""

import csv
import sys
from pathlib import Path

import matplotlib
import numpy as np

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.ticker import MaxNLocator


def plot(dirs, output):
    def load(name):
        with (dirs[name] / "samples.csv").open() as f:
            rows = list(csv.DictReader(f))
        return {k: np.array([float(row[k]) for row in rows]) for k in rows[0]}

    data = load("gradient")
    clip = load("clip")
    pose = load("pose")
    navy = "#122d45"
    teal = "#007c79"
    orange = "#bd5326"
    muted = "#48657c"
    plt.rcParams.update(
        {
            "font.family": "sans-serif",
            "font.sans-serif": [
                "Microsoft YaHei",
                "SimHei",
                "Noto Sans CJK SC",
                "DejaVu Sans",
            ],
            "font.size": 10,
            "axes.spines.top": False,
            "axes.spines.right": False,
            "axes.spines.left": False,
            "axes.spines.bottom": False,
            "axes.unicode_minus": False,
            "axes.labelcolor": muted,
            "text.color": navy,
            "xtick.color": muted,
            "ytick.color": muted,
        }
    )
    fig, axes = plt.subplots(2, 2, figsize=(13.4, 8.4))
    fig.subplots_adjust(
        left=0.075, right=0.967, top=0.805, bottom=0.126, hspace=0.54, wspace=0.225
    )
    fig.text(0.052, 0.928, "12 个风轮的入流与直流系绳响应", size=21, weight="bold")
    fig.text(
        0.052,
        0.877,
        "WTBTB62   /   PSS®E 35.5    ·    50 Hz    ·    2 号母线    ·    每幅图标明所用工况，浅色区间为扰动时段",
        size=11,
        color=muted,
    )
    titles = [
        "横向阵风  /  风轮轴向风速 (m/s)",
        "横向阵风  /  单轮整流输出 (kW)",
        "姿态扰动  /  角度增量 (°)",
        "地面换流器限流  /  系绳端电压 (kV)",
    ]
    for i, (ax, title) in enumerate(zip(axes.flat, titles)):
        ax.set_title(title, loc="left", pad=12, fontsize=12, fontweight="bold")
        ax.grid(axis="y", color="#dfe8ee", lw=0.8)
        ax.set_axisbelow(True)
        ax.tick_params(length=0, pad=5)
        ax.axvspan(0.2, 0.35 if i == 3 else 0.7, color="#e9f0f6", zorder=-2)
        ax.set_xlim(0, [1.6, 2, 6, 1][i])
        ax.set_xlabel("时间 (s)")
        ax.yaxis.set_major_locator(MaxNLocator(5))
        ax.xaxis.set_major_locator(MaxNLocator(6))
        if i < 2:
            for n in [*range(2, 12), 1, 12]:
                key = ("V" if not i else "PE") + f"{n:02d}"
                ax.plot(
                    data["time"],
                    data["B2_" + key] / (1000 if i else 1),
                    color={1: teal, 12: orange}.get(n, "#95aebc"),
                    lw=2.1 if n in (1, 12) else 1,
                    label=f"{n} 号" if n in (1, 12) else None,
                )
        if i == 2:
            for k, label, color in [("PITCH", "俯仰", teal), ("ROLL", "横滚", orange)]:
                y = pose["B2_" + k]
                ax.plot(pose["time"], y - y[0], lw=2, color=color, label=label)
        if i == 3:
            for k, label, color in [("VA", "空中端", orange), ("VG", "地面端", teal)]:
                ax.plot(
                    clip["time"],
                    clip["B2_" + k] / 1000,
                    lw=1.8,
                    label=label,
                    color=color,
                )
        ax.legend(
            frameon=False,
            fontsize=9,
            ncol=2,
            loc="upper right",
            bbox_to_anchor=(1, 1.025),
        )
        lo, hi = ax.get_ylim()
        ax.set_ylim(lo, hi + 0.2 * (hi - lo))
    fig.text(
        0.052,
        0.035,
        "风轮编号按下排至上排、每排从左到右排列。其余 10 个风轮以灰线表示。参数为研究假设，曲线来自仿真。",
        color=muted,
        size=10,
    )
    fig.savefig(output, dpi=155)
    plt.close(fig)


if __name__ == "__main__":
    d = Path(sys.argv[1])
    plot(
        {
            n: Path((d / (n + ".log")).read_text(errors="replace").splitlines()[0])
            for n in ["gradient", "pose", "clip"]
        },
        d / "response.png",
    )
