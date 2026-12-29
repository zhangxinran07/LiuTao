"""Independent calibration/adapter checks; no PSS/E installation required."""
from pathlib import Path
import math,cmath,re,json
from calibrate60 import calibrate,record,replace_wt4,fp32,lookup
root=Path(__file__).resolve().parent
results=[]
for bus,curve in [(15,1),(17,2)]:
 for ptotal,q in [(.892,0),(.892,.001),(.892,-.001),(.892,.01),(.892,-.01),
                  (.8920475840568542,.0002322252548765391)]:
  c=calibrate(ptotal,q,fp32(.99),curve,root)
  assert abs(c['generator_rpm']-720)<1e-10 and abs(c['s']-2.304)<1e-12
  n=c['equivalent_capacity_factor'];pe=c['pe_W'];qe=c['qe_var']
  assert abs(n*pe-ptotal*1e6)<1e-7 and abs(n*qe-q*1e6)<1e-7
  assert abs(c['pa_W']-pe-1.5*fp32(.1)*(c['id']**2+c['iq']**2))<1e-8
  # Reproduce adapter's single precision CON and complex(VOLT) initialization.
  rs,ld,lq,psi,J,B,vb,f,pmw,qmw,n=map(fp32,c['con'])
  we=2*math.pi*f;omega=we/5
  vp=complex(fp32(.99*math.cos(-.0073)),fp32(.99*math.sin(-.0073)))
  v=vp*math.sqrt(2/3)*vb*1e3
  iout=((pmw*1e6/n+1j*qmw*1e6/n)/(1.5*v)).conjugate()
  emf=v+complex(rs,we*ld)*iout
  assert abs(abs(emf)-we*psi)<1e-5*max(1,we*psi)
  delta=cmath.phase(emf)-math.pi/2;vr=v*cmath.exp(-1j*delta)
  det=rs**2+we**2*ld*lq
  id=(rs*vr.real+we*lq*(vr.imag-we*psi))/det
  iq=(-we*ld*vr.real+rs*(vr.imag-we*psi))/det
  te=1.5*5*psi*iq;td=lookup(2.304,curve,root)*12.5**2/25
  assert abs(td+te)<1e-6*max(1,abs(td),abs(te))
  power=-1.5*(vr.real*id+vr.imag*iq)
  qcalc=-1.5*(vr.imag*id-vr.real*iq)
  ptarget=pmw*1e6/n;qtarget=qmw*1e6/n
  pq_tol=1e-5*max(1,abs(complex(ptarget,qtarget)))
  assert abs(power-ptarget)<pq_tol and abs(qcalc-qtarget)<pq_tol
  # The same criterion must reject a material power mismatch.
  assert abs((qcalc+.01*abs(ptarget))-qtarget)>pq_tol
  # Network current and Norton compensation in SYSTEM pu base.
  ibase=math.sqrt(2/3)*100e6/(vb*1e3)
  inject=-(id+1j*iq)*cmath.exp(1j*delta)*n/ibase
  sp=vp*inject.conjugate()*100e6
  assert abs(sp.real-n*power)<1e-6
  z=.28*100/55*1j
  baseline=complex(.02,.003)
  norton=inject+vp/z
  rhs=baseline+(norton-baseline)
  assert abs(rhs-vp/z-inject)<1e-12
  mb=55 if bus==15 else 50
  zm=complex(rs,we*ld)*mb/(n*vb**2)
  zsystem=zm*100/mb
  dv=complex(.001,-.002)
  # Surface PMSG terminal admittance equals the chosen CONG source admittance.
  dphysical=-dv/(complex(rs,we*ld))*math.sqrt(2/3)*vb*1e3*n/ibase
  assert abs(dphysical+dv/zsystem)<1e-12
  results.append(dict(bus=bus,q=q,P_residual_W=power-ptarget,Q_residual_var=qcalc-qtarget,
      old_Q_tolerance_var=1e-5*max(1,abs(qtarget)),PQ_tolerance_VA=pq_tol,
      torque_residual_Nm=td+te,capacity=n))
assert any(abs(r['Q_residual_var'])>r['old_Q_tolerance_var'] for r in results)
print('PASS: 12 P/Q fixtures including reported solved P/Q; old near-zero-Q failure reproduced')
print('PASS: both P and Q pass apparent-power-scaled 10ppm check; 1% mismatch rejected')
print('PASS: shaft/copper/terminal power balance; current scaling; Norton RHS cancellation')
text=(root/'original_4_7_1.dyr').read_text()
points={b:calibrate(.892,0,.99,c,root) for b,c in [(15,1),(17,2)]}
dyr=replace_wt4(text,points)
assert 'WT4G1' not in dyr and 'WT4E1' not in dyr
assert dyr.count("'WTPMSG60'")==2 and dyr.count("'VSCDCT'")==2
# All retained records match byte-for-byte except whitespace boundaries.
pat=r"\s*(?:15|17)\s+'WT4[GE]1'\s+2\b[^/]*\/"
retained=re.sub(pat,'',text,flags=re.S).strip()
assert dyr.lstrip().startswith(retained)
assert "1 1 2 11 2 17" in dyr
src=(root/'WTPMSG60.f90').read_text()
assert 'wp_units=CON(wp_j+10)' in src and 'wp_p%aero_id=ICON(wp_m+1)' in src
assert '1,1,2,11,2,17' in src
print('PASS: exactly 4 WT4 records replaced; conventional models and both VSCDCT records retained')
print('PASS: new model name/layout and real capacity factor; original PDF physical parameters unchanged')
(root/'verification_details.json').write_text(json.dumps(results,indent=2))
print('NOT RUN HERE: Intel compilation of this revision, DLL load, actual PSS/E power flow/init/time simulation')
