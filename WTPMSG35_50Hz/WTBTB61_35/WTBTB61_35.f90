! WTBTB61, PSS/E 35.5 x64. See README.md for new controls and offsets.
!  数据结构：IC=1 IT=1 NI=7 NC=46 NS=11 NV=55
!    ICON: M   = 极对数 pole_pairs
!          M+1 = 机侧工况 rect_mode（1=可控整流 2=不控整流）
!          M+2 = 气动-电气耦合 coupling（0=关 1=开）
!          M+3 = 能量分布层次2 高度寻优 opt_z（0=固定高度 1=升降寻优）
!          M+4 = 额定功率限幅 pitch_mode（0=关 1=等效变桨）
!          M+5 = 层次3 湍流 turb_mode（0=关 1=确定性谐波叠加）
!    CON : J   = Rs(ohm)     J+1 = Ld(H)       J+2 = Lq(H)
!          J+3 = psi_f(Wb)   J+4 = J(kg*m2)    J+5 = B(N*m/(rad/s))
!          J+6 = rho0(kg/m3, 海平面密度) J+7 = R_eff(m) J+8 = v_ref(m/s, 参考高度风速)
!          J+9 = C_dc(F)     J+10= V_dc_ref(V) J+11= R_chop(ohm)
!          J+12= V_chop_on(V) J+13= V_chop_off(V)
!          J+14= Kp_vdc(W/V) J+15= Ki_vdc(W/(V*s))
!          J+16= Q_ref(var)  J+17= V_lvrt(pu)  J+18= K_lvrt(var/pu)
!          J+19= P_lvrt_max(W) J+20= I_max(pu)
!          J+21= Kp_w(A/(rad/s)) J+22= Ki_w(A/(rad/s^2))
!          J+23= T_i(s, 电流内环滞后)
!          J+24= alpha(不控整流) J+25= beta(不控整流)
!          J+26= a1(耦合)  J+27= a2(耦合)  J+28= b0(耦合)  J+29= k_veff(1/度)
!          J+30= z_ref(m, 风廓线参考高度) J+31= z_op(m, 运行高度)
!          J+32= shear(风切变指数 alpha) J+33= k_rho(kg/m3/m, 密度递减率)
!          J+34= tau_z(s, 垂直惯性) J+35= z_min(m) J+36= z_max(m)
!          J+37= P_rated(W)  J+38= omega_rated(rad/s)
!          J+39= i_ref(湍流强度) J+40= turb_f_min(Hz) J+41= turb_f_max(Hz)
!    STATE: K..K+8 are increments from VAR L+44..52. Physical speed and Vdc: L+53,+54.
!           K   = omega_m(rad/s)  K+1 = V_dc(V)  K+2 = x_pi(V*s)
!           K+3 = x_w(rad, 转速环积分)  K+4 = theta(deg)  K+5 = theta_dot(deg/s)
!           K+6 = iq(A, 电流内环滞后状态)  K+7 = z(m, 运行高度)
!           K+8 = t(s, 仿真时钟)
!    VAR : L..L+24 = id,iq,Te,Pe,P_copper,T_drive,lambda,P_aero,
!                    P_gsc,Q_gsc,P_chopper,f_e,residual,valid,V_pcc,
!                    P_MW,Q_Mvar,err_code,omega_ref,id_ref,iq_ref,Idc,theta,v_eff,CT
!          L+25..L+29 = rho,v_geo,z,z_star,wpd（能量分布）
!          L+30..L+31 = k_pitch,P_aero_raw（额定限幅）
!          L+32..L+33 = v_turb,I_z（层次3 湍流）
!
!  编译：本文件 + wt_btb_core.f90，用 PSS/E 35.5 的 COMON4.INS 与库链接
!        （PSSENG/PTIUTILS/CRUTCH/DSMDL/DSTBL）。自由格式 .f90。
!        模型名 WTBTB61，T-entry 名 TTBTB61（coordinated call，IT=1）。
!==============================================================================
subroutine WTBTB61(MC, ISLOT)
  use wt_btb_core, only: wp_dp => dp, wp_params => btb_params, &
       wp_valid => btb_valid, wp_eval => btb_eval, wp_init => btb_init
  use, intrinsic :: ieee_arithmetic, only: ieee_is_finite
  include 'COMON4.INS'
  external :: BADMID
  integer MC, ISLOT
  integer wp_j, wp_k, wp_l, wp_m, wp_ib, wp_i, wp_err
  logical wp_network, wp_ok, forming
  real(wp_dp) :: scale, freq, raw, demand, pactual, qactual, emag, base_w, iqcmd, edot
  complex(wp_dp) :: e0, sout
  type(wp_params) wp_p
  real(wp_dp) wp_x(9), wp_dx(9), wp_diag(4)
  real(wp_dp) wp_y(34), wp_vpcc
  real(wp_dp) wp_mb, wp_sb
  real(wp_dp) wp_vmag, wp_veff, wp_theta
  real(wp_dp) wp_imax_sb
  complex(wp_dp) wp_v, wp_iout, wp_z, wp_norton, wp_delta
  character(len=48) wp_names(46)
  data wp_names / &
       'Rs (ohm) stator resistance', 'Ld (H) d-axis inductance', &
       'Lq (H) q-axis inductance', 'psi_f (Wb) PM flux linkage', &
       'J (kg*m2) generator inertia', 'B (N*m/(rad/s)) damping', &
       'rho0 (kg/m3) sea-level density', 'R_eff (m) equiv radius R/G', &
       'v_ref (m/s) wind speed at z_ref', 'C_dc (F) DC capacitance', &
       'V_dc_ref (V) DC voltage ref', 'R_chop (ohm) chopper resistance', &
       'V_chop_on (V) chopper on', 'V_chop_off (V) chopper off', &
       'Kp_vdc (W/V) DC voltage P-gain', 'Ki_vdc (W/(V*s)) DC voltage I-gain', &
       'Q_ref (var) grid reactive ref', 'V_lvrt (pu) LVRT threshold', &
       'K_lvrt (var/pu) LVRT reactive gain', 'P_lvrt_max (W) LVRT active limit', &
       'I_max (pu) converter current limit', 'Kp_w (A/(rad/s)) speed loop P', &
       'Ki_w (A/(rad/s^2)) speed loop I', 'T_i (s) current loop lag', &
       'alpha diode rect voltage coeff', 'beta diode rect torque coeff', &
       'a1 pitch 2nd-order damping', &
       'a2 pitch 2nd-order stiffness', 'b0 pitch wind excitation', &
       'k_veff (1/deg) equiv wind gain', &
       'z_ref (m) wind shear ref height', &
       'z_op (m) operating altitude', &
       'shear wind shear exponent alpha', &
       'k_rho (kg/m3/m) density lapse rate', &
       'tau_z (s) altitude motion inertia', &
       'z_min (m) altitude lower bound', &
       'z_max (m) altitude upper bound', &
       'P_rated (W) rated power', &
       'omega_rated (rad/s) rated speed', &
       'i_ref turbulence intensity at z_ref', &
       'turb_f_min (Hz) turbulence low freq', &
       'turb_f_max (Hz) turbulence high freq', &
       'P0 MW','P-f Hz per rated pu','Q-V pu per rated pu','E filter s'/
!DEC$ ATTRIBUTES DLLEXPORT :: WTBTB61, TTBTB61

  wp_network = .false.
  goto 100
entry TTBTB61(MC, ISLOT)
  wp_network = .true.
100 continue
  ! POM 27.5：MODE 8 时 ISLOT 未定义
  if (.not. wp_network .and. MODE == 8) then
    do wp_i = 1, 46
      CON_DSCRPT(wp_i) = wp_names(wp_i)
    enddo
    ICON_DSCRPT(1) = 'PMSG pole pairs'
    ICON_DSCRPT(2) = 'rect mode: 1=ctrl 2=diode'
    ICON_DSCRPT(3) = 'aero-elec coupling: 0/1'
    ICON_DSCRPT(4) = 'altitude optimization: 0=fixed 1=opt'
    ICON_DSCRPT(5) = 'rated power limit: 0=off 1=pitch-eq'
    ICON_DSCRPT(7) = '0=grid following, 1=grid forming'
    ICON_DSCRPT(6) = 'turbulence: 0=off 1=harmonic'
    return
  endif
  wp_ib = NUMTRM(MC)
  if (wp_ib <= 0) return
  wp_j = STRTIN(1, ISLOT)
  wp_k = STRTIN(2, ISLOT)
  wp_l = STRTIN(3, ISLOT)
  wp_m = STRTIN(4, ISLOT)
  if (min(wp_j, wp_k, wp_l, wp_m) <= 0) return

  forming = ICON(wp_m+6)==1
  wp_sb = SBASE
  wp_mb = MBASE(MC)
  base_w = wp_sb * 1.e6_wp_dp
  wp_v = cmplx(VOLT(wp_ib),kind=wp_dp)
  if (wp_mb<=0 .or. wp_sb<=0) return
  wp_z = cmplx(ZSORCE(MC),kind=wp_dp)*(wp_sb/wp_mb)
  if (wp_network) then
    if (MODE /= 3 .or. VAR(wp_l+13)<0.5) return
    call terminal_current()
    wp_norton = wp_iout + wp_v/wp_z
    if (.not. IFLAG) then
      wp_delta = wp_norton - cmplx(ISORCE(MC), kind=wp_dp)
      CURNT(wp_ib) = CURNT(wp_ib) + cmplx(real(wp_delta), aimag(wp_delta))
    endif
    return
  endif

  ! ============ 主模型 ============
  if (MODE == 4) then
    NINTEG = max(NINTEG, wp_k + 10)
    return
  endif
  if (MODE == 6) then
    write(IPRT, '(I8,A,A,A)') NUMBUS(wp_ib), &
      " 'USRMDL' '", trim(MACHID(MC)), "' 'WTBTB61'"
    write(IPRT, '(6(I6,1X))') 1, 1, 7, 46, 11, 55
    write(IPRT, '(7(I8,1X))') (ICON(wp_m + wp_i), wp_i = 0, 6)
    write(IPRT, '(5(ES19.10,1X))') (CON(wp_j + wp_i), wp_i = 0, 4)
    write(IPRT, '(5(ES19.10,1X))') (CON(wp_j + wp_i), wp_i = 5, 9)
    write(IPRT, '(5(ES19.10,1X))') (CON(wp_j + wp_i), wp_i = 10, 14)
    write(IPRT, '(5(ES19.10,1X))') (CON(wp_j + wp_i), wp_i = 15, 19)
    write(IPRT, '(5(ES19.10,1X))') (CON(wp_j + wp_i), wp_i = 20, 24)
    write(IPRT, '(5(ES19.10,1X))') (CON(wp_j + wp_i), wp_i = 25, 29)
    write(IPRT, '(5(ES19.10,1X))') (CON(wp_j + wp_i), wp_i = 30, 34)
    write(IPRT, '(5(ES19.10,1X))') (CON(wp_j + wp_i), wp_i = 35, 39)
    write(IPRT, '(5(ES19.10,1X))') (CON(wp_j + wp_i), wp_i = 40, 44)
    write(IPRT, '(ES19.10,A)') CON(wp_j+45), ' /'
    return
  endif
  if (MODE == 1) VAR(wp_l + 13) = 0.
  call wp_read_inputs(wp_ok)
  if (.not. wp_ok) then
    if (nint(VAR(wp_l + 17)) /= 101 .or. MODE == 1 .or. MODE == 7) call wp_report(101)
    VAR(wp_l + 17) = 101.
    VAR(wp_l + 13) = 0.
    DSTATE(wp_k) = 0.
    DSTATE(wp_k + 1) = 0.
    DSTATE(wp_k + 2) = 0.
    DSTATE(wp_k + 3) = 0.
    DSTATE(wp_k + 4) = 0.
    DSTATE(wp_k + 5) = 0.
    DSTATE(wp_k + 6) = 0.
    DSTATE(wp_k + 7) = 0.
    DSTATE(wp_k + 8:wp_k + 10) = 0.
    return
  endif
  if (MODE == 5 .or. MODE == 7) then
    write(IPRT, '(A,I8,A,A)') 'WTBTB61 bus ', NUMBUS(wp_ib), &
      ' machine ', trim(MACHID(MC))
    write(IPRT, '(A,6I8)') 'ICON pole_pairs,rect_mode,coupling,opt_z,pitch_mode,turb_mode: ', &
      ICON(wp_m), ICON(wp_m + 1), ICON(wp_m + 2), ICON(wp_m + 3), ICON(wp_m + 4), ICON(wp_m + 5)
    write(IPRT, '(5(ES19.10,1X))') (CON(wp_j + wp_i), wp_i = 0, 45)
    return
  endif
  if (MIDTRM) then
    call BADMID(MC, wp_ib, 'WTBTB61')
    return
  endif
  if (MODE == 1) then
    ! 每次初始化重置状态，不保留隐藏 SAVE 状态
    VAR(wp_l + 13) = 0.
    VAR(wp_l + 14) = 0.
    VAR(wp_l + 15) = 0.
    VAR(wp_l + 16) = 0.
    VAR(wp_l + 17) = 0.
    wp_vpcc = real(abs(VOLT(wp_ib)), wp_dp)
    call wp_init(wp_p, wp_vpcc, wp_x, wp_diag, wp_err)
    write(LPDEV, '(A,I8,A,4(ES18.9,1X))') 'WTBTB61 init bus ', NUMBUS(wp_ib), &
      ' TErr[Nm], Pe[MW], om_m[rad/s], T_drive[Nm]: ', wp_diag
    if (wp_err /= 0) then
      STATE(wp_k) = 0.
      STATE(wp_k + 1) = real(wp_p%vdc_ref)
      STATE(wp_k + 2) = 0.
      STATE(wp_k + 3) = 0.
      STATE(wp_k + 4) = 0.
      STATE(wp_k + 5) = 0.
      STATE(wp_k + 6) = 0.
      STATE(wp_k + 7) = real(wp_p%z_op)
      STATE(wp_k + 8) = 0.
      STORE(wp_k) = STATE(wp_k)
      STORE(wp_k + 1) = STATE(wp_k + 1)
      STORE(wp_k + 2) = STATE(wp_k + 2)
      STORE(wp_k + 3) = STATE(wp_k + 3)
      STORE(wp_k + 4) = STATE(wp_k + 4)
      STORE(wp_k + 5) = STATE(wp_k + 5)
      STORE(wp_k + 6) = STATE(wp_k + 6)
      STORE(wp_k + 7) = STATE(wp_k + 7)
      STORE(wp_k + 8) = STATE(wp_k + 8)
      DSTATE(wp_k) = 0.
      DSTATE(wp_k + 1) = 0.
      DSTATE(wp_k + 2) = 0.
      DSTATE(wp_k + 3) = 0.
      DSTATE(wp_k + 4) = 0.
      DSTATE(wp_k + 5) = 0.
      DSTATE(wp_k + 6) = 0.
      DSTATE(wp_k + 7) = 0.
      DSTATE(wp_k + 8:wp_k + 10) = 0.
      VAR(wp_l + 17) = real(wp_err)
      call wp_report(wp_err)
      return
    endif
    ! PSS/E integrates single-precision STATE. Use deviations so small
    ! derivatives survive 0.05-0.1 ms steps at ~2000 V and ~693 rad/s.
    VAR(wp_l+44:wp_l+52)=real(wp_x)
    STATE(wp_k:wp_k+8)=0.
    STORE(wp_k:wp_k+8)=0.
    ! E = V + Z*conj(S/V) starts the independent oscillator in synchronism.
    sout=cmplx(CON(wp_j+42)*1.e6_wp_dp,wp_p%q_ref,kind=wp_dp)/base_w
    if (abs(wp_v)<0.1 .or. abs(wp_diag(2)-CON(wp_j+42))>1.e-5) then
      VAR(wp_l+17)=102.
      call wp_report(102)
      return
    endif
    e0=wp_v+wp_z*conjg(sout/wp_v)
    VAR(wp_l+37)=real(abs(e0))
    STATE(wp_k+9)=real(atan2(aimag(e0),real(e0)))
    STATE(wp_k+10)=0.
    STORE(wp_k+9:wp_k+10)=STATE(wp_k+9:wp_k+10)
    VAR(wp_l + 13) = 1.
  endif
  ! 初始化失败：保持转换后网络基线不变
  if (VAR(wp_l + 13) < 0.5) return
  wp_x=real(VAR(wp_l+44:wp_l+52),wp_dp)+real(STATE(wp_k:wp_k+8),wp_dp)
  VAR(wp_l+53:wp_l+54)=real(wp_x(1:2))
  wp_vpcc = real(abs(VOLT(wp_ib)), wp_dp)
  VAR(wp_l + 14) = real(wp_vpcc)
  call wp_eval(wp_p, wp_x, wp_vpcc, wp_dx, wp_y, wp_err)
  ! Outside the calibrated running region: do not extrapolate a stopped rotor.
  if (forming .and. wp_x(1)<0.6_wp_dp*VAR(wp_l+44)) wp_err=103
  if (.not.all(ieee_is_finite(STATE(wp_k:wp_k+10)))) wp_err=104
  if (wp_err /= 0) then
    if (nint(VAR(wp_l + 17)) /= wp_err) call wp_report(wp_err)
    VAR(wp_l + 17) = real(wp_err)
    VAR(wp_l + 13) = 0.
    DSTATE(wp_k) = 0.
    DSTATE(wp_k + 1) = 0.
    DSTATE(wp_k + 2) = 0.
    DSTATE(wp_k + 3) = 0.
    DSTATE(wp_k + 4) = 0.
    DSTATE(wp_k + 5) = 0.
    DSTATE(wp_k + 6) = 0.
    DSTATE(wp_k + 7) = 0.
    DSTATE(wp_k + 8:wp_k + 10) = 0.
    return
  endif
  ! Commands are NOT the terminal powers. Both network and dynamics use
  ! the same bounded current law evaluated at their current bus phasor.
  VAR(wp_l+34:wp_l+35)=real(wp_y(9:10))
  call terminal_current()
  sout=wp_v*conjg(wp_iout)*base_w
  pactual=real(sout)
  qactual=aimag(sout)
  wp_y(9:10)=[pactual,qactual]
  wp_dx(2)=(wp_y(4)-pactual-wp_y(11))/(wp_p%c_dc*wp_x(2))
  freq=0; edot=0
  raw=wp_p%ki_vdc*wp_x(3)
  if (forming) then
    ! Island mode. Angle in synchronous coordinates. No algebraic PCC angle tracking.
    freq=CON(wp_j+43)*(CON(wp_j+42)*1.e6_wp_dp-pactual)/wp_p%p_rated
    emag=VAR(wp_l+37)+CON(wp_j+44)*(wp_p%q_ref-qactual)/wp_p%p_rated
    edot=(max(0.8_wp_dp,min(1.15_wp_dp,emag))-VAR(wp_l+37)-STATE(wp_k+10))/CON(wp_j+45)
    ! MSC sets DC energy via generator torque, with rotor kinetic buffering.
    ! x3 integrates (Vref - Vdc). Do not simultaneously impose MPPT speed.
    raw=raw-wp_p%kp_vdc*(wp_x(2)-wp_p%vdc_ref)
    demand=max(0._wp_dp,min(wp_p%p_rated,raw))
    iqcmd=(demand+wp_y(5))/max(1._wp_dp,1.5_wp_dp*wp_p%pole_pairs*wp_p%psi_f*wp_x(1))
    wp_dx(7)=(iqcmd-wp_x(7))/wp_p%t_i
    wp_dx(4)=0
    wp_y(21)=iqcmd
    wp_dx(3)=wp_p%vdc_ref-wp_x(2)
    if ((raw-demand)*wp_dx(3)>0) wp_dx(3)=0
    ! GFM has no P/Q order at the bridge. Report unlimited branch powers.
    VAR(wp_l+34:wp_l+35)=real([pactual,qactual]/max(scale,1.e-12_wp_dp))
  else
    raw=raw+wp_p%kp_vdc*(wp_x(2)-wp_p%vdc_ref)
    demand=wp_y(4)
    if ((scale<0.999999_wp_dp .or. wp_vpcc<wp_p%v_lvrt) .and. &
        (raw-pactual)*wp_dx(3)>0) wp_dx(3)=0
  endif
  VAR(wp_l+36)=real(scale)
  VAR(wp_l+38)=real(freq)
  VAR(wp_l+39)=real(demand)
  VAR(wp_l+40)=real(wp_y(4)-pactual-wp_y(11)-wp_p%c_dc*wp_x(2)*wp_dx(2))
  VAR(wp_l+41)=real(abs(wp_iout)*wp_sb/wp_mb)
  VAR(wp_l+42)=real(raw)
  VAR(wp_l+43)=real(wp_p%q_ref)
  if (MODE==1 .or. MODE==2) then
    DSTATE(wp_k+9)=real(6.283185307179586_wp_dp*freq)
    DSTATE(wp_k+10)=real(edot)
  endif
  ! 写 VAR 输出（y(1..13) 物理量，y(19..25) 控制/耦合量，y(26..30) 能量分布）
  VAR(wp_l:wp_l + 12) = real(wp_y(1:13))
  VAR(wp_l + 18) = real(wp_y(19))
  VAR(wp_l + 19) = real(wp_y(20))
  VAR(wp_l + 20) = real(wp_y(21))
  VAR(wp_l + 21) = real(wp_y(22))
  VAR(wp_l + 22) = real(wp_y(23))
  VAR(wp_l + 23) = real(wp_y(24))
  VAR(wp_l + 24) = real(wp_y(25))
  VAR(wp_l + 25) = real(wp_y(26))
  VAR(wp_l + 26) = real(wp_y(27))
  VAR(wp_l + 27) = real(wp_y(28))
  VAR(wp_l + 28) = real(wp_y(29))
  VAR(wp_l + 29) = real(wp_y(30))
  VAR(wp_l + 30) = real(wp_y(31))
  VAR(wp_l + 31) = real(wp_y(32))
  VAR(wp_l + 32) = real(wp_y(33))
  VAR(wp_l + 33) = real(wp_y(34))
  if (MODE == 1 .or. MODE == 2) then
    DSTATE(wp_k) = real(wp_dx(1))
    DSTATE(wp_k + 1) = real(wp_dx(2))
    DSTATE(wp_k + 2) = real(wp_dx(3))
    DSTATE(wp_k + 3) = real(wp_dx(4))
    DSTATE(wp_k + 4) = real(wp_dx(5))
    DSTATE(wp_k + 5) = real(wp_dx(6))
    DSTATE(wp_k + 6) = real(wp_dx(7))
    DSTATE(wp_k + 7) = real(wp_dx(8))
    DSTATE(wp_k + 8) = real(wp_dx(9))
  endif
  ! 更新标准发电机数组（供 PSS/E 引擎与输出通道）
  PELEC(MC) = real(wp_y(9) / (wp_sb * 1.e6_wp_dp))
  QELEC(MC) = real(wp_y(10) / (wp_sb * 1.e6_wp_dp))
  ETERM(MC) = abs(VOLT(wp_ib))
  SPEED(MC) = real(freq/real(BASFRQ,wp_dp))
  ANGLE(MC) = STATE(wp_k+9)
  PMECH(MC) = real(wp_y(8) / (wp_mb * 1.e6_wp_dp))
  VAR(wp_l + 15) = real(wp_y(9) * 1.e-6_wp_dp)
  VAR(wp_l + 16) = real(wp_y(10) * 1.e-6_wp_dp)
  return
contains
  subroutine terminal_current()
    if (forming) then
      wp_theta=STATE(wp_k+9)
      wp_iout=((real(VAR(wp_l+37),wp_dp)+STATE(wp_k+10))*cmplx(cos(wp_theta),sin(wp_theta),kind=wp_dp)-wp_v)/wp_z
    else
      wp_vmag=abs(wp_v)
      wp_veff=max(wp_vmag,0.15_wp_dp)
      wp_iout=cmplx(VAR(wp_l+34),-VAR(wp_l+35),kind=wp_dp)*wp_v / &
           (base_w*wp_veff*max(wp_vmag,1.e-12_wp_dp))
    endif
    wp_imax_sb=CON(wp_j+20)*wp_mb/wp_sb
    scale=min(1._wp_dp,wp_imax_sb/max(abs(wp_iout),1.e-12_wp_dp))
    wp_iout=wp_iout*scale
  end subroutine

  subroutine wp_read_inputs(ok)
    logical, intent(out) :: ok
    ok = .false.
    wp_p%pole_pairs = ICON(wp_m)
    wp_p%rect_mode  = ICON(wp_m + 1)
    wp_p%coupling   = ICON(wp_m + 2)
    wp_p%opt_z      = ICON(wp_m + 3)
    wp_p%pitch_mode = ICON(wp_m + 4)
    wp_p%turb_mode  = ICON(wp_m + 5)
    if (wp_p%pole_pairs <= 0) return
    if (wp_p%rect_mode /= 1) return
    if (wp_p%coupling /= 0 .and. wp_p%coupling /= 1) return
    if (wp_p%opt_z /= 0 .and. wp_p%opt_z /= 1) return
    if (wp_p%pitch_mode /= 0 .and. wp_p%pitch_mode /= 1) return
    if (wp_p%turb_mode /= 0 .and. wp_p%turb_mode /= 1) return
    if (.not. all(ieee_is_finite(CON(wp_j:wp_j + 45)))) return
    wp_p%rs      = CON(wp_j)
    wp_p%ld      = CON(wp_j + 1)
    wp_p%lq      = CON(wp_j + 2)
    wp_p%psi_f   = CON(wp_j + 3)
    wp_p%inertia = CON(wp_j + 4)
    wp_p%damping = CON(wp_j + 5)
    wp_p%rho0    = CON(wp_j + 6)
    wp_p%r_eff   = CON(wp_j + 7)
    wp_p%v_ref   = CON(wp_j + 8)
    wp_p%c_dc    = CON(wp_j + 9)
    wp_p%vdc_ref = CON(wp_j + 10)
    wp_p%r_chop  = CON(wp_j + 11)
    wp_p%v_chop_on  = CON(wp_j + 12)
    wp_p%v_chop_off = CON(wp_j + 13)
    wp_p%kp_vdc  = CON(wp_j + 14)
    wp_p%ki_vdc  = CON(wp_j + 15)
    wp_p%q_ref   = CON(wp_j + 16)
    wp_p%v_lvrt  = CON(wp_j + 17)
    wp_p%k_lvrt  = CON(wp_j + 18)
    wp_p%p_lvrt_max = CON(wp_j + 19)
    wp_p%i_max      = CON(wp_j + 20)
    wp_p%kp_w    = CON(wp_j + 21)
    wp_p%ki_w    = CON(wp_j + 22)
    wp_p%t_i     = CON(wp_j + 23)
    wp_p%alpha   = CON(wp_j + 24)
    wp_p%beta    = CON(wp_j + 25)
    wp_p%a1      = CON(wp_j + 26)
    wp_p%a2      = CON(wp_j + 27)
    wp_p%b0      = CON(wp_j + 28)
    wp_p%k_veff  = CON(wp_j + 29)
    wp_p%z_ref   = CON(wp_j + 30)
    wp_p%z_op    = CON(wp_j + 31)
    wp_p%shear   = CON(wp_j + 32)
    wp_p%k_rho   = CON(wp_j + 33)
    wp_p%tau_z   = CON(wp_j + 34)
    wp_p%z_min   = CON(wp_j + 35)
    wp_p%z_max   = CON(wp_j + 36)
    wp_p%p_rated = CON(wp_j + 37)
    wp_p%omega_rated = CON(wp_j + 38)
    wp_p%i_ref      = CON(wp_j + 39)
    wp_p%turb_f_min = CON(wp_j + 40)
    wp_p%turb_f_max = CON(wp_j + 41)
    wp_mb = MBASE(MC)
    wp_sb = SBASE
    if (wp_mb <= 0 .or. wp_sb <= 0) return
    if (abs(wp_z)<1.e-8 .or. CON(wp_j+45)<=0) return
    if (wp_p%rect_mode/=1 .or. wp_p%ld/=wp_p%lq) return
    if (min(CON(wp_j+42),CON(wp_j+43),CON(wp_j+44))<0) return
    if (ICON(wp_m+6)<0 .or. ICON(wp_m+6)>1) return
    if (abs(BASFRQ-50._wp_dp)>1.e-5_wp_dp) return
    if (.not. wp_valid(wp_p)) return
    ok = .true.
  end subroutine
  subroutine wp_report(code)
    integer, intent(in) :: code
    write(LPDEV, '(A,I8,A,A,A,I5)') 'WTBTB61 bus ', NUMBUS(wp_ib), &
       ' machine ', trim(MACHID(MC)), ' error ', code
  end subroutine
end subroutine WTBTB61
