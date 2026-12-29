"""Build a 64-bit PSS/E 35.5 model using installed ifx and MSVC. No SDK files copied."""

import os
import shutil
import subprocess
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent


def build(sources=("wt_btb_core.f90", "WTBTB61_35.f90"), dll="btb61_50.dll"):
    sdk = Path(os.environ.get("PSSE35_LIB", r"D:\Program Files\PTI\PSSE35\35.5\PSSLIB"))
    intel = Path(
        os.environ.get(
            "IFX_ROOT", r"C:\Program Files (x86)\Intel\oneAPI\compiler\2026.2"
        )
    )
    vc = Path(
        os.environ.get(
            "VC_ROOT",
            r"C:\Program Files (x86)\Microsoft Visual Studio\2022\BuildTools\VC\Tools\MSVC\14.44.35207",
        )
    )
    kit = Path(
        os.environ.get(
            "WIN_LIB", r"C:\Program Files (x86)\Windows Kits\10\Lib\10.0.26100.0"
        )
    )
    env = os.environ.copy()
    env["PATH"] = (
        str(intel / "bin") + ";" + str(vc / "bin/Hostx64/x64") + ";" + env["PATH"]
    )
    env["LIB"] = ";".join(
        map(str, [sdk, intel / "lib", vc / "lib/x64", kit / "um/x64", kit / "ucrt/x64"])
    )
    with tempfile.TemporaryDirectory(prefix="btb61_build_") as td:
        for f in sources:
            shutil.copy2(HERE / f, td)

        def run(*args):
            subprocess.run(args, env=env, cwd=td, check=True)

        if dll == "../WTPMSG50.dll":
            for test in ["verify50", "verify_init_precision"]:
                for src in ("body50.f90", test + ".f90"):
                    shutil.copy2(HERE.parent / src, td)
                run(
                    intel / "bin/ifx.exe",
                    "/nologo",
                    "/libs:dll",
                    "/threads",
                    "/O2",
                    "/fp:precise",
                    "body50.f90",
                    test + ".f90",
                    "/exe:" + test + ".exe",
                )
                run(Path(td) / (test + ".exe"))
        for f in sources:
            run(
                intel / "bin/ifx.exe",
                "/nologo",
                "/c",
                "/O2",
                "/fp:precise",
                "/libs:dll",
                "/threads",
                "/assume:byterecl",
                "/I" + str(sdk),
                Path(f).name,
            )
        run(
            vc / "bin/Hostx64/x64/link.exe",
            "/nologo",
            "/DLL",
            "/out:" + Path(dll).name,
            *(Path(f).stem + ".obj" for f in sources),
            "psseng.lib",
            "PTIUtils.lib",
            "crutch.lib",
            "dsmdl.lib",
            "dstbl.lib",
            "kernel32.lib",
            "user32.lib",
        )
        shutil.copy2(Path(td) / Path(dll).name, HERE / dll)


if __name__ == "__main__":
    build()
    build(("../WTPMSG50.f90",), "../WTPMSG50.dll")
