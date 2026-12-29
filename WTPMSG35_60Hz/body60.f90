module pdf_aero60_reference
  use iso_fortran_env, only: ref_dp=>real64
  use, intrinsic :: ieee_arithmetic, only: ieee_is_finite
  implicit none
  private
  public :: fixed_wind, reference_gear, n_aero, s_table, ct1_table, ct2_table, lookup_ct
  real(ref_dp), parameter :: fixed_wind=12.5_ref_dp
  real(ref_dp), parameter :: reference_gear=25._ref_dp
  integer, parameter :: n_aero=27
  real(ref_dp), parameter :: s_table(n_aero)=[ &
    0.000000000000_ref_dp, 1.666666666667_ref_dp, 2.000000000000_ref_dp, 3.333333333333_ref_dp , &
    4.000000000000_ref_dp, 5.000000000000_ref_dp, 6.000000000000_ref_dp, 6.666666666667_ref_dp , &
    8.000000000000_ref_dp, 8.333333333333_ref_dp, 10.000000000000_ref_dp, 11.666666666667_ref_dp , &
    12.000000000000_ref_dp, 13.333333333333_ref_dp, 14.000000000000_ref_dp, 15.000000000000_ref_dp , &
    16.000000000000_ref_dp, 16.666666666667_ref_dp, 18.000000000000_ref_dp, 18.333333333333_ref_dp , &
    20.000000000000_ref_dp, 21.666666666667_ref_dp, 22.000000000000_ref_dp, 23.333333333333_ref_dp , &
    24.000000000000_ref_dp, 26.000000000000_ref_dp, 28.000000000000_ref_dp ]
  real(ref_dp), parameter :: ct1_table(n_aero)=[ &
    1.958000000000_ref_dp, 1.997000000000_ref_dp, 1.995000000000_ref_dp, 2.132000000000_ref_dp , &
    2.119000000000_ref_dp, 2.188000000000_ref_dp, 2.272000000000_ref_dp, 2.523000000000_ref_dp , &
    2.560000000000_ref_dp, 2.769000000000_ref_dp, 3.102000000000_ref_dp, 3.612000000000_ref_dp , &
    3.765000000000_ref_dp, 3.733000000000_ref_dp, 3.604000000000_ref_dp, 3.406000000000_ref_dp , &
    3.244000000000_ref_dp, 3.139000000000_ref_dp, 2.967000000000_ref_dp, 2.922000000000_ref_dp , &
    2.734000000000_ref_dp, 2.563000000000_ref_dp, 2.526000000000_ref_dp, 2.391000000000_ref_dp , &
    2.312000000000_ref_dp, 1.210000000000_ref_dp, 0.695000000000_ref_dp ]
  real(ref_dp), parameter :: ct2_table(n_aero)=[ &
    2.214000000000_ref_dp, 2.217000000000_ref_dp, 2.289000000000_ref_dp, 2.397000000000_ref_dp , &
    2.347000000000_ref_dp, 2.472000000000_ref_dp, 2.556000000000_ref_dp, 2.651000000000_ref_dp , &
    3.187000000000_ref_dp, 3.320000000000_ref_dp, 3.719000000000_ref_dp, 4.124000000000_ref_dp , &
    4.090000000000_ref_dp, 3.841000000000_ref_dp, 3.682000000000_ref_dp, 3.459000000000_ref_dp , &
    3.274000000000_ref_dp, 3.158000000000_ref_dp, 2.952000000000_ref_dp, 2.906000000000_ref_dp , &
    2.674000000000_ref_dp, 2.460000000000_ref_dp, 2.408000000000_ref_dp, 2.232000000000_ref_dp , &
    2.119000000000_ref_dp, 0.808000000000_ref_dp, 0.107000000000_ref_dp ]
contains
  subroutine lookup_ct(s, curve_id, ct, ierr)
    real(ref_dp), intent(in) :: s
    integer, intent(in) :: curve_id
    real(ref_dp), intent(out) :: ct
    integer, intent(out) :: ierr
    real(ref_dp) a, table(n_aero)
    integer k
    ct=0; ierr=4
    if(.not.ieee_is_finite(s)) return
    if(s<s_table(1).or.s>s_table(n_aero)) return
    select case(curve_id)
    case(1)
      table=ct1_table
    case(2)
      table=ct2_table
    case default
      ierr=9; return
    end select
    do k=1,n_aero-1
      if(s<=s_table(k+1)) then
        a=(s-s_table(k))/(s_table(k+1)-s_table(k))
        ct=table(k)+a*(table(k+1)-table(k))
        ierr=0; return
      endif
    enddo
  end subroutine
end module pdf_aero60_reference

module wt_pmsg60_body
  use iso_fortran_env, only: dp => real64
  use, intrinsic :: ieee_arithmetic, only: ieee_is_finite
  use pdf_aero60_reference, only: fixed_wind, reference_gear, lookup_ct
  implicit none
  private
  public :: dp, body_parameters, valid_machine, solve_dq, aerodynamic_torque
  public :: evaluate_body, initialize_surface_machine
  type :: body_parameters
    real(dp) :: rs=0.1_dp, ld=0.0025_dp, lq=0.0025_dp, psi_f=0.2352_dp
    real(dp) :: inertia=0.02_dp, damping=0.0_dp
    integer :: pole_pairs=5, aero_id=1
    ! aero_id=1 or 2 selects PDF turbine curve; no geometric radius assumed.
  end type
contains
  logical function valid_machine(p)
    type(body_parameters), intent(in) :: p
    valid_machine=all(ieee_is_finite([p%rs,p%ld,p%lq,p%psi_f,p%inertia,p%damping])) &
      .and. p%rs>=0 .and. p%ld>0 .and. p%lq>0 .and. p%psi_f>0 &
      .and. p%inertia>0 .and. p%damping>=0 .and. p%pole_pairs>0 &
      .and. (p%aero_id==1.or.p%aero_id==2)
  end function

  subroutine solve_dq(p,omega,ud,uq,id,iq,te,pexport,pcu,ierr)
    type(body_parameters), intent(in) :: p
    real(dp), intent(in) :: omega,ud,uq
    real(dp), intent(out) :: id,iq,te,pexport,pcu
    integer, intent(out) :: ierr
    real(dp) :: we,det,bq
    id=0; iq=0; te=0; pexport=0; pcu=0; ierr=1
    if(.not.valid_machine(p)) return
    if(.not.all(ieee_is_finite([omega,ud,uq])) .or. omega<0) return
    we=p%pole_pairs*omega
    det=p%rs**2+we**2*p%ld*p%lq
    if(det<=tiny(1.0_dp)) then
      ierr=2; return
    endif
    bq=uq-we*p%psi_f
    id=(p%rs*ud+we*p%lq*bq)/det
    iq=(-we*p%ld*ud+p%rs*bq)/det
    te=1.5_dp*p%pole_pairs*(p%psi_f*iq+(p%ld-p%lq)*id*iq)
    pexport=-1.5_dp*(ud*id+uq*iq)
    pcu=1.5_dp*p%rs*(id**2+iq**2)
    ierr=0
  end subroutine

  subroutine aerodynamic_torque(p,omega,s,tm_wt,tdrive,ct,ierr)
    type(body_parameters), intent(in) :: p
    real(dp), intent(in) :: omega
    real(dp), intent(out) :: s,tm_wt,tdrive,ct
    integer, intent(out) :: ierr
    real(dp) :: turbine_rpm
    s=0; tm_wt=0; tdrive=0; ct=0; ierr=3
    if(.not.valid_machine(p).or..not.ieee_is_finite(omega)) return
    if(omega<0) return
    turbine_rpm=omega/reference_gear*60._dp/(2._dp*acos(-1._dp))
    s=turbine_rpm/fixed_wind
    call lookup_ct(s,p%aero_id,ct,ierr)
    if(ierr/=0) return
    tm_wt=ct*fixed_wind**2
    tdrive=tm_wt/reference_gear
    ierr=0
  end subroutine

  subroutine evaluate_body(p,x,vphase_peak,omega_ref,dx,y,ierr)
    type(body_parameters), intent(in) :: p
    ! x=[omega_m rad/s, delta_e rad]; delta is d-axis relative reference frame.
    ! vphase_peak: balanced phase peak voltage vector in that reference frame.
    ! omega_ref: angular speed of reference frame [ELECTRICAL rad/s].
    real(dp), intent(in) :: x(2),omega_ref
    complex(dp), intent(in) :: vphase_peak
    real(dp), intent(out) :: dx(2),y(12)
    integer, intent(out) :: ierr
    complex(dp) :: vrot
    real(dp) :: id,iq,te,pe,pcu,s_aero,tw,td,pm,we,ct
    dx=0; y=0; ierr=1
    if(.not.valid_machine(p)) return
    if(.not.all(ieee_is_finite([x,omega_ref,real(vphase_peak),aimag(vphase_peak)]))) return
    vrot=vphase_peak*cmplx(cos(x(2)),-sin(x(2)),dp)
    call solve_dq(p,x(1),real(vrot,dp),aimag(vrot),id,iq,te,pe,pcu,ierr)
    if(ierr/=0) return
    call aerodynamic_torque(p,x(1),s_aero,tw,td,ct,ierr)
    if(ierr/=0) return
    we=p%pole_pairs*x(1); pm=td*x(1)
    dx(1)=(td+te-p%damping*x(1))/p%inertia
    dx(2)=we-omega_ref
    ! y=[id,iq,Te_motor,P_export,P_copper,T_wt,T_drive,s_aero,P_aero,
    !    f_e, Q_export, reduced-model power balance residual].
    y=[id,iq,te,pe,pcu,tw,td,s_aero,pm,we/(2*acos(-1.0_dp)), &
      -1.5_dp*(aimag(vrot)*id-real(vrot,dp)*iq), &
      pm-pe-pcu-p%damping*x(1)**2-p%inertia*x(1)*dx(1)]
  end subroutine

  subroutine initialize_surface_machine(p,vphase_peak,pout,qout,omega_ref,x,ierr,diagnostics)
    type(body_parameters), intent(in) :: p
    complex(dp), intent(in) :: vphase_peak
    real(dp), intent(in) :: pout,qout,omega_ref
    real(dp), intent(out) :: x(2)
    integer, intent(out) :: ierr
    real(dp), intent(out), optional :: diagnostics(5)
    complex(dp) :: iout,emf
    real(dp) :: dx(2),y(12),scale,pq_scale,pq_tol,emf_error
    x=0; ierr=1
    if(present(diagnostics)) diagnostics=0._dp
    if(.not.valid_machine(p)) return
    if(.not.all(ieee_is_finite([real(vphase_peak),aimag(vphase_peak),pout,qout,omega_ref]))) return
    if(abs(vphase_peak)<=tiny(1.0_dp) .or. omega_ref<=0) return
    ! Closed-form initialization is restricted to a surface PMSG (Ld=Lq).
    if(abs(p%ld-p%lq)>1.0e-12_dp) then
      ierr=5; return
    endif
    iout=conjg(cmplx(pout,qout,dp)/(1.5_dp*vphase_peak))
    emf=vphase_peak+cmplx(p%rs,omega_ref*p%ld,dp)*iout
    emf_error=abs(emf)-omega_ref*p%psi_f
    ! PSS/E stores CON and VOLT in single precision. Near Q=0 a relative
    ! Q-only test degenerates into an excessively tight absolute tolerance.
    ! Apply the existing 10ppm criterion to initial apparent power instead.
    pq_scale=max(1._dp,abs(cmplx(pout,qout,dp)))
    pq_tol=1.e-5_dp*pq_scale
    if(present(diagnostics)) then
      diagnostics(1)=emf_error
      diagnostics(5)=pq_tol
    endif
    if(abs(abs(emf)-omega_ref*p%psi_f)>1.0e-5_dp*max(1.0_dp,omega_ref*p%psi_f)) then
      ierr=6; return
    endif
    x=[omega_ref/p%pole_pairs,atan2(aimag(emf),real(emf,dp))-acos(-1.0_dp)/2]
    call evaluate_body(p,x,vphase_peak,omega_ref,dx,y,ierr)
    if(ierr/=0) return
    if(present(diagnostics)) then
      diagnostics(2)=y(4)-pout
      diagnostics(3)=y(11)-qout
      diagnostics(4)=p%inertia*dx(1)
    endif
    scale=max(1.0_dp,abs(y(7)),abs(y(3)))
    if(abs(p%inertia*dx(1))>1.0e-6_dp*scale) then
      ierr=7; return
    endif
    if(abs(y(4)-pout)>pq_tol.or.abs(y(11)-qout)>pq_tol) then
      ierr=8; return
    endif
    ierr=0
  end subroutine
end module

