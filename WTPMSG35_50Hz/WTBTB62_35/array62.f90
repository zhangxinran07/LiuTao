! SI units. Reuse the 61 torque table, scaled per 100 kW rotor.
module array62
  use wt_btb_core, only: dp,btb_ct
  implicit none
  integer, parameter :: nr=12, nx=34, nc=34, ny=100
  real(dp), parameter :: rad=acos(-1._dp)/180, rated=1.2e6_dp
  real(dp), parameter :: kt=1.5_dp*5*.2352_dp, rs=.02_dp, inertia=.1_dp
  real(dp), parameter :: tip=.15_dp, mppt=8.75_dp
contains
  ! Coordinates relative to the buoyant body, 4 columns x 3 rows.
  ! R = Ry(pitch) Rx(roll). Wind along world X. Project relative
  ! flow onto the shaft including the angular velocity at each hub.
  subroutine inflow(c,hub,pose,v,z)
    real(dp),intent(in):: c(nc),hub,pose(4)
    real(dp),intent(out):: v(nr),z(nr)
    real(dp) th,ph,yy,zz,yr,zr,axial
    integer n
    th=c(8)*rad+pose(1)
    ph=c(9)*rad+pose(3)
    do n=1,nr
      yy=(mod(n-1,4)-1.5_dp)*c(10)
      zz=((n-1)/4-1)*c(10)
      yr=cos(ph)*yy-sin(ph)*zz
      zr=sin(ph)*yy+cos(ph)*zz
      z(n)=c(5)+cos(th)*zr
      axial=hub*(1+c(3))*(max(z(n),1._dp)/c(5))**c(6)
      ! Lateral gradient and incidence-dependent exposure are assumptions.
      axial=axial*(1+(c(7)+c(4))*yr/(1.5_dp*c(10))+c(11)*sin(th)*zr/c(10))
      v(n)=max(0._dp,axial*cos(th)-pose(2)*zr)
    enddo
  end subroutine

  subroutine torques(z,v,w,td)
    real(dp),intent(in)::z(nr),v(nr),w(nr)
    real(dp),intent(out)::td(nr)
    real(dp) density
    integer n
    do n=1,nr
      density=max(.4_dp,1.225_dp-.0001194_dp*z(n))
      td(n)=min(1.e5_dp/max(1._dp,w(n)),.1_dp*density/1.225_dp* &
        btb_ct(w(n)*tip/max(.01_dp,v(n)))*v(n)**2)
    enddo
  end subroutine

  ! Solve the mechanical/electrical operating point, including cable I^2 R.
  subroutine trim62(c,hub,w0,i0,ok)
    real(dp),intent(in)::c(nc)
    real(dp),intent(out)::hub,w0(nr),i0(nr)
    logical,intent(out)::ok
    real(dp) lo,hi,td(nr),v(nr),z(nr),p0,target,net,zero(4)
    integer k
    zero=0; lo=3; hi=16
    p0=c(1)*1.e6_dp
    target=p0+c(12)*c(13)*(p0/c(17))**2
    do k=1,48
      hub=(lo+hi)*.5_dp
      call inflow(c,hub,zero,v,z)
      w0=min(785.398_dp,mppt*v/tip)
      call torques(z,v,w0,td)
      i0=td/kt
      net=sum(td*w0-1.5_dp*rs*i0**2)
      if(net<target) then
        lo=hub
      else
        hi=hub
      endif
    enddo
    ok=abs(net-target)<.01_dp.and.minval(w0)>100.and.maxval(i0)<c(34)
  end subroutine

  subroutine dynamics62(c,island,hub,w0,i0,x,pg,qg,em0,scale,dx,y,ok)
    real(dp),intent(in)::c(nc),hub,w0(nr),i0(nr),x(nx),pg,qg,em0,scale
    logical,intent(in)::island
    real(dp),intent(out)::dx(nx),y(ny)
    logical,intent(out)::ok
    real(dp) w(nr),iq(nr),v(nr),z(nr),td(nr),cmd(nr),pel(nr),cu(nr),pace(nr)
    real(dp) r,l,va,vg,il,p0,il0,va0,brake,pref,raw,err,df,wn,loss,trim,ref(nr)
    dx=0; y=0; ok=.false.
    r=c(12)*c(13); l=c(12)*c(14)
    p0=c(1)*1.e6_dp; il0=p0/c(17); va0=c(17)+il0*r
    va=va0+c(17)*x(29); vg=c(17)*(1+x(30)); il=il0+x(31)
    w=w0+x(1:12); iq=i0+x(13:24)
    if(min(va,vg)<.5_dp*c(17).or.minval(w)<30.or.maxval(w)>1000) return
    call inflow(c,hub,x(25:28),v,z)
    if(minval(z)<=0) return
    call torques(z,v,w,td)
    pace=td*w; cu=1.5_dp*rs*iq**2
    pel=kt*iq*w-cu
    ! High voltage averaged rectifier: id=0 within modulation headroom.
    if(any((rs*iq-5*w*.2352_dp)**2+(5*w*.0005_dp*iq)**2 > va**2/3)) return
    dx(1:12)=(td-kt*iq)/inertia
    ref=i0*(w/w0)**2
    pref=p0
    if(island) then
      ! Isolated GFM: rectifiers regulate airborne voltage by shared power trim.
      err=va0-va
      raw=c(24)*err+x(32)
      trim=max(-p0,min(rated-p0,raw))
      ref=ref+trim/(nr*kt*w)
      if((raw-trim)*err<=0.and..not.any((ref-min(c(34),max(0._dp,ref)))*err>0)) dx(32)=c(25)*err
    else
      ! Grid: ground converter controls DC energy by shifting P-f intercept.
      err=vg-c(17)
      raw=p0+c(24)*err+x(32)
      pref=max(0._dp,min(rated,raw))
      if((raw-pref)*err<=0.and.(scale>.999999_dp.or.(raw-pg)*err<=0)) dx(32)=c(25)*err
    endif
    cmd=max(0._dp,min(c(34),ref))
    dx(13:24)=(cmd-iq)/c(26)
    ! Pitch/roll perturbations about installed angles, rad and rad/s.
    wn=2*acos(-1._dp)*c(27)
    dx(25)=x(26)
    dx(26)=wn**2*(rad*(c(29)*((1+c(3))**2-1)+c(31))-x(25))-2*c(28)*wn*x(26)
    dx(27)=x(28)
    dx(28)=wn**2*(rad*(c(30)*c(4)+c(32))-x(27))-2*c(28)*wn*x(28)
    ! One DC link. Conductor loop R,L per km. C includes station capacitance.
    brake=vg**2/c(18)*min(1._dp,max(0._dp,(vg-c(19))/(c(20)-c(19))))
    dx(29)=(sum(pel)/va-il)/c(15)
    dx(30)=(il-(pg+brake)/vg)/c(16)
    ! Terminal voltage states are per-unit deviations on Vdc_ref.
    dx(29:30)=dx(29:30)/c(17)
    dx(31)=(va-vg-r*il)/l
    loss=r*il**2
    df=c(21)*(pref-pg)/rated
    ! Prevent grid-connected phase windup when current saturation blocks
    ! further power transfer. Allow angle motion that relieves saturation.
    if(.not.island.and.scale<.999999_dp.and.df*pg>0) df=0
    dx(33)=2*acos(-1._dp)*df
    dx(34)=(max(.8_dp,min(1.15_dp,em0+c(22)*(c(2)*1.e6_dp-qg)/rated))-em0-x(34))/c(23)
    y(3:26)=[pg/1.e6_dp,qg/1.e6_dp,va,vg,il,loss,brake,sum(pace),sum(cu),sum(pel), &
       c(8)+x(25)/rad,c(9)+x(27)/rad,minval(v),maxval(v),sum(v)/nr,df,pref,scale, &
       .5_dp*inertia*sum(w*w),.5_dp*c(15)*va**2+.5_dp*c(16)*vg**2+.5_dp*l*il**2, &
       hub,va*il,vg*il,maxval(iq)]
    y(27:38)=v; y(39:50)=w; y(51:62)=pel; y(63:74)=z; y(75:86)=iq; y(87:98)=pace
    ok=.true.
  end subroutine
end module
