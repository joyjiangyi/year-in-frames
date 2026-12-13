import numpy as np,cv2 as c,os,json,subprocess,sys,glob
from math import sin,cos,pi
from PIL import Image,ImageDraw,ImageFont
c.setNumThreads(3)
W,H=1080,1440
def ramp(t,a,b):return max(0,min(1,(t-a)/(b-a)))
def ease(t,a,b):
 u=ramp(t,a,b);return u*u*(3-2*u)
rng=np.random.default_rng(42)
r=rng.uniform(-1,1,(100,5))
def card(key,x,y,w,yaw=0,pitch=0,roll=0,light=1):
 b=images[key];h,l=b.shape[:2];hh=w*h/l
 X=np.array([-1,1,1,-1])*w/2;Y=np.array([-1,-1,1,1])*hh/2
 z=Y*sin(pitch)*cos(yaw)-X*sin(yaw)
 u=X*cos(yaw)+Y*sin(pitch)*sin(yaw);v=Y*cos(pitch)
 f=1380/np.maximum(220,1380+z)
 q=np.float32([540+x+(u*cos(roll)-v*sin(roll))*f,720+y+(v*cos(roll)+u*sin(roll))*f]).T.copy()
 a,d=np.maximum(0,q.min(0).astype(int));e,g=np.minimum([W,H],q.max(0).astype(int)+2)
 if e<=a or g<=d:return
 q-=[a,d];M=c.getPerspectiveTransform(np.float32([[0,0],[l-1,0],[l-1,h-1],[0,h-1]]),q)
 roi=canvas[d:g,a:e]
 if light<.99:b=c.convertScaleAbs(b,alpha=light)
 c.warpPerspective(b,M,(e-a,g-d),dst=roi,borderMode=c.BORDER_TRANSPARENT)
def front(i):
 global canvas
 t=i/30;canvas=np.zeros((H,W,3),np.uint8)
 if live and 101<=i<=118:
  ok,img=live.read()
  if ok:images[head[1]]=img
 if t<3.36:
  z0=4.6*(1-np.exp(-1.7*max(t-.19,0)))+.47*t+2.6*ease(t,2.95,3.38)
  for j in reversed(range(35)):
   k=j//7;z=2.17*k+z0-2.8
   if z<.74:continue
   a=j*2*pi/7+k*.49+1.92*np.exp(-1.42*t)-.56*t-.61*ease(t,2.9,3.38)+.12*r[j,0]
   radius=(1470+220*r[j,1])/z
   card(pics[j],radius*cos(a),radius*sin(a)*1.21,(760+190*r[j,2])/z,-.83*cos(a),.89*sin(a),.43*r[j,3]+.3*sin(a),min(1,1.28-z*.069)*(1-ease(t,3.21,3.36)))
  u=ease(t,.64,1.02)
  if u<1:card(head[0],-1520*u,170*u,1060+290*u,-1.2*u,.32*u,.42*u)
  if 20<=i<=24:canvas=c.convertScaleAbs(canvas,alpha=1+.6*sin((i-20)*pi/4),beta=85*sin((i-20)*pi/4))
 elif t<3.94:
  u=ease(t,3.36,3.93);card(head[1],0,0,1070-45*u,.12*(1-u),0,-.09*(1-u),.75)
 else:
  u=1-(1-ramp(t,3.94,6.1))**2
  turn=ease(t,7.55,8.55);burst=ease(t,9.05,10.36);end=ease(t,10.36,11.28)
  R=991-548*u-69*turn+burst*418+end*400
  for j in reversed(range(16)):
   k=j//8;ang=j*pi/4+.39*k+.13*r[j,1]+.13*(t-5)+.75*turn+1.45*burst
   rad=(R+44*r[j,2])*(1-.155*k)
   a=cos(ang);b=sin(ang)
   w=(.53+.14*r[j,0])*rad
   card(ring[(j*5+7)%16],rad*a,rad*b*1.24,w,-1.18*a+.28*r[j,3],.96*b,.23*r[j,4]+.37*sin(ang*2),.94-k*.105)
  size=1060-225*u
  if t<6.15:
   f=ease(t,5.88,6.15)
   card(head[2],-640*f,0,size*(1-.6*f),-.19*(1-u)+1.42*f,.12*(1-u),.075*(1-u))
  if 5.88<=t<8.55:
   f=ease(t,5.88,6.15);card(head[3],590*(1-f)-440*turn,20,835-125*turn-85*(t-6)/2,-1.45*(1-f)+1.47*turn-.15,.08,-.055)
  if 7.55<=t<10.1:
   card(head[4],440*(1-turn)-1160*burst,30-200*burst,740+160*burst,-1.5*(1-turn)+1.72*burst+.15,-.12,.065)
  if 9.04<t<10.43:
   q=ease(t,9.04,9.66);z=ease(t,9.66,10.43)
   card(head[5],100*(1-q)-920*z,1070*(1-q)+255*z,425+430*z,.11+1.23*z,-1.12*(1-q),-.1)
  if t>9.49:
   f=ease(t,10.14,10.69)
   for j,key in enumerate([head[6],head[7],head[8],head[9]]):
    side=-(-1)**j
    u=ease(t,9.49+j*.055,9.87+j*.055)
    card(key,side*(870-612*u+520*end),(-1 if j<2 else 1)*(344 if j%2 else 302),438 if j%2 else 455,-side*(1.25-1.13*u),.05,side*.038)
   card(10,1140*(1-f),-32,680+370*end,-1.42*(1-f)-.29*(1-end),.04*(1-end),.05*(1-end))
 return canvas
def mask(s):
 im=Image.new('L',(780,182));d=ImageDraw.Draw(im)
 d.text((390,122),'“'+s+'”',font=font,anchor='mm',fill=250)
 return np.asarray(im)
def title(frame,i):
 t=i/30;alpha=np.zeros((182,780),np.uint8)
 for a,b,m in titles:
  if a<t<b:alpha=c.convertScaleAbs(m,alpha=min(ease(t,a,a+.16),1-ease(t,b-.19,b)))
 for j in range(-6,7):
  k=max(0,800*i+j*85);v=audio[k:k+100]
  h=int(2+min(19,np.std(v)*90 if v.size else 0)*(1-abs(j)*.105))
  c.rectangle(alpha,(389+j*7,52-h),(392+j*7,52+h),245,-1)
 y=598 if 1.02<t<3.36 else (1220 if i>=342 else 1110)
 roi=frame[y:y+182,150:930]
 sh=c.GaussianBlur(c.dilate(alpha,np.ones((6,6),np.uint8)),(29,29),5)
 f=alpha[:,:,None]/255.
 roi[:]=np.uint8(roi*(1-sh[:,:,None]*.0027)*(1-f)+255*f)
 return frame
