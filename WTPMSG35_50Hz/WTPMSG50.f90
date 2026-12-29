! WTPMSG50 fix1: precision-aware initialization check, 2026-10-26.
! Same physical equations and DYR layout; initial PQ tolerance uses apparent power.
! PDF Rs/Ld/Lq/psi/J/p and G=25 retained; fixed wind 12.5m/s.
! At 50Hz and p=5 the generator operates at 600rpm, NOT rated 7500rpm.
! CON(J+10) is a fitted equivalent capacity factor, NOT integer unit count.
! Conventional generator: RAW WMOD=0 at buses 15/17, ID 2.
! USRMDL: IC=1 IT=1 NI=2 NC=11 NS=2 NV=17.
! Compile this combined source only. No converter/MPPT model added.
! Existing source was compiled/loaded on user PC; this revision needs revalidation.

module pdf_aero50_reference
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
end module pdf_aero50_reference

module wt_pmsg50_body
  use iso_fortran_env, only: dp => real64
  use, intrinsic :: ieee_arithmetic, only: ieee_is_finite
  use pdf_aero50_reference, only: fixed_wind, reference_gear, lookup_ct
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

! --- PSS/E 35.5 adapter ---

! PSS/E 35.5 conventional generator coordinated-call adapter.
! Free-form Fortran: compile this file as .f90, NOT fixed-form .for.
! Requires the ORIGINAL PSS/E 35.5 COMON4.INS and libraries.
! IC=1, IT=1; NI=2; NC=11; NS=2; NV=17. New DYR layout!
! No converter or controller. No extended-term MSTR/MRUN support.
! Not yet compiled with the proprietary PSS/E SDK.
subroutine WTPMSG50(MC, ISLOT)
  use wt_pmsg50_body, only: wp_dp=>dp, wp_params=>body_parameters, &
       wp_eval=>evaluate_body, wp_init=>initialize_surface_machine
  use pdf_aero50_reference, only: fixed_wind, reference_gear
  use, intrinsic :: ieee_arithmetic, only: ieee_is_finite
  include 'COMON4.INS'
  integer MC, ISLOT
  integer wp_j,wp_k,wp_l,wp_m,wp_ib,wp_i,wp_err
  logical wp_network,wp_ok
  type(wp_params) wp_p
  real(wp_dp) wp_x(2),wp_dx(2),wp_diag(5)
  real(wp_dp) wp_y(12),wp_vb,wp_f,wp_units,wp_omref
  real(wp_dp) wp_p0,wp_q0,wp_ibase,wp_mb,wp_sb,wp_omegabase
  complex(wp_dp) wp_v,wp_vs,wp_z,wp_iout,wp_norton,wp_delta
  character(len=48) wp_names(11)
  data wp_names /'Rs ohm','Ld H','Lq H','psi_f Wb', &
       'J generator-referred kg*m2','B N*m/(rad/s)', &
       'Machine-side line-line base kV','Reference electrical frequency Hz', &
       'Initial output P MW total','Initial output Q Mvar total', &
       'Equivalent capacity factor (not unit count)'/
!DEC$ ATTRIBUTES DLLEXPORT :: WTPMSG50, TTPMSG50

  wp_network=.false.
  goto 100
entry TTPMSG50(MC, ISLOT)
  wp_network=.true.
100 continue
  ! POM 27.5: ISLOT is undefined during MODE 8.
  if (.not.wp_network .and. MODE==8) then
    do wp_i=1,11
      CON_DSCRPT(wp_i)=wp_names(wp_i)
    enddo
    ICON_DSCRPT(1)='PMSG pole pairs'
    ICON_DSCRPT(2)='PDF aerodynamic curve: 1=turbine 1, 2=turbine 2'
    return
  endif
  wp_ib=NUMTRM(MC)
  if (wp_ib<=0) return
  wp_j=STRTIN(1,ISLOT)
  wp_k=STRTIN(2,ISLOT)
  wp_l=STRTIN(3,ISLOT)
  wp_m=STRTIN(4,ISLOT)
  if (min(wp_j,wp_k,wp_l,wp_m)<=0) return

  if(wp_network) then
    if(MODE/=3) return
  endif
  if (.not.wp_network .and. MODE==4) then
    NINTEG=max(NINTEG,wp_k+1)
    return
  endif
  if (.not.wp_network .and. MODE==6) then
    write(IPRT,'(I8,A,A,A)') NUMBUS(wp_ib), &
      " 'USRMDL' '",trim(MACHID(MC)),"' 'WTPMSG50'"
    write(IPRT,'(6(I6,1X))') 1,1,2,11,2,17
    write(IPRT,'(2(I8,1X))') (ICON(wp_m+wp_i),wp_i=0,1)
    write(IPRT,'(4(ES19.10,1X))') &
      (CON(wp_j+wp_i),wp_i=0,10)
    write(IPRT,'(A)') '/'
    return
  endif
  if (.not.wp_network.and.MODE==1) VAR(wp_l+12)=0.
  call wp_read_inputs(wp_ok)
  if (.not.wp_ok) then
    if(nint(VAR(wp_l+16))/=101.or.MODE==1.or.MODE==7) call wp_report(101)
    VAR(wp_l+16)=101.
    VAR(wp_l+12)=0.
    DSTATE(wp_k)=0.
    DSTATE(wp_k+1)=0.
    return
  endif
  if (.not.wp_network .and. (MODE==5.or.MODE==7)) then
    write(IPRT,'(A,I8,A,A)') 'WTPMSG50 bus ',NUMBUS(wp_ib), &
      ' machine ',trim(MACHID(MC))
    write(IPRT,'(A,2I8)') 'ICON pole_pairs,curve: ', &
      ICON(wp_m),ICON(wp_m+1)
    write(IPRT,'(4(ES19.10,1X))') &
      (CON(wp_j+wp_i),wp_i=0,10)
    return
  endif
  if (MIDTRM) then
    if (.not.wp_network) call BADMID(MC,wp_ib,'WTPMSG50')
    return
  endif
  if (.not.wp_network.and.MODE==1) then
    ! Reset status each initialization; do not retain hidden SAVE states.
    VAR(wp_l+12)=0.
    VAR(wp_l+13)=real(fixed_wind)
    VAR(wp_l+14)=0.
    VAR(wp_l+15)=0.
    VAR(wp_l+16)=0.
    call wp_init(wp_p,wp_v,wp_p0/wp_units,wp_q0/wp_units, &
      wp_omref,wp_x,wp_err,wp_diag)
    write(LPDEV,'(A,I8,A,5(ES18.9,1X))') 'WTPMSG50 init bus ',NUMBUS(wp_ib), &
      ' emfErr[V], PErr[W], QErr[var], TErr[Nm], PQtolerance[VA]: ',wp_diag
    if (wp_err/=0) then
      STATE(wp_k)=real(wp_omref/wp_p%pole_pairs)
      STATE(wp_k+1)=0.
      STORE(wp_k)=STATE(wp_k)
      STORE(wp_k+1)=STATE(wp_k+1)
      DSTATE(wp_k)=0.
      DSTATE(wp_k+1)=0.
      VAR(wp_l+16)=real(wp_err)
      call wp_report(wp_err)
      return
    endif
    STATE(wp_k)=real(wp_x(1))
    STATE(wp_k+1)=real(wp_x(2))
    STORE(wp_k)=STATE(wp_k)
    STORE(wp_k+1)=STATE(wp_k+1)
    VAR(wp_l+12)=1.
  endif
  ! Failed initialization: leave converted network baseline unchanged.
  ! Status channel must be inspected; this is NOT a valid simulation.
  if (VAR(wp_l+12)<0.5) return
  wp_x=[real(STATE(wp_k),wp_dp),real(STATE(wp_k+1),wp_dp)]
  ! Wind is a compile-time physical input; VAR(L+13) is OUTPUT ONLY.
  ! Changing this VAR cannot impose a wind disturbance.
  VAR(wp_l+13)=real(fixed_wind)
  call wp_eval(wp_p,wp_x,wp_v,wp_omref,wp_dx,wp_y,wp_err)
  if(wp_err/=0) then
    if(nint(VAR(wp_l+16))/=wp_err) call wp_report(wp_err)
    VAR(wp_l+16)=real(wp_err)
    VAR(wp_l+12)=0.
    DSTATE(wp_k)=0.
    DSTATE(wp_k+1)=0.
    return
  endif
  VAR(wp_l:wp_l+11)=real(wp_y)
  ! Real physical terminal injection, transformed back from rotor dq.
  wp_ibase=sqrt(2._wp_dp/3._wp_dp)*wp_sb*1.e6_wp_dp / &
    (wp_vb*1.e3_wp_dp)
  wp_iout=-cmplx(wp_y(1),wp_y(2),wp_dp)* &
    cmplx(cos(wp_x(2)),sin(wp_x(2)),wp_dp)*wp_units/wp_ibase
  ! CONG adds source admittance to Ybus and a baseline ISORCE.
  ! With XTRAN=0, Norton compensation cancels that source admittance.
  wp_norton=wp_iout+wp_vs/wp_z
  if(wp_network) then
    ! SITER already inserts ISORCE. Add ONLY the difference.
    ! Logical IFLAG=.TRUE. means post-convergence housekeeping.
    if(.not.IFLAG) then
      wp_delta=wp_norton-cmplx(ISORCE(MC),kind=wp_dp)
      CURNT(wp_ib)=CURNT(wp_ib)+cmplx(real(wp_delta),aimag(wp_delta))
    endif
  else
    if(MODE==1.or.MODE==2) then
      DSTATE(wp_k)=real(wp_dx(1))
      DSTATE(wp_k+1)=real(wp_dx(2))
    endif
  endif
  PELEC(MC)=real(wp_units*wp_y(4)/(wp_sb*1.e6_wp_dp))
  QELEC(MC)=real(wp_units*wp_y(11)/(wp_sb*1.e6_wp_dp))
  ETERM(MC)=abs(VOLT(wp_ib))
  wp_omegabase=wp_omref/wp_p%pole_pairs
  SPEED(MC)=real(wp_x(1)/wp_omegabase-1._wp_dp)
  ANGLE(MC)=real(wp_x(2)*180._wp_dp/acos(-1._wp_dp))
  PMECH(MC)=real(wp_units*wp_y(9)/(wp_mb*1.e6_wp_dp))
  VAR(wp_l+14)=real(wp_units*wp_y(4)*1.e-6_wp_dp)
  VAR(wp_l+15)=real(wp_units*wp_y(11)*1.e-6_wp_dp)
  return
contains
  subroutine wp_read_inputs(ok)
    logical, intent(out) :: ok
    ok=.false.
    if(ICON(wp_m)<=0) return
    if(ICON(wp_m+1)/=1.and.ICON(wp_m+1)/=2) return
    wp_p%aero_id=ICON(wp_m+1)
    if(.not.all(ieee_is_finite(CON(wp_j:wp_j+10)))) return
    wp_p%rs=CON(wp_j); wp_p%ld=CON(wp_j+1); wp_p%lq=CON(wp_j+2)
    wp_p%psi_f=CON(wp_j+3); wp_p%inertia=CON(wp_j+4)
    wp_p%damping=CON(wp_j+5); wp_p%pole_pairs=ICON(wp_m)
    wp_vb=CON(wp_j+6); wp_f=CON(wp_j+7)
    wp_p0=real(CON(wp_j+8),wp_dp)*1.e6_wp_dp
    wp_q0=real(CON(wp_j+9),wp_dp)*1.e6_wp_dp
    wp_units=CON(wp_j+10); wp_mb=MBASE(MC); wp_sb=SBASE
    if(wp_vb<=0.or.wp_f<=0.or.wp_mb<=0.or.wp_sb<=0.or.wp_units<=0) return
    if(abs(BASFRQ-wp_f)>1.e-6_wp_dp.or.abs(wp_f-50._wp_dp)>1.e-6_wp_dp) return
    if(wp_p%rs<0.or.wp_p%ld<=0.or.wp_p%lq<=0.or.wp_p%psi_f<=0) return
    if(wp_p%inertia<=0.or.wp_p%damping<0) return
    if(abs(XTRAN(MC))>1.e-8.or.abs(GENTAP(MC)-1.)>1.e-6) return
    wp_z=cmplx(ZSORCE(MC),kind=wp_dp)*(wp_sb/wp_mb)
    if(abs(wp_z)<1.e-10_wp_dp) return
    wp_omref=2._wp_dp*acos(-1._wp_dp)*wp_f
    ! The synchronous reference uses the fixed island nominal frequency.
    ! Machine-side base voltage implements an ideal constant-ratio transformer.
    wp_vs=cmplx(VOLT(wp_ib),kind=wp_dp)
    wp_v=wp_vs*sqrt(2._wp_dp/3._wp_dp)*wp_vb*1.e3_wp_dp
    ok=.true.
  end subroutine
  subroutine wp_report(code)
    integer, intent(in) :: code
    write(LPDEV,'(A,I8,A,A,A,I5)') 'WTPMSG50 bus ',NUMBUS(wp_ib), &
       ' machine ',trim(MACHID(MC)),' error ',code
  end subroutine
end subroutine WTPMSG50
