# Voltage-adjusted network: run verify_voltage_psse35.py first.
# Run INSIDE a fresh PSS/E35.5 GUI session. This reloads the supplied original RAW.
# Default extraction directory: D:\WTPMSG35_50Hz. For another location set
# WTPMSG50_ROOT in the PSS/E Python console before executing this script.
from pathlib import Path
import sys,json,math,csv,traceback,importlib.util
ROOT=Path(globals().get('WTPMSG50_ROOT',r'D:\WTPMSG35_50Hz'))
ROOT=ROOT.resolve()
if not ROOT.is_dir():raise RuntimeError('Package directory not found: '+str(ROOT))
spec=importlib.util.spec_from_file_location('calibrate50',str(ROOT/'calibrate50.py'))
cal=importlib.util.module_from_spec(spec);spec.loader.exec_module(cal)
import psspy

def checked(label,result):
    ierr=result[0] if isinstance(result,tuple) else result
    if ierr!=0:raise RuntimeError(f'{label}: ierr={ierr}')
    return result[1] if isinstance(result,tuple) and len(result)==2 else result

def main():
    dll=ROOT/'WTPMSG50.dll'
    if not dll.is_file():raise RuntimeError('Build WTPMSG50.dll first; the old WTPMSG35_2.dll is incompatible')
    (ROOT/'run_exception.txt').unlink(missing_ok=True)
    (ROOT/'validation_samples.json').unlink(missing_ok=True)
    checked('Progress log',psspy.progress_output(2,str(ROOT/'psse_progress.txt'),[0,0]))
    checked('Report log',psspy.report_output(2,str(ROOT/'psse_report.txt'),[0,0]))
    checked('Alert log',psspy.alert_output(2,str(ROOT/'psse_alert.txt'),[0,0]))
    checked('DLL load',psspy.addmodellibrary(str(dll)))
    checked("base frequency",psspy.base_frequency(50.0))
    checked('Read original RAW',psspy.read(0,str(ROOT/'voltage_adjusted.raw')))
    if checked("RAW frequency",psspy.base_frequency())!=50.:raise ValueError("Expected 50 Hz RAW")
    # Change only classification: generator model IC=1 is conventional, not WT4.
    default_i=psspy.getdefaultint();default_r=psspy.getdefaultreal()
    for bus in (15,17):
        ints=[default_i]*6;ints[5]=0
        flag=psspy.machine_chng_2(bus,'2',ints,[default_r]*17)
        if flag not in (0,-1):raise RuntimeError('Clear WMOD failed: '+str(flag))
        if flag==-1:print('WMOD classification warning at bus',bus,'; verify the value and inspect progress log')
        if checked('Read WMOD',psspy.macint(bus,'2','WMOD'))!=0:raise RuntimeError('WMOD did not become zero')
    checked('Power flow',psspy.fnsl([0,0,0,1,1,0,99,0]))
    if psspy.solved()!=0:raise RuntimeError('Power flow did not converge; no DYR calibration performed')
    points={}
    for bus,curve in [(15,1),(17,2)]:
        p=checked('P',psspy.macdat(bus,'2','P'));q=checked('Q',psspy.macdat(bus,'2','Q'))
        vm=checked('Voltage',psspy.busdat(bus,'PU'))
        points[bus]=cal.calibrate(p,q,vm,curve,ROOT)
        mb=checked('MBASE',psspy.macdat(bus,'2','MBASE'))
        n=points[bus]['equivalent_capacity_factor'];vb=points[bus]['machine_side_base_kV']
        zr=points[bus]['con'][0]*mb/(n*vb*vb)
        zx=2*math.pi*50*points[bus]['con'][1]*mb/(n*vb*vb)
        # Match CONG's constant Norton admittance to the physical body at 50Hz.
        # ZSORCE is on machine MVA base; terminal network topology is unchanged.
        vals=[default_r]*17;vals[7]=zr;vals[8]=zx
        checked('Match source impedance',psspy.machine_chng_2(bus,'2',[default_i]*6,vals))
        points[bus]['source_R_pu_MBASE']=zr;points[bus]['source_X_pu_MBASE']=zx
        print('BUS',bus,'solved P/Q MW/Mvar',p,q,'capacity factor',points[bus]['equivalent_capacity_factor'])
    (ROOT/'calibration_solved.json').write_text(json.dumps(points,indent=2),encoding='utf-8')
    dyr=cal.replace_wt4((ROOT/'original_4_7_1.dyr').read_text(encoding='utf-8-sig'),points)
    (ROOT/'case50_solved.dyr').write_text(dyr,encoding='ascii')
    checked('Save solved case',psspy.save(str(ROOT/'case50_solved.sav')))
    checked('Read new DYR',psspy.dyre_new([1,1,1,1],str(ROOT/'case50_solved.dyr'),'','',''))
    checked('Generator conversion',psspy.cong(0))
    # Explicit standard initial load conversion: P constant-current, Q admittance.
    for mode in (1,2,3):checked('Load conversion',psspy.conl(0,1,mode,[0,0],[100.,0.,0.,100.]))
    checked('Ordering',psspy.ordr(0));checked('Factorization',psspy.fact());checked('TYSL',psspy.tysl(0))
    checked('Clear channels',psspy.delete_all_plot_channels())
    starts={}
    for bus in (15,17):
        l=checked('VAR index',psspy.mdlind(bus,'2','GEN','VAR'))
        k=checked('STATE index',psspy.mdlind(bus,'2','GEN','STATE'))
        starts[bus]=(l,k)
        for offset,label in [(12,'valid'),(16,'error'),(14,'P_MW'),(15,'Q_Mvar'),(7,'aero_s'),(9,'f_Hz')]:
            checked('VAR channel',psspy.var_channel([-1,l+offset],f'B{bus}_{label}'))
        checked('Speed state channel',psspy.state_channel([-1,k],f'B{bus}_omega_radps'))
        checked('Voltage channel',psspy.machine_array_channel([-1,4,bus],'2',f'B{bus}_Vpu'))
    # Small J at 600rpm gives low inertia. Begin with 0.1ms; refine from evidence.
    ints=[default_i]*8;ints[0]=100
    reals=[default_r]*8;reals[0]=.1;reals[1]=1e-7;reals[2]=.0001
    checked('Simulation settings',psspy.dynamics_solution_param_2(ints,reals))
    checked('Initialization',psspy.strt_2([1,0],str(ROOT/'case50_no_disturbance.out')))
    samples=[]
    def snapshot(label):
        result={'time':checked('Time',psspy.dsrval('TIME',0)),'label':label,'machines':{}}
        invalid=[]
        for bus,(l,k) in starts.items():
            get=lambda i:checked('VAR',psspy.dsrval('VAR',l+i))
            valid,code=get(12),get(16)
            data=dict(valid=valid,error=code,P_MW=get(14),Q_Mvar=get(15),
                omega_radps=checked('State',psspy.dsrval('STATE',k)),aero_s=get(7),frequency_Hz=get(9))
            if not all(math.isfinite(x) for x in data.values()):raise RuntimeError('Nonfinite machine outputs')
            result['machines'][bus]=data
            print(label,'BUS',bus,data)
            if valid<.5 or abs(code)>.5 or abs(data['frequency_Hz']-50.)>.01:invalid.append(bus)
        samples.append(result)
        (ROOT/'validation_samples.json').write_text(json.dumps(samples,indent=2),encoding='utf-8')
        if invalid:raise RuntimeError('Invalid initialization/model at buses '+str(invalid)+': '+str(result['machines']))
    snapshot('initial')
    for bus in (15,17):
        d=samples[0]['machines'][bus];target=points[bus]
        if abs(d['P_MW']-target['p_mw'])>max(1e-5,1e-4*abs(target['p_mw'])):
            raise RuntimeError('Initialized P differs from solved flow at bus '+str(bus))
        if abs(d['Q_Mvar']-target['q_mvar'])>max(1e-5,1e-4*abs(target['q_mvar'])):
            raise RuntimeError('Initialized Q differs from solved flow at bus '+str(bus))
    for t in [.01,.1,.5,1.]:
        checked('RUN',psspy.run(0,t,100,1,0));snapshot('run')
    first=samples[0]['machines'];last=samples[-1]['machines']
    for bus in (15,17):
        a,b=first[bus],last[bus]
        if abs(b['P_MW']-a['P_MW'])>max(1e-4,.001*abs(a['P_MW'])) or abs(b['omega_radps']-a['omega_radps'])>.001*a['omega_radps']:
            raise RuntimeError('No-disturbance drift at bus '+str(bus)+': inspect output and all initialization warnings')
    print('CHECKPOINT PASSED: custom valid flags and endpoint P/speed drift. Inspect full log and full time traces before acceptance.')
    print('Results:',ROOT/'validation_samples.json',ROOT/'case50_no_disturbance.out')

try:
    main()
except Exception:
    text=traceback.format_exc();(ROOT/'run_exception.txt').write_text(text,encoding='utf-8');print(text);raise
