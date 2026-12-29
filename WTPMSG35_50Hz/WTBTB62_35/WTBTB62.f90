! PSS/E 35.5 generator model. 1 ICON, 34 CON, 34 STATE, 126 VAR.
subroutine WTBTB62(MC,ISLOT)
  use array62, only: dp62=>dp,nx62=>nx,nc62=>nc,ny62=>ny,trim62,dynamics62
  use, intrinsic :: ieee_arithmetic, only: ieee_is_finite
  include 'COMON4.INS'
  integer MC,ISLOT
  integer aj,ak,al,am,ab,ai
  logical callnet,aok,isolated
  real(dp62) ac(nc62),ax(nx62),adx(nx62),ay(ny62),abase,aratio,afac,amaxc,ahub
  real(dp62) aw0(12),ai0(12),aem,aph
  complex(dp62) av,az,ae,acur,asout,adif
  character(38),parameter:: desc(nc62)=[character(38):: &
    'P0 MW','Q0 Mvar','common gust fraction','lateral gust fraction', &
    'height m','wind shear exponent','lateral gradient','pitch bias deg','roll bias deg', &
    'rotor spacing m','exposure coefficient','tether km','loop R ohm/km','loop L H/km', &
    'air C F','ground C F','ground Vdc reference V','chopper R ohm','brake start V','brake full V', &
    'droop Hz/pu','Q-V slope','field lag s','DC Kp W/V','DC Ki W/V/s','iq lag s', &
    'attitude natural Hz','damping ratio','pitch gain deg','roll gain deg','pitch input deg', &
    'roll input deg','ground current limit pu','rotor iq limit A']
!DEC$ ATTRIBUTES DLLEXPORT :: WTBTB62, TTBTB62
  callnet=.false.
  goto 10
entry TTBTB62(MC,ISLOT)
  callnet=.true.
10 continue
  if(.not.callnet.and.MODE==8) then
    do ai=1,nc62
      CON_DSCRPT(ai)=desc(ai)
    enddo
    ICON_DSCRPT(1)='0: grid, 1: isolated DC control'
    return
  endif
  ab=NUMTRM(MC)
  if(ab<=0) return
  aj=STRTIN(1,ISLOT); ak=STRTIN(2,ISLOT); al=STRTIN(3,ISLOT); am=STRTIN(4,ISLOT)
  if(min(aj,ak,al,am)<=0) return
  if(callnet.and.MODE/=3) return
  if(MODE==4) then
    NINTEG=max(NINTEG,ak+nx62-1)
    return
  endif
  ac=real(CON(aj:aj+nc62-1),dp62)
  if(MODE==6) then
    write(IPRT,'(I8,A,A,A,I2)') NUMBUS(ab)," 'USRMDL' '",trim(MACHID(MC)),"' 'WTBTB62' 1 1 1 34 34 126 ",ICON(am)
    write(IPRT,'(5(ES19.10,1X))') ac(1:30)
    write(IPRT,'(4(ES19.10,1X),A)') ac(31:34),' /'
    return
  endif
  if(MODE==5.or.MODE==7) then
    write(IPRT,*) 'WTBTB62 ',NUMBUS(ab),ICON(am),ac
    return
  endif
  if(MODE<1.or.MODE>3) return
  isolated=ICON(am)==1
  if(MODE==1) then
    VAR(al:al+125)=0.
    STATE(ak:ak+nx62-1)=0.; STORE(ak:ak+nx62-1)=0.
  endif
  if(.not.all(ieee_is_finite(ac)).or.abs(BASFRQ-50.)>1.e-5.or.min(MBASE(MC),SBASE)<=0 &
    .or.abs(ZSORCE(MC))<1.e-6.or.abs(real(ZSORCE(MC)))>1.e-7.or.ICON(am)<0.or.ICON(am)>1 &
    .or.min(ac(1),ac(10),ac(14),minval(ac(15:19)),ac(21),ac(23),ac(26),ac(27),ac(33),ac(34))<=0 &
    .or.ac(5)<=2*ac(10).or.ac(12)*1000<ac(5).or.ac(13)<0.or.ac(20)<=ac(19).or.ac(19)<=ac(17)) then
    call bad62(101)
    return
  endif
  abase=real(SBASE,dp62)*1.e6_dp62
  aratio=real(SBASE,dp62)/MBASE(MC)
  av=cmplx(VOLT(ab),kind=dp62)
  az=cmplx(ZSORCE(MC),kind=dp62)*aratio
  if(MODE==1) then
    if(maxval(abs(ac([3,4,31,32])))>1.e-9.or.abs(av)<.1) then
      call bad62(102)
      return
    endif
    call trim62(ac,ahub,aw0,ai0,aok)
    if(.not.aok) then
      call bad62(103)
      return
    endif
    ae=av+az*conjg(cmplx(ac(1),ac(2),kind=dp62)*1.e6_dp62/abase/av)
    VAR(al+100:al+111)=real(aw0); VAR(al+112:al+123)=real(ai0)
    VAR(al+124)=real(abs(ae)); VAR(al+125)=real(ahub)
    STATE(ak+32)=real(atan2(aimag(ae),real(ae)))
    STORE(ak+32)=STATE(ak+32)
    VAR(al)=1.
  endif
  if(VAR(al)<.5) return
  ax=real(STATE(ak:ak+nx62-1),dp62)
  aem=VAR(al+124); aph=ax(33)
  acur=((aem+ax(34))*cmplx(cos(aph),sin(aph),kind=dp62)-av)/az
  amaxc=ac(33)/aratio
  afac=min(1._dp62,amaxc/max(1.e-14_dp62,abs(acur)))
  acur=afac*acur
  if(callnet) then
    if(.not.IFLAG) then
      adif=acur+av/az-cmplx(ISORCE(MC),kind=dp62)
      CURNT(ab)=CURNT(ab)+cmplx(real(adif),aimag(adif))
    endif
    return
  endif
  asout=av*conjg(acur)*abase
  aw0=VAR(al+100:al+111); ai0=VAR(al+112:al+123); ahub=VAR(al+125)
  call dynamics62(ac,isolated,ahub,aw0,ai0,ax,real(asout),aimag(asout),aem,afac,adx,ay,aok)
  if(.not.aok.or..not.all(ieee_is_finite(adx)).or..not.all(ieee_is_finite(ay))) then
    call bad62(104)
    return
  endif
  ay(1)=1;ay(99)=abs(acur)*aratio;ay(100)=abs(av)
  VAR(al:al+ny62-1)=real(ay)
  if(MODE<=2) DSTATE(ak:ak+nx62-1)=real(adx)
  PELEC(MC)=real(real(asout)/abase); QELEC(MC)=real(aimag(asout)/abase)
  ETERM(MC)=abs(VOLT(ab)); SPEED(MC)=real(ay(18)/BASFRQ)
  ANGLE(MC)=real(aph); PMECH(MC)=real(ay(10)/(1.e6_dp62*MBASE(MC)))
contains
  subroutine bad62(code)
    integer,intent(in)::code
    if(VAR(al+1)/=real(code)) write(LPDEV,*) 'WTBTB62 invalid ',NUMBUS(ab),code
    VAR(al)=0.; VAR(al+1)=real(code); DSTATE(ak:ak+nx62-1)=0.
  end subroutine
end subroutine
