# Run inside a fresh PSS/E 35.5 GUI, before any CONG/CONL/dynamic conversion.
from pathlib import Path
import json,math,traceback
import psspy

ROOT=Path(globals().get('WTPMSG50_ROOT',r'D:\WTPMSG35_50Hz')).resolve()
def check(label,r):
    ierr=r[0] if isinstance(r,tuple) else r
    if ierr!=0:raise RuntimeError('%s: ierr=%s'%(label,ierr))
    return r[1] if isinstance(r,tuple) and len(r)==2 else r

def solve_case(name):
    check("base frequency",psspy.base_frequency(50.0))
    check('Read '+name,psspy.read(0,str(ROOT/name)))
    if check("frequency",psspy.base_frequency())!=50.:raise ValueError("Expected 50 Hz RAW")
    check('FNSL '+name,psspy.fnsl([0,0,0,1,1,0,99,0]))
    if psspy.solved()!=0:raise RuntimeError('Load flow not converged: '+name)
    buses={}
    for b in range(1,19):
        buses[str(b)]={'Vpu':check('Voltage',psspy.busdat(b,'PU'))}
    machines={}
    for b,id in [(1,'1'),(6,'1'),(8,'1'),(15,'2'),(17,'2')]:
        machines[str(b)]={k:check(k,psspy.macdat(b,id,k)) for k in ('P','Q','QMAX','QMIN')}
    result={'frequency_Hz':50.0,'file':name,'buses':buses,'machines':machines}
    if not all(math.isfinite(v) for group in (buses,machines) for row in group.values() for v in row.values()):
        raise RuntimeError('Nonfinite load-flow outputs')
    return result

def main():
    check('Progress',psspy.progress_output(2,str(ROOT/'voltage_progress.txt'),[0,0]))
    check('Report',psspy.report_output(2,str(ROOT/'voltage_report.txt'),[0,0]))
    check('Alert',psspy.alert_output(2,str(ROOT/'voltage_alert.txt'),[0,0]))
    for name in ('voltage_comparison.json','voltage_exception.txt'):
        (ROOT/name).unlink(missing_ok=True)
    before=solve_case('original_4_7_reference.raw')
    after=solve_case('voltage_adjusted.raw')
    failures=[]
    qold=before['machines']['1']['Q'];qnew=after['machines']['1']['Q']
    if abs(qnew)>=abs(qold)-.1:failures.append('Bus 1 |Q| did not decrease by at least 0.1 Mvar')
    for b,row in after['buses'].items():
        if not .95-1e-5<=row['Vpu']<=1.05+1e-5:failures.append('Voltage outside 0.95..1.05 pu at bus '+b)
    for b,row in after['machines'].items():
        if row['Q']<row['QMIN']-1e-3 or row['Q']>row['QMAX']+1e-3:
            failures.append('Generator Q limit exceeded at bus '+b)
    result={'before':before,'after':after,'bus1_absQ_reduction_Mvar':abs(qold)-abs(qnew),
            'passed':not failures,'failures':failures,
            'note':'Power-flow checks only, not dynamic/fault validation. Includes original case shunt handling and original non-transformer voltage-base warnings.'}
    (ROOT/'voltage_comparison.json').write_text(json.dumps(result,indent=2),encoding='utf-8')
    check('Screen progress',psspy.progress_output(1,'',[0,0]))
    check('Screen report',psspy.report_output(1,'',[0,0]))
    check('Screen alert',psspy.alert_output(1,'',[0,0]))
    print('BUS 1 Q before/after [Mvar]:',qold,qnew)
    print('BUS 1 |Q| reduction [Mvar]:',abs(qold)-abs(qnew))
    for b,row in after['buses'].items():print('BUS',b,'Vpu',row['Vpu'])
    if failures:raise RuntimeError('Checks failed; no new SAV saved: '+ '; '.join(failures))
    check('Save adjusted SAV',psspy.save(str(ROOT/'voltage_adjusted_solved.sav')))
    print('VOLTAGE CHECK PASSED. SAVED:',ROOT/'voltage_adjusted_solved.sav')
    print('The model DYR/DLL is not loaded by this script. Recalibrate PMSG before dynamics.')

try:
    main()
except Exception:
    detail=traceback.format_exc()
    (ROOT/'voltage_exception.txt').write_text(detail,encoding='utf-8')
    psspy.progress_output(1,'',[0,0]);psspy.report_output(1,'',[0,0]);psspy.alert_output(1,'',[0,0])
    print(detail)
    raise
