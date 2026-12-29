! Regression: reported solved P/Q; single precision CON and VOLT.
program verify_init_precision
  use wt_pmsg60_body
  implicit none
  type(body_parameters) p
  real(dp) x(2),diag(5),p0,q0,we
  complex(dp) v
  integer ierr
  p%aero_id=1
  p%rs=1.00000001490116119e-01_dp
  p%ld=2.49999994412064552e-03_dp
  p%lq=2.49999994412064552e-03_dp
  p%psi_f=2.35200002789497375e-01_dp
  p%inertia=1.99999995529651642e-02_dp
  p%damping=0.00000000000000000e+00_dp
  v=cmplx(8.76840979815170698e+01_dp,-6.42769506893952292e-01_dp,dp)
  p0=9.47064370716511235e+02_dp
  q0=2.46547682886963188e-01_dp
  we=2._dp*acos(-1._dp)*60._dp
  call initialize_surface_machine(p,v,p0,q0,we,x,ierr,diag)
  if(ierr/=0) stop 1
  if(abs(diag(3))<=1.e-5_dp*max(1._dp,abs(q0))) stop 2
  if(abs(diag(2))>diag(5).or.abs(diag(3))>diag(5)) stop 3
  print *, 'Curve, old Q error, new PQ tolerance:',p%aero_id,diag(3),diag(5)
  call initialize_surface_machine(p,2._dp*v,p0,q0,we,x,ierr,diag)
  if(ierr/=6) stop 4
  p%aero_id=2
  p%rs=1.00000001490116119e-01_dp
  p%ld=2.49999994412064552e-03_dp
  p%lq=2.49999994412064552e-03_dp
  p%psi_f=2.35200002789497375e-01_dp
  p%inertia=1.99999995529651642e-02_dp
  p%damping=0.00000000000000000e+00_dp
  v=cmplx(8.75012104007314520e+01_dp,-6.41428846924531615e-01_dp,dp)
  p0=1.08011191964605746e+03_dp
  q0=2.81183728668679522e-01_dp
  we=2._dp*acos(-1._dp)*60._dp
  call initialize_surface_machine(p,v,p0,q0,we,x,ierr,diag)
  if(ierr/=0) stop 1
  if(abs(diag(3))<=1.e-5_dp*max(1._dp,abs(q0))) stop 2
  if(abs(diag(2))>diag(5).or.abs(diag(3))>diag(5)) stop 3
  print *, 'Curve, old Q error, new PQ tolerance:',p%aero_id,diag(3),diag(5)
  call initialize_surface_machine(p,2._dp*v,p0,q0,we,x,ierr,diag)
  if(ierr/=6) stop 4
  print *, 'PASS: old near-zero-Q failure reproduced; revised check passes; bad voltage rejected'
end program
