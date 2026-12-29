"""Optional PSS/E 35.5 GUI check. Reloads a SAV in memory; never saves it."""
from pathlib import Path
import importlib.util
import math
import os
import json
import traceback
import tempfile
import psspy

def btb_check():
    root = Path(globals().get("BTB_ROOT", r"D:\WTPMSG35_50Hz\WTBTB60_35")).resolve()
    sav = Path(globals().get("BTB_SAV", root.parent / "case50_solved.sav")).resolve()
    dyr = Path(globals().get("BTB_DYR", root / "case50_WTBTB60.dyr")).resolve()
    dll = root / "dsusr_35.dll"
    for path in (sav, dyr, dll):
        if not path.is_file():
            raise FileNotFoundError(path)
    out = Path(tempfile.mkdtemp(prefix="init_", dir=str(root)))
    print("WTBTB60 check directory:", out)

    def get(label, ans):
        ierr = ans[0] if isinstance(ans, tuple) else ans
        if ierr != 0:
            raise RuntimeError(f"{label}: ierr={ierr}")
        if isinstance(ans, tuple):
            return ans[1]

    def logs(mode):
        for key, func in (("progress", psspy.progress_output),
                          ("alert", psspy.alert_output), ("report", psspy.report_output)):
            get(key, func(mode, str(out / (key+".txt")) if mode == 2 else "", [0, 0]))

    report = {"sav":str(sav), "dyr":str(dyr), "dll":str(dll), "buses":{},
              "status":"Incomplete. See error.txt and PSS/E logs."}
    dll_dir = None
    try:
        spec = importlib.util.spec_from_file_location("btb_replace", str(root/"replace_dyr.py"))
        helper = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(helper)
        targets = list(helper.TARGET.finditer(dyr.read_bytes()))
        if len(targets) != 2 or {int(m[1]) for m in targets} != {15,17} or \
                any(m[2].upper() != b"WTBTB60" for m in targets):
            raise ValueError("Expected two WTBTB60 records at buses 15 and 17, ID 2.")
        logs(2)
        get("case", psspy.case(str(sav)))
        report["base_Hz"]=get("base Hz",psspy.base_frequency())
        if report["base_Hz"]!=50.:raise ValueError("Expected 50 Hz SAV")
        get("saved power flow must already be solved", psspy.solved())
        for match in targets:
            b = int(match[1])
            row = {key:get(key, psspy.macdat(b,"2",key))
                   for key in ("P","Q","MBASE","QMIN","QMAX")}
            row["V"] = get("PU",psspy.busdat(b,"PU"))
            row["WMOD"] = get("WMOD",psspy.macint(b,"2","WMOD"))
            row["pre_CONG_type"] = get("TYPE",psspy.busint(b,"TYPE"))
            report["buses"][b] = row
            if not all(map(math.isfinite,row.values())) or row["WMOD"] != 0 or \
                    abs(row["MBASE"]-helper.MBASE[b]) > 1e-4 or row["V"] < .90 or \
                    not row["QMIN"]-1e-4 <= row["Q"] <= row["QMAX"]+1e-4 or \
                    math.hypot(row["P"], row["Q"]) > 1.1*helper.BTB_MVA*row["V"]:
                raise ValueError(f"Bus {b}: incompatible SAV or operating limits: {row}")
            point = helper.fit(row["P"], row["Q"], row["MBASE"])
            args = match[3].strip().split()
            if len(args) != 54 or list(map(int,args[:12])) != [1,1,6,42,9,34]+point["icons"]:
                raise ValueError(f"Bus {b}: unexpected layout or switches.")
            for j,(arg,want) in enumerate(zip(args[12:],point["con"])):
                tol = 1.0 if j == 16 else 1e-10  # Qref tolerance: 1 var
                if not math.isclose(float(arg),want,rel_tol=1e-6,abs_tol=tol):
                    raise ValueError(f"Bus {b} CON J+{j}: DYR does not match solved SAV.")
        dll_dir = os.add_dll_directory(str(root))
        get("addmodellibrary",psspy.addmodellibrary(str(dll)))
        get("dyre_new",psspy.dyre_new([1,1,1,1],str(dyr),"","",""))
        get("cong",psspy.cong(0))
        for n in (1,2,3):
            get("conl",psspy.conl(0,1,n,[0,0],[100.,0.,0.,100.]))
        get("ordr",psspy.ordr(0))
        get("fact",psspy.fact())
        get("tysl",psspy.tysl(0))
        get("channels",psspy.delete_all_plot_channels())
        for b,row in report["buses"].items():
            k = row["K"] = get("STATE",psspy.mdlind(b,"2","GEN","STATE"))
            l = row["L"] = get("VAR",psspy.mdlind(b,"2","GEN","VAR"))
            for idx,label in ((13,"valid"),(17,"error"),(15,"P_MW"),(16,"Q_Mvar"),
                              (14,"Vpu"),(12,"residual_W")):
                get(label,psspy.var_channel([-1,l+idx],f"B{b}_{label}"))
            get("omega",psspy.state_channel([-1,k],f"B{b}_omega_rad_s"))
            get("Vdc",psspy.state_channel([-1,k+1],f"B{b}_Vdc"))
        get("settings",psspy.dynamics_solution_param_2(
            [100]+[psspy.getdefaultint()]*7,[.1,1e-7,.0001]+[psspy.getdefaultreal()]*5))
        get("strt_2",psspy.strt_2([1,0],str(out/"btb_init.out")))
        issues = []
        for b,row in report["buses"].items():
            values = {name:get(name,psspy.dsrval("VAR",row["L"]+idx))
                      for idx,name in ((13,"valid"),(17,"error"),(15,"P_MW"),(16,"Q_Mvar"),
                                       (14,"Vpu"),(12,"residual_W"),(23,"wind_m_s"))}
            values["omega_rad_s"] = get("omega",psspy.dsrval("STATE",row["K"]))
            values["Vdc"] = get("Vdc",psspy.dsrval("STATE",row["K"]+1))
            row["init"] = values
            if not all(map(math.isfinite,values.values())) or values["valid"] < .5 or \
                    abs(values["error"]) > .5 or abs(values["P_MW"]-row["P"]) > 1e-5 or \
                    abs(values["Q_Mvar"]-row["Q"]) > 1e-5 or abs(values["Vpu"]-row["V"]) > .001:
                issues.append(b)
        if issues:
            raise RuntimeError(f"Review initialization for bus(es) {issues}")
        report["status"] = "Sampled flags, P, Q and V match. Inspect logs, island references and energy residuals. No RUN."
    except Exception:
        (out/"error.txt").write_text(traceback.format_exc(),encoding="utf-8")
        raise
    finally:
        if dll_dir is not None:
            dll_dir.close()
        (out/"init.json").write_text(json.dumps(report,indent=2),encoding="utf-8")
        logs(1)
        print("WTBTB60:",report["status"],out)

btb_check()
