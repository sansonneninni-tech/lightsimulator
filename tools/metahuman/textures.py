# pelli (tre carnagioni), maschere (cuoio capelluto, sopracciglia pelo per pelo, barba) e rughe, nello spazio UV comune dei MetaHuman
# uso: python3 textures.py <base> <prefisso forma> <uomo|donna>
import numpy as np,sys,json,importlib.util
from PIL import Image,ImageFilter,ImageDraw
from scipy.spatial import cKDTree
W='/tmp/work/'; base,w,sex=sys.argv[1:4]; T='/home/user/lightsimulator/public/_mh/'; OUT=W+'out/'
rd=lambda f,s=1024:np.asarray(Image.open(f).convert('RGB').resize((s,s),Image.LANCZOS)).astype(np.float32)
from scipy.ndimage import gaussian_filter
bl=lambda a,r:gaussian_filter(a.astype(np.float32),(r,r,0) if a.ndim==3 else r)
z=np.load(W+f'out/{sex}-morfi.npz'); U,F=z['U'],z['F']
P=(np.fromfile(W+f'{base}-0-pos.bin',np.float32)+np.fromfile(w+'-0-d.bin',np.float32)).reshape(-1,3).astype(float); I=np.fromfile(W+f'{base}-0-idx.bin',np.uint32).reshape(-1,3); uv=np.fromfile(W+f'{base}-0-uv.bin',np.float32).reshape(-1,2)
sys.argv=['x',base,w,sex]; sp=importlib.util.spec_from_file_location('h',W+'hairstyles.py'); h=importlib.util.module_from_spec(sp); sp.loader.exec_module(h)
def paint(val,S=1024):
  im=Image.new('L',(S,S)); d=ImageDraw.Draw(im); m=val[I].mean(1)
  for t,v in zip(I[m>.01],m[m>.01]): d.polygon([tuple(q) for q in uv[t]*S],fill=int(255*min(v,1)))
  return np.asarray(im).astype(np.float32)/255
# --- pelli
T3=dict(chiara=(222,180,156),media=(178,128,98),scura=(98,66,50)); 
if sex=='donna':
  T3['chiara']=(229,177,161); T3['media']=(186,126,101)
  src={'chiara':rd(W+'pelle-viso.png'),'scura':rd(T+'tex-ada/FaceColor_MAIN.png')}; body=rd(T+'tex-ada/BodyBaseColor.png')
else:
  a=rd(W+'tbruce/MI_Face_Skin_Baked_LOD0_SKM_Bruce_FaceMesh_BaseColor.png'); body=rd(W+'tbruce/MI_Body_Baked_SKM_Bruce_BodyMesh_BaseColor.png')
  # via l'ombra grigia di barba e capelli rasati: tornano come maschere scelte dall'utente
  yy,xx=np.mgrid[0:1024,0:1024]; dx=np.clip(np.abs(xx-512)/93,0,1)
  # le labbra hanno un bordo netto: fuori da lì il colore di fondo si legge senza il loro rosso
  lens=43*(1-dx**2)**.8; lips=bl(np.clip((lens-np.abs(yy-597))/3+.5,0,1)*(dx<1),1.5); wl=(1-lips)[...,None]; lo=bl(a*wl,12)/np.maximum(bl(np.repeat(wl,3,2),12),.02); lo=np.where(wl<.05,bl(a,12),lo)
  ref=np.median(a[420:480,330:400].reshape(-1,3),0); face=np.clip(1.5*(1-np.hypot((xx-512)/300,(yy-420)/330)),0,1)[...,None]
  chroma=lo[...,0]/lo[...,2]; gray=np.clip((np.median(chroma[420:480,330:400])-chroma)/.22,0,1); no=np.clip(1.6*(1-np.hypot((xx-512)/82,(yy-492)/38)),0,1); ears=np.maximum(np.clip(1.6*(1-np.hypot((xx-145)/70,(yy-490)/115)),0,1),np.clip(1.6*(1-np.hypot((xx-880)/70,(yy-490)/115)),0,1))
  g=(bl(np.clip(gray,0,1)*(1-np.maximum(no,ears)),5)*(1-lips))[...,None]*.95; clean=a*(1-g)+(ref*np.array([.98,.97,.98])*np.clip(a/lo,.75,1.3))*g; src={'chiara':clean}
def tone(c,t,k=(.62,.66,.7)):
  lo=bl(c,3)+1; m=np.median(c[400:480,300:400].reshape(-1,3),0); q=(c+1)/m; q=q**np.array(k); return np.clip(np.array(t)*q,0,255)
S={}
S['chiara']=tone(src['chiara'],T3['chiara'],(1,1,1) if sex=='donna' else (.8,.85,.88)); S['media']=tone(src['chiara'],T3['media'],(1.05,1.12,1.15) if sex=='donna' else (.9,.95,1)); S['scura']=tone(src.get('scura',src['chiara']),T3['scura'],(.95,.95,.95) if sex=='donna' else (.95,.95,.9))
for k,v in S.items():
  Image.fromarray(v.astype(np.uint8)).save(OUT+f'{sex}-viso-{k}.webp',quality=90)
  nk=np.median(v[930:1005,300:720].reshape(-1,3),0); b=body+1; bm=np.median(b[(b.sum(2)>90)].reshape(-1,3),0) if sex=='donna' else np.median(b.reshape(-1,3),0); Image.fromarray(np.clip(nk*(b/bm)**np.array([.5,.55,.6]),0,255).astype(np.uint8)).resize((1024,1024)).save(OUT+f'{sex}-corpo-{k}.webp',quality=88); print(k,nk.round())
# --- maschere a 2048
S2=2048; hl=h.hairline(P); scalp=np.clip((P[:,1]-hl)/(.012*h.K)+.1,0,1)*(np.abs(P[:,0])<h.hx+.004); cov=bl(np.asarray(Image.fromarray(paint(np.ones(len(P)))).resize((S2,S2))),9); R=bl(np.asarray(Image.fromarray(paint(scalp)).resize((S2,S2))),9)/np.maximum(cov,.12)  # diviso per la copertura: niente riga chiara sulla cucitura dietro la testa
rng=np.random.default_rng(3); G=Image.new('L',(S2*2,S2*2//4)); y0=int(S2*2*.26); dr=ImageDraw.Draw(G)
# arco delle sopracciglia nello spazio UV: dal punto vicino al naso alla coda
J=h.J; near=cKDTree(P)
def uvat(p): return uv[near.query(p)[1]]
eyeC=json.loads(__import__('gzip').decompress(open(OUT+sex+'.viso','rb').read())[4:].split(b'}')[0]+b'}')['eye']; by=.0205 if sex=='donna' else .0165; zf=eyeC[2]+.004
def surf(x,y): c=P[(np.abs(P[:,0]-x)<.004)&(np.abs(P[:,1]-y)<.004)&(P[:,2]>eyeC[2]-.05)]; return [x,y,c[:,2].max() if len(c) else zf]
arch=[(.0125,-.002),(.021,.0008),(.031,.0032),(.041,.0024),(.0505,-.0035)] if sex=='donna' else [(.0115,-.001),(.021,.0006),(.032,.0018),(.043,.0005),(.053,-.005)]
half=[.0030,.0036,.0031,.0022,.0007] if sex=='donna' else [.0042,.0050,.0046,.0034,.0010]
n=520 if sex=='donna' else 760
for sg in (1,-1):
  C=np.array([uvat(surf(sg*x,eyeC[1]+by+y)) for x,y in arch]); up=np.array([uvat(surf(sg*x,eyeC[1]+by+y+.006)) for x,y in arch])-C; Lp=np.linalg.norm(up,axis=1).mean()/.006
  t=rng.random(n)**.92*(len(arch)-1); lat=np.clip(rng.normal(size=n)*.55,-1,1); ii=np.minimum(t.astype(int),len(arch)-2); f=(t-ii)[:,None]; c=C[ii]*(1-f)+C[ii+1]*f; tg=C[ii+1]-C[ii]; tg/=np.linalg.norm(tg,axis=1,keepdims=True); nu=np.c_[-tg[:,1],tg[:,0]]; nu*=np.sign((nu*up[ii]).sum(1,keepdims=True)); hw=np.interp(t,range(len(arch)),half)*Lp
  p=c+nu*(lat*hw)[:,None]; g=t/(len(arch)-1); ang=np.interp(g,[0,.25,.6,1],[1.25,.75,.12,-.1])-lat*.55*(g>.2)+rng.normal(size=n)*.13; dv=tg*np.cos(ang)[:,None]+nu*np.sin(ang)[:,None]; ln=np.interp(g,[0,.3,.7,1],[.0062,.0082,.0075,.005])*Lp*rng.uniform(.7,1.1,n)
  for q in range(n):
    a=p[q]-dv[q]*ln[q]*.35; m=a+dv[q]*ln[q]*.55; e=a+(dv[q]*.93+tg[q]*.25)*ln[q]; pts=[(v[0]*S2*2,v[1]*S2*2-y0) for v in (a,m,e)]; v=int(rng.uniform(150,255)); dr.line(pts[:2],fill=v,width=int(rng.choice([4,5,5,6]))); dr.line(pts[1:],fill=int(v*.8),width=int(rng.choice([2,3,3])))
Gs=np.asarray(G.resize((S2,S2//4),Image.LANCZOS)).astype(np.float32)/255; Gf=np.zeros((S2,S2),np.float32); Gf[y0//2:y0//2+S2//4]=Gs; soft=bl(Gf,7); Gf=np.clip(Gf*.92+soft*.35,0,1)
# barba: zona naturale (baffi, mento, guance basse) fatta di punti
mo=json.loads(__import__('gzip').decompress(open(OUT+sex+'.viso','rb').read())[4:].split(b'}')[0]+b'}')['mouth']; Y=P[:,1]-mo[1]; X=np.abs(P[:,0]); low=np.interp(X,[0,.02,.04,.055,.075],[.017,.016,.004,.018,.052]); bz=np.clip((low-Y)/.010,0,1)*np.clip((P[:,1]-(mo[1]-.075))/.02,0,1)*np.clip((P[:,2]-(eyeC[2]-.125))/.02,0,1); 
Bz=bl(np.asarray(Image.fromarray(paint(bz)).resize((S2,S2))),12); yL,xL=np.mgrid[0:S2,0:S2]; LL=np.clip(1.6*(1-np.hypot((xL-1024)/200,(yL-1190)/76)),0,1) if sex=='donna' else np.clip((88*(1-np.clip(np.abs(xL-1024)/190,0,1)**2)**.8-np.abs(yL-1194))/6+.3,0,1)*(np.abs(xL-1024)<190); Bz*=1-bl(LL.astype(np.float32),5)
dots=(rng.random((S2,S2))>.80).astype(np.float32); dots=np.clip(bl(dots,.7)*2.3,0,1); B=np.clip(Bz*(.35+.75*dots),0,1)
Image.fromarray((np.stack([np.clip(R,0,1),Gf,B],2)*255).astype(np.uint8)).save(OUT+f'{sex}-maschera.webp',quality=92)
# --- rughe: altezza disegnata, poi normali
def wr():
  S=1024; H=np.zeros((S,S),np.float32); im=Image.new('F',(S,S),0.); d=ImageDraw.Draw(im); px=lambda p:tuple(uvat(p)*S)
  def cur(pts,wid,dep,jit=1.2):
    q=np.array(pts,float); t=np.linspace(0,len(q)-1,40); c=np.stack([np.interp(t,range(len(q)),q[:,i]) for i in (0,1)],1)+np.cumsum(rng.normal(size=(40,2))*.12*jit,0)
    L=Image.new('F',(S,S),0.); dd=ImageDraw.Draw(L); 
    for i in range(39): dd.line([tuple(c[i]),tuple(c[i+1])],fill=float(dep*np.sin(np.pi*(i+1)/40)**.6),width=wid)
    return np.asarray(L)
  e=np.array(eyeC); fy=lambda k:e[1]+.034+k*.0095
  for k in range(4): H=np.maximum(H,cur([px(surf(x,fy(k)+.002*np.cos(x*60))) for x in np.linspace(-.043,.043,9)],3,.8,2))
  for sg in (1,-1):
    for a in (-.5,-.15,.2,.5): H=np.maximum(H,cur([px(surf(sg*(e[0]+.018+r*np.cos(a)),e[1]-.001+r*np.sin(a))) for r in (0,.006,.013,.019)],2,.6))
    H=np.maximum(H,cur([px(surf(sg*x,y)) for x,y in ((.0165,mo[1]+.027),(.026,mo[1]+.013),(.033,mo[1]-.002),(.034,mo[1]-.012))],5,1.))
    H=np.maximum(H,cur([px(surf(sg*x,mo[1]+y)) for x,y in ((.027,-.004),(.029,-.014),(.028,-.022))],4,.7))
    H=np.maximum(H,cur([px(surf(sg*x,e[1]+y)) for x,y in ((.015,-.009),(.024,-.0145),(.036,-.014),(.045,-.008))],3,.7)); H=np.maximum(H,cur([px(surf(sg*x,e[1]+y)) for x,y in ((.018,-.014),(.028,-.020),(.040,-.018))],3,.5))
    H=np.maximum(H,cur([px(surf(sg*.0055,e[1]+y)) for y in (.012,.019,.028)],3,.8))
  for x in np.linspace(-.018,.018,11): H=np.maximum(H,cur([px(surf(x,mo[1]+y)) for y in (.0085,.0125,.0165)],2,.35))
  return bl(H,2.2)*1.6+bl(H,5)*1.0
HH=wr(); gx=np.gradient(HH,axis=1)*11; gy=np.gradient(HH,axis=0)*11
nf=T+'tex-ada/FaceNormal_MAIN.png' if sex=='donna' else W+'tbruce/MI_Face_Skin_Baked_LOD0_SKM_Bruce_FaceMesh_Normal.png'; nm=rd(nf)/127.5-1; print('normali',nm.reshape(-1,3).mean(0))
# le rughe sono solchi (altezza negativa): il verde glTF punta in su
ag=nm.copy(); ag[...,0]+=gx; ag[...,1]-=gy; ag/=np.linalg.norm(ag,axis=2,keepdims=True)
for n_,v in (('normali',nm),('normali-eta',ag)): Image.fromarray(((v+1)*127.5).clip(0,255).astype(np.uint8)).save(OUT+f'{sex}-{n_}.webp',quality=93)
sh=np.clip(HH*.5,0,1); spots=bl((rng.random((1024,1024))>.9994).astype(np.float32),2.6)*14; Image.fromarray((np.stack([sh,np.clip(spots,0,1),sh*0],2)*255).astype(np.uint8)).save(OUT+f'{sex}-eta.webp',quality=88)

if sex=='donna': # iridi, dalla stessa iride ricolorata
  im=rd('/tmp/work/eye2.png',1024); yy,xx=np.mgrid[0:1024,0:1024]; r=np.hypot(xx-512,yy-512)/1024; k=np.clip((.160-r)/.006,0,1)[...,None]*np.clip((r-.050)/.008,0,1)[...,None]; lum=im.mean(2,keepdims=True); lum/=np.median(lum[(r<.14)&(r>.07)])
  for n,c in dict(brown=(82,46,26),brownlight=(128,82,42),green=(98,116,74),blue=(74,112,150),lightblue=(134,170,196),grey=(128,138,144)).items():
    warm=np.clip((.085-r)/.03,0,1)[...,None]*(.45 if n!='brown' else 0); col=np.array(c)*(1-warm)+np.array([128,92,52])*warm; ring=1-np.clip((r-.138)/.02,0,1)[...,None]*.6
    v=im*(1-k)+np.clip(col*lum**1.15*ring,0,255)*k; Image.fromarray(v.astype(np.uint8)).crop((112,112,912,912)).resize((512,512),Image.LANCZOS).save(OUT+f'occhi-{n}.webp',quality=90)
