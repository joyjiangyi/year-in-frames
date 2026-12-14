import sys,json,subprocess as sp,secrets,threading,hashlib,os,mimetypes,time,math,shutil
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from pathlib import Path
import cv2,numpy as np
from concurrent.futures import ThreadPoolExecutor
base=Path(__file__).resolve().parent
src,config,work=[Path(x).resolve() for x in sys.argv[1:]]
brief=json.loads(config.read_text(encoding='utf8'))
if brief.get('confirmed') is not True or not all(brief.get(k) for k in ('theme','mix','people','must','avoid','ending','music')):sys.exit('请完成访谈并确认方向')
def look(settings):
 opts={k:settings.get(k,brief.get(k,default)) for k,default in [('beauty','off'),('tone','original')]}
 if opts['beauty'] not in ('off','close','manual') or opts['tone'] not in ('original','clear','warm','cool'):
  raise ValueError('美颜或色调选项无效')
 return opts
look(brief)
mix=brief['mix']
if min(mix.values())<0 or sum(mix.values())!=100:sys.exit('占比合计必须为 100')
if not src.is_dir() or src==work or src in work.parents:sys.exit('请使用素材目录以外的独立工作目录')
if not Path(brief['music']).is_file() or brief['offset']<0:sys.exit('检查本地音乐和起点')
def probe(p):
 return json.loads(sp.check_output(['ffprobe','-v','error','-show_streams','-show_format','-of','json',p]))
music=probe(brief['music'])
if not any(x['codec_type']=='audio' for x in music['streams']) or float(music['format']['duration'])-brief['offset']<718/30:sys.exit('音乐截取后须至少 23.94 秒')
if brief.get('captions'):
 from PIL import ImageFont
 ImageFont.truetype(brief['font'],48)
 if len(brief['captions'])>9 or any(len(s)>13 for s in brief['captions']):sys.exit('最多九句，每句最多十三字')
for tool in ('node','ffmpeg','ffprobe'):
 if not shutil.which(tool):sys.exit('缺少 '+tool)
work.mkdir(exist_ok=True,parents=True)
bind=work/'source.txt'
if bind.exists() and bind.read_text()!=str(src):sys.exit('请更换工作目录')
bind.write_text(str(src))
def write(path,obj):
 tmp=path.with_suffix('.part');tmp.write_text(json.dumps(obj,ensure_ascii=False),encoding='utf8');tmp.replace(path)
import re,datetime
def calendar_info(p):
 rel=p.relative_to(src)
 match=re.search(r'(?<![0-9])((?:19|20)[0-9]{2})[-_.年 /]?(0?[1-9]|1[012])(?=[0-9]{2}|月|[^0-9]|$)',str(rel))
 year=month=None
 if match:year,month=map(int,match.groups())
 if not year and p.suffix.lower() in ('.jpg','.jpeg','.png','.webp'):
  try:
   from PIL import Image
   with Image.open(p) as img:
    exif=img.getexif()
    date=exif.get_ifd(34665).get(36867) or exif.get(306)
    if date:year,month=map(int,date[:7].split(':'))
  except Exception:pass
 if not year and p.suffix.lower() in ('.mov','.mp4','.m4v','.mkv','.avi','.webm'):
  try:
   date=probe(p)['format']['tags']['creation_time']
   year,month=map(int,date[:7].split('-'))
  except Exception:pass
 if not year or not 1<=month<=12:
  dt=datetime.datetime.fromtimestamp(p.stat().st_mtime)
  year,month=dt.year,dt.month
 event=rel.parent.name if len(rel.parts)>1 else '日常'
 if event.lower() in ('dji','iphone','camera','相机','手机') and len(rel.parts)>2:event=rel.parts[-3]
 return dict(year=year,month=month,event=event)
def scan(p):
 try:
  rel=str(p.relative_to(src));id=hashlib.sha256((rel+str(p.stat().st_mtime_ns)+str(p.stat().st_size)).encode()).hexdigest()[:16]
  cache=work/(id+'.json');thumb=work/(id+'.jpg')
  if cache.exists() and thumb.exists():x=json.loads(cache.read_text())
  else:
   v=p.suffix.lower() in ('.mov','.mp4','.m4v','.mkv','.avi','.webm')
   d=0
   if v:
    meta=probe(p);stream=next(i for i in meta['streams'] if i['codec_type']=='video')
    d=float(stream.get('duration') or meta['format']['duration'])
   best=-1
   for t in ([d*.25,d*.5,d*.75] if d>4 else [d*.5]):
    buf=sp.check_output(['ffmpeg','-v','error',*(['-ss',str(t)] if v else []),'-i',p,'-frames:v','1','-vf','scale=400:400:force_original_aspect_ratio=decrease','-f','image2pipe','-vcodec','mjpeg','-'])
    g=cv2.imdecode(np.frombuffer(buf,np.uint8),0)
    if g is None:continue
    score=math.log1p(cv2.Laplacian(g,cv2.CV_64F).var())-abs(g.mean()-128)/40
    if score>best or best==-1:
     best=score;thumb.write_bytes(buf)
     x=dict(id=id,name=rel,duration=d,score=score,hash=''.join(map(str,(cv2.resize(g,(9,8))[:,1:]>cv2.resize(g,(9,8))[:,:8]).astype(int).flatten())),range=[max(0,t-1.4),min(d,t+1.4)])
   write(cache,x)
  if not all(k in x for k in ("event","month","year")):
   x.update(calendar_info(p));write(cache,x)
  x['cat']=next((k for k in mix if any(tag.lower() in (src.name+'/'+rel).lower() for tag in [k,*brief.get('keywords',{}).get(k,[])])),'待分类')
  return x
 except Exception as e:return dict(error=str(e),name=str(p))
# A local launcher may supply a pre-indexed library without another media scan.
if 'library' in globals():
 rows,originals,previews=library
 db={x['id']:x for x in rows}
else:
 paths=sorted(p for p in src.rglob('*') if not any(word and word.lower() in str(p.relative_to(src)).lower() for word in brief.get('skip',[])) and p.is_file() and not p.is_symlink() and src in p.resolve().parents and p.suffix.lower() in '.jpg .jpeg .png .webp .heic .mov .mp4 .m4v .mkv .avi .webm'.split() and not p.name.startswith('.'))
 with ThreadPoolExecutor(4) as pool:rows=list(pool.map(scan,paths))
 write(work/'errors.json',[x for x in rows if 'error' in x])
 rows=sorted([x for x in rows if 'id' in x],key=lambda x:-x['score'])
 # Compare only within the same event, month and media type. Keep every original.
 families={};db={}
 for x in rows:
  h=int(x.pop('hash'),2)
  key=(x['year'],x['month'],x['event'],bool(x['duration']))
  groups=families.setdefault(key,[])
  match=None
  if 4<=h.bit_count()<=60:
   match=min(((distance,g) for g in groups if (distance:=(h^g[0]).bit_count())<=10),key=lambda pair:pair[0],default=None)
  if match:
   group=match[1];group[2]+=1
   x.update(family=group[1],rank=group[2])
  else:
   groups.append([h,x['id'],0]);x.update(family=x['id'],rank=0)
  x['similar']=bool(match);db[x['id']]=x
 print('可选',len(db),'失败',len(paths)-len(db),flush=True)
 if not db:sys.exit('无可用素材')
 originals={i:src/x['name'] for i,x in db.items()}
 previews={i:work/(i+'.jpg') for i in db}
state=work/'state.json';lock=threading.Lock();token=globals().get('resume_token') or secrets.token_hex(20)
job=None;folder=None
def save(s,render):
 global job,folder
 if render and job and job.poll() is None:raise ValueError('正在出片')
 prefs=look(s)
 ids=s['head']+s['flash']
 if len(set(ids))!=len(ids) or not set(ids)<=db.keys():raise ValueError('选片重复或原片变动')
 if render and (len(s['head'])!=10 or len(s['flash'])!=45 or s.get('checked')!=True):raise ValueError('需核对主角和顺序并选满 10 + 45')
 items=[]
 for i in ids:
  x=db[i].copy();opt=s['edits'].get(i,{})
  x['retouch']=opt.get('retouch','auto')
  if x['retouch'] not in ('auto','yes','no'):raise ValueError('美颜范围无效')
  a,b=opt.get('range',x['range'])
  if x['duration'] and not 0<=a<b<=x['duration']+.00001:raise ValueError('起止时间无效')
  for k in ('x','y'):
   x[k]=opt.get(k,.5)
   if not 0<=x[k]<=1:raise ValueError('取景超界')
  x.update(path=str(originals[i]),range=[a,b],cat=opt.get('cat',x['cat']))
  items.append(x)
 write(state,s)
 if render:
  folder=work/('cut-'+str(time.time_ns()));folder.mkdir()
  write(folder/'job.json',dict(items=items,brief={**brief,**prefs}))
  with open(folder/'run.log','w') as out:job=sp.Popen([sys.executable,base/'render.py',folder],stdout=out,stderr=out)
def suggest(s):
 # Preserve manual selections. Only the flash body is ordered by date.
 blocked=set(s.get('skipped') or [])|set(s.get('excluded') or [])
 pool=list(dict.fromkeys(k for k in s['pool'] if k in db and k not in blocked))
 available=set(pool)
 head,flash=([k for k in s[g] if k in available] for g in ('head','flash'))
 if len(head)>10 or len(flash)>45 or len(set(head+flash))!=len(head+flash):raise ValueError('请检查已有定稿数量和重复项')
 intro=set(s.get('candidates',[]))
 free=available-set(head+flash)
 if len(free&intro)+len(head)<10:raise ValueError('请先补足 10 张开头候选')
 if len(free-intro)+len(flash)<45:raise ValueError('请先恢复或补足 45 项快闪候选')
 detector=cv2.CascadeClassifier(cv2.data.haarcascades+'haarcascade_frontalface_default.xml')
 feats=[];quality={};faces={};cats={};events={}
 for k in pool:
  row=db[k];cats[k]=s.get('edits',{}).get(k,{}).get('cat',row['cat'])
  events[k]=(row.get('month'),row.get('event'))
  img=cv2.imread(str(previews[k]))
  if img is None:raise ValueError('无法读取缩略图，请检查素材是否在线或先排除此项。')
  img=cv2.resize(img,(max(24,round(200*img.shape[1]/max(img.shape[:2]))),max(24,round(200*img.shape[0]/max(img.shape[:2])))),interpolation=cv2.INTER_AREA)
  gray=cv2.cvtColor(img,cv2.COLOR_BGR2GRAY)
  boxes=detector.detectMultiScale(gray,1.12,4,minSize=(14,14))
  faces[k]=len(boxes)
  close=any(w*h>gray.size*.28 for x,y,w,h in boxes)
  quality[k]=min(1,math.log1p(cv2.Laplacian(gray,cv2.CV_64F).var())/8)-abs(gray.mean()-127)/180-.5*close
  feats.append(cv2.resize(cv2.cvtColor(img,cv2.COLOR_BGR2LAB),(8,8),interpolation=cv2.INTER_AREA).flatten())
 # Learn visual clusters on this shortlist only.
 _,labels,_=cv2.kmeans(np.array(feats,np.float32),18,None,(cv2.TERM_CRITERIA_MAX_ITER,16,0),3,cv2.KMEANS_PP_CENTERS)
 groups=dict(zip(pool,labels.ravel().tolist()))
 from collections import Counter
 used=Counter();seen_groups=Counter();seen_events=Counter()
 def count(k):
  used[cats[k]]+=1;seen_groups[groups[k]]+=1;seen_events[events[k]]+=1
 for k in head+flash:count(k)
 def fill(out,n,is_head):
  while len(out)<n:
   def rank(k):
    c=cats[k]
    balance=np.clip(mix.get(c,0)*.55-used[c],-1,1) if c in mix else 0
    score=quality[k]+.65*balance-.55*seen_groups[groups[k]]-.25*seen_events[events[k]]
    if is_head:score+=.3*bool(faces[k])+.2*(not db[k]['duration'])
    elif not out:score+=2*min(faces[k],3)+.3*(not db[k]['duration'])
    elif date(k) not in months:score+=100
    return score
   k=max((k for k in pool if k in free and (k in intro)==is_head),key=rank)
   if not is_head and out:months.add(date(k))
   out.append(k);free.remove(k);count(k)
 fill(head,10,True)
 def date(k):return (db[k]['year'],db[k]['month'])
 # Prefer a representative from each available month before repeating months.
 months={date(k) for k in flash[1:]}
 fill(flash,45,False)
 flash[1:]=sorted(flash[1:],key=date)
 return dict(head=head,flash=flash)
class Handler(BaseHTTPRequestHandler):
 def log_message(self,*a):pass
 def reply(self,b,typ='application/json',code=200):
  if not isinstance(b,bytes):b=json.dumps(b).encode()
  self.send_response(code);self.send_header('Content-Type',typ);self.send_header('Content-Length',str(len(b)));self.send_header('Referrer-Policy','no-referrer');self.send_header('Cache-Control','no-store');self.end_headers();self.wfile.write(b)
 def route(self):
  return self.path[len(token)+2:] if self.path.startswith('/'+token+'/') and self.headers.get('Host')==host else None
 def do_POST(self):
  try:
   if self.route() not in ('save','render','suggest') or self.headers.get('Origin')!='http://'+host:return self.send_error(403)
   draft=json.loads(self.rfile.read(min(8000000,int(self.headers['Content-Length']))))
   if self.route()=='suggest':return self.reply(suggest(draft))
   with lock:save(draft,self.route()=='render')
   self.reply(True)
  except Exception as e:self.reply(str(e),code=400)
 def do_GET(self):
  global job
  r=self.route()
  if r=='':return self.reply((base/'panel.html').read_bytes(),'text/html;charset=utf-8')
  if r=='data':return self.reply(dict(rows=rows,brief=brief,slots=json.loads((base/'timeline.json').read_text())['slots'][1:45],state=json.loads(state.read_text(encoding='utf8')) if state.exists() else None))
  if r=='status':
   if not job:return self.reply({})
   return self.reply(dict(code=job.poll(),msg=(folder/'run.log').read_text(errors='replace')[-600:],path=str(folder/'Year.mp4')))
  if r=='output' and job and job.poll()==0:return self.reply((folder/'Year.mp4').read_bytes(),'video/mp4')
  if not r or r.split('/')[-1] not in db:return self.send_error(404)
  id=r.split('/')[-1];x=db[id]
  p=originals[id]
  if r.startswith('still/') and x['duration']:
   try:
    t=float(r.split('/')[1]);assert math.isfinite(t) and 0<=t<=x['duration']
    return self.reply(sp.check_output(['ffmpeg','-v','error','-ss',str(t),'-i',p,'-frames:v','1','-vf','scale=420:-2','-f','image2pipe','-vcodec','mjpeg','-']),'image/jpeg')
   except Exception:return self.send_error(400)
  if r.startswith('thumb/'):
   try:return self.reply(previews[id].read_bytes(),'image/jpeg')
   except OSError:return self.send_error(404)
  p=originals[id]
  if r.startswith('times/') or r.startswith('video/'):
   proxy=work/(id+'.mp4');pts=work/(id+'.pts')
   with lock:
    if not pts.exists():
     frames=json.loads(sp.check_output(['ffprobe','-v','error','-select_streams','v:0','-show_entries','frame=best_effort_timestamp_time','-of','json',p]))['frames']
     a=[float(f['best_effort_timestamp_time']) for f in frames if 'best_effort_timestamp_time' in f]
     sp.run(['ffmpeg','-v','error','-y','-i',p,'-an','-vf','scale=960:960:force_original_aspect_ratio=decrease:force_divisible_by=2','-fps_mode','passthrough','-pix_fmt','yuv420p','-c:v','libx264','-preset','veryfast','-movflags','faststart',proxy],check=True)
     write(pts,[t-a[0] for t in a if t-a[0]<x['duration']]+[x['duration']])
   if r.startswith('times/'):return self.reply(pts.read_bytes())
   size=proxy.stat().st_size;part=self.headers.get('Range')
   a,b=(part or 'bytes=0-').split('=')[1].split('-')
   a=int(a or 0);b=min(size-1,int(b or size-1))
   self.send_response(206 if part else 200);self.send_header('Content-Type','video/mp4');self.send_header('Accept-Ranges','bytes')
   if part:self.send_header('Content-Range',f'bytes {a}-{b}/{size}')
   self.send_header('Content-Length',str(b-a+1));self.end_headers()
   with open(proxy,'rb') as f:
    f.seek(a)
    while a<=b:
     buf=f.read(min(65536,b-a+1));self.wfile.write(buf);a+=len(buf)
   return
  self.send_error(404)
server=ThreadingHTTPServer(('127.0.0.1',globals().get('resume_port',0)),Handler);host='127.0.0.1:'+str(server.server_port)
url='http://'+host+'/'+token+'/'
if 'on_ready' in globals():on_ready(url)
print(url,flush=True);server.serve_forever()
