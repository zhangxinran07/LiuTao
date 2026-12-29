"""60Hz initial operating point; no PSS/E dependency. SI units internally."""
from pathlib import Path
import csv, math, cmath, struct

def fp32(x):return struct.unpack('f',struct.pack('f',float(x)))[0]

def lookup(s,curve,folder=None):
    folder=Path(folder) if folder else Path(__file__).resolve().parent
    rows=list(csv.DictReader((folder/'aero_pdf_digitized.csv').open()))
    if curve not in (1,2) or not math.isfinite(s):raise ValueError('Invalid curve/input')
    xs=[float(r['s_turbine_rpm_per_wind_mps']) for r in rows]
    if not xs[0]<=s<=xs[-1]:raise ValueError('Outside aerodynamic table')
    ys=[float(r[f'ct{curve}_Nm_per_mps2']) for r in rows]
    for i in range(len(xs)-1):
        if s<=xs[i+1]:return ys[i]+(s-xs[i])/(xs[i+1]-xs[i])*(ys[i+1]-ys[i])

def calibrate(p_mw,q_mvar,vm,curve,folder=None):
    if not all(math.isfinite(x) for x in (p_mw,q_mvar,vm)) or p_mw<=0 or vm<=0:
        raise ValueError('Requires finite positive generation P and voltage')
    # Match the actual REAL*4 CON values read by the Fortran adapter.
    rs,ld,lq,psi,J,B=map(fp32,[.1,.0025,.0025,.2352,.02,0])
    poles=5; frequency=60.; we=2*math.pi*frequency; omega=we/poles
    s=720./25./12.5;ct=lookup(s,curve,folder)
    torque=ct*12.5**2/25.;pa=torque*omega
    iq=-(torque-B*omega)/(1.5*poles*psi)
    E=we*psi;X=we*ld;ratio=q_mvar/p_mw
    # Q_unit/P_unit=Q_total/P_total, with iq fixed by shaft equilibrium.
    a=X-ratio*rs;b=E;c=a*iq**2+(2./3.)*ratio*pa
    disc=b*b-4*a*c
    if disc<0:raise ValueError('No real fixed-flux equilibrium for solved Q/P')
    denom=b+math.sqrt(disc)
    if abs(denom)<1e-12:raise ValueError('Degenerate equilibrium')
    id=-2*c/denom # low-current root
    ud=rs*id-we*lq*iq;uq=rs*iq+we*ld*id+E
    pe=-1.5*(ud*id+uq*iq);qe=-1.5*(uq*id-ud*iq)
    if pe<=0:raise ValueError('PDF machine cannot export at this operating point')
    factor=p_mw*1e6/pe
    # Constant ideal voltage-ratio mapping between numerical 69kV bus and machine.
    vb=abs(complex(ud,uq))/(math.sqrt(2./3.)*vm*1e3)
    result=dict(curve=curve,p_mw=p_mw,q_mvar=q_mvar,vm=vm,frequency_Hz=frequency,
        generator_rpm=720.,wind_mps=12.5,gear=25.,turbine_rpm=28.8,s=s,ct=ct,
        omega=omega,id=id,iq=iq,ud=ud,uq=uq,torque_Nm=torque,pa_W=pa,pe_W=pe,qe_var=qe,
        equivalent_capacity_factor=factor,machine_side_base_kV=vb,
        kinetic_H_seconds=.5*J*omega**2/pa)
    result['con']=[rs,ld,lq,psi,J,B,vb,frequency,p_mw,q_mvar,factor]
    return result

def record(bus,point):
    values=' '.join(f'{x:.12g}' for x in point['con'])
    return f"{bus} 'USRMDL' '2' 'WTPMSG60' 1 1 2 11 2 17\n5 {point['curve']}\n{values} /\n"

def replace_wt4(text,points):
    import re
    pat=r"\s*(?:15|17)\s+'WT4[GE]1'\s+2\b[^/]*\/"
    updated,n=re.subn(pat,'',text,flags=re.S)
    if n!=4:raise ValueError(f'Expected 4 WT4G1/WT4E1 records, found {n}; input DYR not the supplied case')
    return updated.rstrip()+'\n\n'+'\n'.join(record(b,points[b]) for b in (15,17))
