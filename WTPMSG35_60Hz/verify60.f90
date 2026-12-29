! Standalone numerical core test; NEVER include PROGRAM in a PSS/E DLL.
program verify_pdf
  use wt_pmsg60_body
  use pdf_aero60_reference
  implicit none
  type(body_parameters) p
  real(dp) s,tw,td,ct,w,we,iq,ud,uq,x(2),dx(2),y(12),expected
  complex(dp) v
  integer i,j,ierr
  do j=1,2
    p%aero_id=j
    do i=1,n_aero
      call lookup_ct(s_table(i),j,ct,ierr)
      expected=ct1_table(i)
      if(j==2) expected=ct2_table(i)
      if(ierr/=0.or.abs(ct-expected)>1.e-12_dp) stop 1
    enddo
    call aerodynamic_torque(p,0._dp,s,tw,td,ct,ierr)
    if(ierr/=0.or.tw<=0.or.td<=0) stop 2
    w=720._dp*2*acos(-1._dp)/60
    call aerodynamic_torque(p,w,s,tw,td,ct,ierr)
    if(ierr/=0.or.abs(s-2.304_dp)>1.e-10_dp) stop 3
    if(abs(tw*w/reference_gear-td*w)>1.e-8_dp) stop 4
    ! Actual PDF PMSG constants; construct a standalone steady operating point.
    ! This is NOT a 60Hz PSS/E network initialization fixture.
    we=p%pole_pairs*w
    iq=-td/(1.5_dp*p%pole_pairs*p%psi_f)
    ud=-we*p%lq*iq
    uq=p%rs*iq+we*p%psi_f
    v=cmplx(ud,uq,dp); x=[w,0._dp]
    call evaluate_body(p,x,v,we,dx,y,ierr)
    if(ierr/=0.or.maxval(abs(dx))>1.e-6_dp.or.abs(y(12))>1.e-7_dp) stop 5
    call initialize_surface_machine(p,v,y(4),y(11),we,x,ierr)
    if(ierr/=0) stop 6
    call evaluate_body(p,x,v,we,dx,y,ierr)
    if(ierr/=0.or.maxval(abs(dx))>1.e-5_dp) stop 7
    v=v*2
    call initialize_surface_machine(p,v,y(4),y(11),we,x,ierr)
    if(ierr/=6) stop 8
    print *, 'Curve, s, CT, shaft torque, aero W:',j,s,ct,td,td*w
  enddo
  call lookup_ct(-1._dp,1,ct,ierr)
  if(ierr/=4) stop 9
  call lookup_ct(28.1_dp,2,ct,ierr)
  if(ierr/=4) stop 10
  call lookup_ct(12._dp,3,ct,ierr)
  if(ierr/=9) stop 11
  p%aero_id=1
  call aerodynamic_torque(p,-1._dp,s,tw,td,ct,ierr)
  if(ierr/=3) stop 12
  print *, 'PASS: both tables, zero-speed torque, gear power, dq equilibrium, init and range checks'
end program
