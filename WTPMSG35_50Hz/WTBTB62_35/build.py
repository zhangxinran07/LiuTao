"""Use the existing PSS/E 35.5 + ifx toolchain."""

from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path

here = Path(__file__).resolve().parent
spec = spec_from_file_location("toolchain", here.parent / "WTBTB61_35" / "build.py")
sdk = module_from_spec(spec)
spec.loader.exec_module(sdk)
if __name__ == "__main__":
    sdk.build(
        ("wt_btb_core.f90", "../WTBTB62_35/array62.f90", "../WTBTB62_35/WTBTB62.f90"),
        "../WTBTB62_35/btb62_50.dll",
    )
