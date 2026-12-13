from pathlib import Path
import subprocess as sp,json,sys,os,shutil
import cloud as c
import numpy as np
from PIL import ImageFont
from cv2 import VideoCapture
BASE=Path(__file__).resolve().parent
slots=json.loads((BASE/'timeline.json').read_text())['slots']
def cmd(*a):
 return ['ffmpeg','-v','error','-nostdin','-y',*map(str,a)]
def frames(name,w,n,fn,alpha=False):
 args=['-c:v','prores_ks','-profile:v','4','-pix_fmt','yuva444p10le'] if alpha else ['-pix_fmt','yuv420p','-crf','14','-preset','veryfast']
 p=sp.Popen(cmd('-f','rawvideo','-pix_fmt','bgra' if alpha else 'bgr24','-s',f'{w}x1440','-r',30,'-i','-','-threads',4,*args,name),stdin=sp.PIPE)
 try:
  for i in range(n):p.stdin.write(fn(i).tobytes())
 finally:
  p.stdin.close()
  if p.wait():raise RuntimeError(name)
def overlay(i):
 def val(v):return c.title(np.full((1440,1080,3),v,np.uint8),i)[:,150:930,0].astype(float)
 b=val(0);a=255-val(255)+b;l=np.clip(255*b/np.maximum(1,a),0,255)
 return np.dstack((l,l,l,a)).astype(np.uint8)
def plan_look(dst,items,brief):
 mode=brief.get('beauty','off')
 tone=brief.get('tone','original')
 result=dict(tone=tone,beauty=mode,shots={})
 detector=None
 if mode=='close':
  if not hasattr(c.c,'CascadeClassifier'):raise RuntimeError('自动美颜需要 OpenCV 4，请安装 opencv-python-headless>=4.9,<5')
  detector=c.c.CascadeClassifier(c.c.data.haarcascades+'haarcascade_frontalface_alt2.xml')
  if detector.empty():raise RuntimeError('未安装 OpenCV 人脸检测模型，请选手动或关闭美颜')
 for j,x in enumerate(items[11:],1):
  key=f'clip{j:02d}'
  choice=x.get('retouch','auto')
  auto=mode=='close' and choice=='auto'
  manual=mode!='off' and choice=='yes'
  if not (auto or manual):continue
  cap=VideoCapture(str(dst/(key+'.mp4')))
  areas=[];levels=[];multiple=False
  try:
   while True:
    ok,frame=cap.read()
    if not ok:break
    gray=c.c.cvtColor(c.c.resize(frame,(480,round(480*frame.shape[0]/frame.shape[1]))),c.c.COLOR_BGR2GRAY)
    if manual:
     levels.append(float(np.median(gray)));continue
    faces=detector.detectMultiScale(gray,1.07,12,minSize=(38,38))
    if len(faces)>1:
     multiple=True;break
    if len(faces)==1:
     left,top,w,h=faces[0]
     areas.append(w/480)
     levels.append(float(np.median(gray[top:top+h,left:left+w])))
  finally:cap.release()
  if multiple or not levels or (auto and (len(areas)<2 or np.median(areas)<.22)):continue
  result['shots'][key]=dict(source='manual' if manual else 'close',brightness=round(float(np.median(levels))))
 (dst/'look.json').write_text(json.dumps(result,indent=2))
 print('色调',tone,'轻美颜',len(result['shots']),'项',flush=True)

def build(dst,items,brief):
 dst=Path(dst).resolve()
 def log(msg):print(msg,flush=True)
 manifest={}
 for j,x in enumerate(items):
  log(f'准备素材 {j+1}/55')
  video=x['duration']>0
  path=x['path']
  a,b=x['range']
  start=max(a,min(b-.01,(a+b)/2))
  if j<27:
   img=sp.check_output(cmd(*(['-ss',max(a,start-.02)] if video else []),'-i',path,'-frames:v',1,'-vf','scale=1400:-2','-f','image2pipe','-vcodec','mjpeg','-'))
   pic=c.c.imdecode(np.frombuffer(img,np.uint8),1)
   if pic is None:raise ValueError(path)
   c.images[j]=pic
  if j<11 and not(j==1 and video):continue
  slot=slots[j-10] if j>=11 else dict(slot='live',durationFrames=18,height=1440)
  n,h,k=slot['durationFrames'],slot['height'],slot['slot']
  t=max(a,min(b-n/30,start-n/60))
  source=['-ss',t,'-t',b-t] if video else []
  fit='scale=1080:-2' if j==1 else f'scale=1080:{h}:force_original_aspect_ratio=increase,crop=1080:{h}:(iw-ow)*{x.get("x",.5)}:(ih-oh)*{x.get("y",.5)}'
  out=dst/(k+'.mp4')
  sp.run(cmd(*source,'-i',path,'-vf',f'{fit},setsar=1,tpad=stop_mode=clone:stop_duration=2,fps=30','-an','-frames:v',n,'-pix_fmt','yuv420p','-crf',14,'-preset','veryfast',out),check=True)
  if not out.stat().st_size:raise ValueError(path)
  if j==1:c.live=VideoCapture(str(out))
  else:manifest[k]=out.name
 plan_look(dst,items,brief)
 log('合成照片云')
 c.head=list(range(10));c.ring=list(range(11,27));c.pics=c.ring+c.head[1:]+c.ring
 frames(dst/'intro.mp4',1080,342,c.front)
 log('生成音轨与字幕')
 sp.run(cmd('-ss',brief['offset'],'-i',brief['music'],'-vn','-t',718/30,'-ar',48000,'-b:a','256k',dst/'music.m4a'),check=True)
 c.audio=np.frombuffer(sp.check_output(cmd('-i',dst/'music.m4a','-ar',24000,'-ac',1,'-f','f32le','-')),np.float32)
 if len(c.audio)<574000:raise ValueError('所选音乐不足 23.94 秒')
 c.titles=[]
 if brief.get('captions'):
  c.font=ImageFont.truetype(brief['font'],48)
  c.titles=[(a,b,c.mask(s)) for (a,b),s in zip([(0.38,1.31),(2.38,3.65),(3.68,5.11),(6.53,7.64),(8.24,10.02),(11.19,13.77),(14.21,16.39),(17.86,20.31),(20.79,22.79)],brief['captions']) if s]
 frames(dst/'titles.mov',780,718,overlay,True)
 manifest.update(intro='intro.mp4',titles='titles.mov',audio='music.m4a')
 (dst/'files.json').write_text(json.dumps(manifest))
 log('ChatCut 正在建立可编辑工程并导出')
 out=dst/'Year.mp4'
 sp.run(['node',BASE/'assemble.mjs',dst/'files.json',out,'--render'],check=True,env={**os.environ,**({'CHATCUT_BIN':shutil.which('chatcut')} if shutil.which('chatcut') else {})})
 meta=json.loads(sp.check_output(['ffprobe','-v','error','-show_streams','-of','json',out]))['streams']
 if not any(s['codec_type']=='audio' for s in meta) or not any(s.get('width')==1080 and s.get('height')==1440 and abs(float(s['duration'])-718/30)<.05 for s in meta):raise ValueError('成片规格校验失败')
 sp.run(cmd('-xerror','-i',out,'-f','null','-'),check=True)
 log('完成')
if __name__=='__main__':
 c.images={};c.live=None
 build(sys.argv[1],**json.loads((Path(sys.argv[1])/'job.json').read_text()))
