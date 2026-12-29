! Teaching bench for 099efaf. Only rotor 06 is integrated. No PSS/E or network feedback.
program single62
  use array62
  implicit none
  integer, parameter :: n=6
  real(dp) c(nc),x(nx),y(ny),dx(nx),w0(nr),i0(nr),hub,z(nr),v(nr),td(nr),w(nr),pose(4)
  real(dp) rho,raw,vel,height,omega,iq,loss,em,err,limit,cmd
  integer i,j,k,m,unit,omega_loop
  real(dp), parameter :: speeds(5)=[8._dp,10._dp,12._dp,14._dp,16._dp]
  real(dp), parameter :: levels(3)=[500._dp,1000._dp,1500._dp]
  real(dp), parameter :: ratios(7)=[3.7819_dp,6.9996_dp,8.26_dp,8.75_dp,8.7765_dp,9.6049_dp,10.0131_dp]
  real(dp), parameter :: amps(4)=[0._dp,25._dp,50._dp,80._dp]
  real(dp), parameter :: rpmrad(3)=[400._dp,600._dp,750._dp]

  ! Base is level and laterally uniform. Rotor 06 is in the central row.
  c=[.7_dp,.23_dp,0._dp,0._dp,1500._dp,1._dp/7,0._dp,0._dp,0._dp,8._dp,.25_dp,1.7_dp, &
     .42_dp,.0024_dp,.0005_dp,.0005_dp,1.e4_dp,100._dp,10300._dp,11000._dp,1._dp,.02_dp, &
     .05_dp,320._dp,1000._dp,.005_dp,.32_dp,.55_dp,12._dp,20._dp,0._dp,0._dp,1.1_dp,120._dp]
  hub=10; x=0; w0=600; i0=0
  open(newunit=unit,file='electric.csv',status='replace',action='write')
  write(unit,'(a)') 'omega_rad_s,iq_A,Te_Nm,Pem_W,Pcu_W,Pe_W,error_W'
  do i=1,size(rpmrad)
    do j=1,size(amps)
      omega=rpmrad(i);iq=amps(j)
      w0=omega;i0=iq
      call calc(x,dx,y)
      em=1.5_dp*5*.2352_dp*iq*omega
      loss=1.5_dp*.02_dp*iq**2
      err=em-loss-y(50+n)
      if(abs(err)>1.e-6_dp) error stop 'electric'
      call row([omega,iq,em/omega,em,loss,y(50+n),err])
    enddo
  enddo
  close(unit)
  open(newunit=unit,file='current.csv',status='replace',action='write')
  write(unit,'(a)') 'reference_A,limited_A,t_ms,iq_A,exact_A,Pe_W'
  do i=1,2
    w0=600; cmd=merge(50._dp,130._dp,i==1); limit=min(cmd,120._dp)
    i0=cmd;x=0;x(n+nr)=40-cmd
    do k=0,500
      call calc(x,dx,y)
      iq=cmd+x(n+nr)
      err=limit+(40-limit)*exp(-k*.0001_dp/.005_dp)
      if(abs(iq-err)>.31_dp) error stop 'current'
      if(mod(k,5)==0) call row([cmd,limit,k*.1_dp,iq,err,y(50+n)])
      x(n+nr)=x(n+nr)+.0001_dp*dx(n+nr)
    enddo
  enddo
  close(unit)

  open(newunit=unit,file='aero.csv',status='replace',action='write')
  write(unit,'(a)') 'test_id,z_m,v_m_s,omega_rad_s,lambda,rho,Traw_Nm,Tshaft_Nm,Praw_W,Pa_W'
  do i=1,size(speeds)
    vel=speeds(i);call aero(1,1500._dp,vel,min(785.398_dp,mppt*vel/tip))
  enddo
  do j=1,size(ratios)
    call aero(2,1500._dp,10._dp,10*ratios(j)/tip)
  enddo
  do i=1,size(levels)
    height=levels(i)
    do j=3,4
      vel=10
      if(j==4) vel=10*(height/1500)**(1._dp/7)
      call aero(j,height,vel,mppt*vel/tip)
    enddo
  enddo
  close(unit)

  open(newunit=unit,file='pose.csv',status='replace',action='write')
  write(unit,'(a)') 'rotor,pitch_deg,roll_deg,pitch_rate_deg_s,height_m,local_m_s,Pa_at_600_W'
  do m=1,3
    k=1; if(m==2) k=12; if(m==3) k=6
    do i=-1,1
      do j=-1,1
        do omega_loop=0,1
          pose=[i*6*rad,omega_loop*rad,j*5*rad,0._dp]
          call inflow(c,hub,pose,v,z)
          w=600;call torques(z,v,w,td)
          call row([real(k,dp),pose(1)/rad,pose(3)/rad,pose(2)/rad,z(k),v(k),600*td(k)])
        enddo
      enddo
    enddo
  enddo
  close(unit)
  call gust(0,.0001_dp,'steady.csv')
  call gust(1,.0001_dp,'up.csv')
  call gust(1,.00005_dp,'fine.csv')
  call gust(-1,.0001_dp,'down.csv')
  print *, 'Completed: inspect the CSVs. Branch 06 only, fixed DC voltage. No PSS/E.'
contains
  subroutine calc(state,ds,out)
    real(dp),intent(in)::state(nx)
    real(dp),intent(out)::ds(nx),out(ny)
    logical ok
    call dynamics62(c,.false.,hub,w0,i0,state,700000._dp,230000._dp,1._dp,1._dp,ds,out,ok)
    if(.not.ok) error stop 'outside WTBTB62 domain'
  end subroutine
  subroutine row(a)
    real(dp),intent(in)::a(:)
    write(unit,'(*(es22.13e3,:,","))') a
  end subroutine
  subroutine aero(id,h,s,u)
    integer id
    real(dp) h,s,u
    z=h;v=s;w=u
    call torques(z,v,w,td)
    rho=max(.4_dp,1.225_dp-.0001194_dp*h)
    raw=.1_dp*rho/1.225_dp*btb_ct(u*tip/s)*s**2
    if(abs(td(n)*u-min(100000._dp,raw*u))>.0001_dp) error stop 'aero'
    call row([real(id,dp),h,s,u,u*tip/s,rho,raw,td(n),raw*u,td(n)*u])
  end subroutine
  subroutine gust(signum,dt,filename)
    integer signum,it
    real(dp) dt,time_s,work,oldpower,power,e,wp,ip,trial(nx),d2(nx),out(ny)
    character(*) filename
    open(newunit=unit,file=filename,status='replace',action='write')
    write(unit,'(a)') 'time_s,wind_m_s,omega_rad_s,iq_A,Pa_W,Pe_W,Pcu_W,dEk_J,integral_J,residual_J'
    x=0;work=0;hub=10;c(3)=0
    w0=mppt*hub/tip;z=1500;v=hub;call torques(z,v,w0,td);i0=td/kt
    do it=0,nint(3/dt)
      time_s=it*dt
      c(3)=merge(signum*.05_dp,0._dp,it>=nint(.2_dp/dt).and.it<nint(.7_dp/dt))
      call calc(x,dx,y)
      wp=w0(n)+x(n);ip=i0(n)+x(n+nr)
      power=y(86+n)-y(50+n)-.03_dp*ip**2
      e=.05_dp*(wp**2-w0(n)**2)
      if(mod(it,nint(.001_dp/dt))==0) call row([time_s,y(26+n),wp,ip,y(86+n),y(50+n),.03_dp*ip**2,e,work,work-e])
      if(it==nint(3/dt)) exit
      trial=x;trial(n)=x(n)+dt*dx(n);trial(n+nr)=x(n+nr)+dt*dx(n+nr)
      call calc(trial,d2,out)
      oldpower=power
      power=out(86+n)-out(50+n)-.03_dp*(i0(n)+trial(n+nr))**2
      work=work+dt*(oldpower+power)*.5_dp
      x(n)=x(n)+.5_dp*dt*(dx(n)+d2(n))
      x(n+nr)=x(n+nr)+.5_dp*dt*(dx(n+nr)+d2(n+nr))
    enddo
    close(unit)
  end subroutine
end program
