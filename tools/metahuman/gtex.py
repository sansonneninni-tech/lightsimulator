# texture dei capi (normali e disegno in grigi da tingere) e della pelle del corpo; colori di raccordo
import numpy as np,json
from PIL import Image
from scipy.ndimage import gaussian_filter as G
A='/tmp/work/ab/'; O='/tmp/work/out/'; R=np.random.default_rng(3)
src={'camicia':'ada1','maglietta':'bo1','giacca':'bruce0','pantaloni':'ada0','pantaloncini':'bo0','cargo':'bruce1','ballerine':'ada3','scarponi':'bruce2'}
for n,s in src.items():
  im=Image.open(A+s+'-n.png').convert('RGB').resize((1024,1024),Image.LANCZOS); im.save(O+f'capo-{n}-n.webp',quality=88,method=5)
  c=np.asarray(Image.open(A+s+'-c.png').convert('RGB').resize((1024,1024),Image.LANCZOS)).astype(np.float32)
  if s.startswith('ada'): # maschera: niente disegno, solo l'ombra nelle pieghe ricavata dalle normali
    z=np.asarray(im).astype(np.float32); h=z[...,2]; l=np.clip(1-(G(h,3)-h)/90,.75,1.08); 
  else: y=c@[.3,.59,.11]; l=np.clip(y/np.maximum(G(y,9),12),.55,1.35)
  Image.fromarray(np.clip(l*200,0,255).astype(np.uint8)).save(O+f'capo-{n}-c.webp',quality=85,method=5)
  if n in('giacca','scarponi'): Image.fromarray(c.astype(np.uint8)).save(O+f'capo-{n}-col.webp',quality=85,method=5)
D='/home/user/lightsimulator/public/human/p-'
for n,f in(('stringate','scarpe-shoes01'),('blazer','abito-male_elegantsuit01'),('cappello','cappello-fedora01')):
  c=np.asarray(Image.open(D+f+'.webp').convert('RGB').resize((1024,1024),Image.LANCZOS)).astype(np.float32); y=c@[.3,.59,.11]; Image.fromarray(np.clip(np.clip(y/np.maximum(G(y,14),12),.5,1.4)*200,0,255).astype(np.uint8)).save(O+f'capo-{n}-c.webp',quality=85)
  if n!='cappello': Image.fromarray(c.astype(np.uint8)).save(O+f'capo-{n}-col.webp',quality=88)
Image.open(D+'scarpe-shoes01-n.webp').convert('RGB').resize((1024,1024)).save(O+'capo-stringate-n.webp',quality=88)
# pelle: macchie leggere e pori, ripetibile
def nz(s,k): return G(R.normal(size=(1024,1024)),s,mode='wrap')*k
m=nz(38,1);m/=m.std();r=nz(14,1);r/=r.std();f=nz(1.1,1);f/=f.std();p=nz(2.2,1);p/=p.std(); 
t=np.stack([128*(1+.005*m+.006*r+.012*f),128*(1+.008*m+.013*r+.02*f),128*(1+.009*m+.012*r+.022*f)],-1); Image.fromarray(np.clip(t,0,255).astype(np.uint8)).save(O+'pelle-c.webp',quality=88)
h=-np.maximum(p-.7,0)*1.3+f*.22+nz(5,8); gx=(np.roll(h,-1,1)-np.roll(h,1,1))*.22; gy=(np.roll(h,-1,0)-np.roll(h,1,0))*.22; l=np.sqrt(gx**2+gy**2+1); Image.fromarray(np.clip(np.stack([-gx/l,gy/l,1/l],-1)*127+128,0,255).astype(np.uint8)).save(O+'pelle-n.webp',quality=88)
J={}
for x,b,i in(('donna','ada',2),('uomo','bruce',3)):
  U=np.fromfile(A+f'{b}{i}-u.f',np.float32).reshape(-1,2); import re; parts=json.load(open(A+b+'.json'))['parts'][i]; jj=np.fromfile(A+f'{b}{i}-j.u',np.uint32).reshape(-1,4)[:,0]; k=np.array(['lowerarm' in parts['joints'][q] for q in jj])
  fu=np.fromfile(f'/tmp/work/{b}-0-uv.bin',np.float32).reshape(-1,2); fp=np.fromfile(f'/tmp/work/{b}-0-pos.bin',np.float32).reshape(-1,3); low=fp[:,1]<fp[:,1].min()+.035; J[x]={}
  for t in('chiara','media','scura'):
    s=lambda f,u:np.asarray(Image.open(O+f).convert('RGB')).astype(float)[lambda a:None] if 0 else (lambda im:np.median(im[np.clip((u[:,1]%1*im.shape[0]).astype(int),0,im.shape[0]-1),np.clip((u[:,0]%1*im.shape[1]).astype(int),0,im.shape[1]-1)],0))(np.asarray(Image.open(O+f).convert('RGB')).astype(float))
    J[x][t]=dict(collo=s(f'{x}-viso-{t}.webp',fu[low]).round(1).tolist(),polso=s(f'{x}-corpo-{t}.webp',U[k]).round(1).tolist())
print(json.dumps(J)); json.dump(J,open(O+'pelle.json','w'))
