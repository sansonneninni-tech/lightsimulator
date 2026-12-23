# capelli lunghi a ciocche sottili (nastri opachi): nascono dal cuoio capelluto, seguono la riga e cadono senza entrare in testa e spalle
import numpy as np,sys,json,struct,io
from PIL import Image,ImageFilter
from scipy.spatial import cKDTree
W='/tmp/work/'; w=sys.argv[1]; N=int(sys.argv[2]); LEN=float(sys.argv[3]); rng=np.random.default_rng(4)
P=(np.fromfile(W+'ada-0-pos.bin',np.float32)+np.fromfile(w+'-0-d.bin',np.float32)).reshape(-1,3).astype(float); I=np.fromfile(W+'ada-0-idx.bin',np.uint32).reshape(-1,3); uv=np.fromfile(W+'ada-0-uv.bin',np.float32).reshape(-1,2)
nn=np.zeros_like(P); fn=np.cross(P[I[:,1]]-P[I[:,0]],P[I[:,2]]-P[I[:,0]])
for k in range(3): np.add.at(nn,I[:,k],fn)
nn/=np.maximum(np.linalg.norm(nn,axis=1,keepdims=True),1e-12)
top=P[:,1].max(); eye=json.load(open(W+'ada-meta.json'))['J']['FACIAL_L_EyelidUpperA'][1]; H=top-eye
# attaccatura: linea sulla fronte, tempie davanti all'orecchio, nuca
x,y,z=P.T; zc=z-(P[y>eye][:,2].max()+P[y>eye][:,2].min())/2; hr=P[y>eye][:,2].max()-(P[y>eye][:,2].max()+P[y>eye][:,2].min())/2
f=np.clip(zc/hr,-1,1); line=np.interp(f,[-1,-.45,-.12,.12,.38,.62,.85,1],[eye-.055,eye-.045,eye-.012,eye-.004,eye+.028,eye+.056,eye+.064,eye+.066])
line=line-.012*np.clip((np.abs(x)-.05)/.02,0,1)*(f>.3)
ok=(y>line)&(np.abs(x)<.088); tri=I[ok[I].all(1)]
ar=np.linalg.norm(np.cross(P[tri[:,1]]-P[tri[:,0]],P[tri[:,2]]-P[tri[:,0]]),axis=1); t=tri[rng.choice(len(tri),N,p=ar/ar.sum())]
a=rng.random((N,2)); a[a.sum(1)>1]=1-a[a.sum(1)>1]; b=np.c_[1-a.sum(1),a]; X=(P[t]*b[...,None]).sum(1); n=(nn[t]*b[...,None]).sum(1); n/=np.linalg.norm(n,axis=1,keepdims=True)
# ombra del cuoio capelluto e base delle sopracciglia dipinte nella pelle, senza bordi netti
from PIL import ImageDraw
def paint(mask,blur):
  S=1024; im=Image.new('L',(S,S)); dr=ImageDraw.Draw(im); m=mask[I].mean(1)
  for t3,v in zip(I[m>.02],m[m>.02]): dr.polygon([tuple(q) for q in uv[t3]*S],fill=int(255*min(v,1)))
  return np.asarray(im.filter(ImageFilter.GaussianBlur(blur))).astype(float)[...,None]/255
scalp=np.clip((y-line)/.012+.2,0,1)*(np.abs(x)<.092)
eb=np.fromfile(w+'-eb2.bin',np.float32).reshape(-1,3); db=cKDTree(eb).query(P)[0]; brow=np.clip(1-db/.0022,0,1)*(y>eye+.004)
sk=np.asarray(Image.open(W+'pelle-viso.png').convert('RGB')).astype(float); hc=np.array([58,40,29.])
a1=paint(scalp,5)*.86; a2=paint(brow,2.5)*.38; sk=sk*(1-a1)+hc*a1; sk=sk*(1-a2)+(hc+18)*a2; Image.fromarray(sk.astype(np.uint8)).save(W+'pelle-viso-c.png')
part=.012; side=np.where(X[:,0]>part,1.,-1.); ST=22; step=LEN/ST*rng.uniform(.86,1.03,N)[:,None]
clump=cKDTree(X[:420]).query(X)[1]; cr=rng.normal(size=(420,3)); ph=rng.random(420)*6.28; layer=rng.random(N)**1.1*.017+.003
g=np.array([0,-1.,0]); front=np.clip((X[:,2]-.02)/.06,0,1)
comb=np.c_[side*1.0,np.full(N,-.15),-.35-.5*front]; comb/=np.linalg.norm(comb,axis=1,keepdims=True)
d=n*.55+comb*.8; d/=np.linalg.norm(d,axis=1,keepdims=True); CP=np.fromfile(w+'-cp.bin',np.float32).reshape(-1,3).astype(float); CN=np.fromfile(w+'-cn.bin',np.float32).reshape(-1,3).astype(float); print('stoffa',CP.min(0),CP.max(0)); PA,NA=np.r_[P,CP],np.r_[nn,CN]; tree=cKDTree(PA); Q=[X-n*.001]; cur=X.copy(); vol=layer[:,None]
for s in range(ST):
  u=s/ST; cx=cur-np.array([0,eye,0]); low=np.clip((eye+.05-cur[:,1])/.07,0,1)[:,None]
  want=comb*(1-low)+g*(.35+1.5*low)+np.c_[-side*.22*np.clip((eye-.09-cur[:,1])/.05,0,1),np.zeros(N),np.zeros(N)]
  d=d*.62+want*.38; tip=u**1.5
  d+=np.c_[np.sin(ph[clump]+s*.42),np.zeros(N),np.cos(ph[clump]*1.7+s*.37)]*.075*np.clip(u*2,0,1)
  # sulla testa la ciocca segue la superficie, poi cade per gravità
  dist,j=tree.query(cur); m=NA[j]; h=((cur-PA[j])*m).sum(1,keepdims=True); on=np.clip((cur[:,1:2]-(eye-.035))/.05,0,1)
  dn=(d*m).sum(1,keepdims=True); d=d-m*dn*on*(1. if s>1 else .3)-m*np.clip(h-vol-.004,0,.03)*14*on
  d/=np.linalg.norm(d,axis=1,keepdims=True); cur=cur+d*step
  cur+=(cur[clump]-cur)*.055*np.clip(u*2.2,0,1)   # le ciocche si chiudono verso la punta
  for _ in range(2):
    dist,j=tree.query(cur); m=NA[j]; h=((cur-PA[j])*m).sum(1,keepdims=True); body=np.clip((eye-.15-cur[:,1])/.03,0,1)[:,None]
    need=vol+.004+body*.004; cur=cur+m*np.maximum(need-h,0)*(dist[:,None]<.05)
    # niente capelli davanti al viso
    inface=(cur[:,2]>.035)&(np.abs(cur[:,0])<.066)&(cur[:,1]<eye+.03)&(cur[:,1]>eye-.13); cur[inface,0]+=(side*.066-cur[:,0])[inface]*.6
  Q.append(cur.copy())
Q=np.stack(Q,1); M=ST+1
for _ in range(2): Q[:,1:-1]=.5*Q[:,1:-1]+.25*(Q[:,:-2]+Q[:,2:])
T=np.gradient(Q,axis=1); T/=np.maximum(np.linalg.norm(T,axis=2,keepdims=True),1e-9); _,j=tree.query(Q.reshape(-1,3)); O=NA[j].reshape(Q.shape)
for _ in range(3): O[:,1:-1]=(O[:,:-2]+O[:,1:-1]+O[:,2:])/3
O=O+rng.normal(size=(N,1,3))*.35; S=np.cross(T,O); S/=np.maximum(np.linalg.norm(S,axis=2,keepdims=True),1e-9); O=np.cross(S,T)
wd=.00105*rng.uniform(.7,1.3,(N,1,1))*np.interp(np.arange(M)/ST,[0,.08,.7,1],[.6,1,1,.12])[None,:,None]
V=np.stack([Q-S*wd,Q+S*wd],2).reshape(-1,3); NO=np.stack([O-S*.55,O+S*.55],2).reshape(-1,3); NO/=np.linalg.norm(NO,axis=1,keepdims=True)
b0=(np.arange(N)[:,None]*M+np.arange(ST)[None])*2; b0=b0.ravel(); F=np.stack([b0,b0+1,b0+2,b0+1,b0+3,b0+2],1).reshape(-1)
c=(rng.uniform(.8,1.3,(N,1))*rng.uniform(.85,1.15,420)[clump][:,None]*np.interp(np.arange(M)/ST,[0,.15,1],[.6,1,1.25])[None]); C=np.repeat(c.reshape(-1),2); C=np.stack([C,C**1.04,C**1.1],1)
# sopracciglia e ciglia: peli singoli, corti, che seguono la pelle
def hairs(X,D0,nr,ln,curl,wd0,st=5):
  q=[X+nr*.0002]; dd=D0.copy(); c0=X.copy()
  for s in range(st):
    dd=dd+curl; dd/=np.linalg.norm(dd,axis=1,keepdims=True); c0=c0+dd*ln[:,None]/st; q.append(c0+nr*.0004)
  q=np.stack(q,1); m=st+1; n0=len(X); t=np.gradient(q,axis=1); t/=np.linalg.norm(t,axis=2,keepdims=True); s_=np.cross(t,nr[:,None]); s_/=np.maximum(np.linalg.norm(s_,axis=2,keepdims=True),1e-9)
  ww=wd0*np.interp(np.arange(m)/st,[0,.4,1],[.8,1,.1])[None,:,None]; v=np.stack([q-s_*ww,q+s_*ww],2).reshape(-1,3); o=np.repeat(nr[:,None],m*2,1).reshape(-1,3)
  b0=((np.arange(n0)[:,None]*m+np.arange(st)[None])*2).ravel(); return v,o,np.stack([b0,b0+1,b0+2,b0+1,b0+3,b0+2],1).reshape(-1)
def seed(mask,n):
  m=mask[I].mean(1); k=m>.08; ti=I[k]; ar=np.linalg.norm(np.cross(P[ti[:,1]]-P[ti[:,0]],P[ti[:,2]]-P[ti[:,0]]),axis=1)*m[k]; t=ti[rng.choice(len(ti),n,p=ar/ar.sum())]
  a=rng.random((n,2)); a[a.sum(1)>1]=1-a[a.sum(1)>1]; b=np.c_[1-a.sum(1),a]; nr=(nn[t]*b[...,None]).sum(1); return (P[t]*b[...,None]).sum(1),nr/np.linalg.norm(nr,axis=1,keepdims=True)
parts=[(V,NO,C,F)]
X,nr=seed(brow,620); sd=np.sign(X[:,0]); ax=np.abs(X[:,0]); lo_,hi_=np.percentile(ax,[3,97]); g=np.clip((ax-lo_)/(hi_-lo_),0,1)
dr=np.c_[sd*(.35+.65*np.clip(g*2.2,0,1)),.95-1.25*g,np.zeros(len(X))]+rng.normal(size=(len(X),3))*.13; dr-=nr*(dr*nr).sum(1,keepdims=True); dr/=np.linalg.norm(dr,axis=1,keepdims=True)
v,o,f_=hairs(X,dr,nr,rng.uniform(.005,.0085,len(X))*(1-.35*g),-nr*.10+np.c_[np.zeros(len(X)),-.05*np.ones(len(X)),np.zeros(len(X))],.00016); parts.append((v,o,np.full_like(v,.38),f_))
LA=np.fromfile(W+'ada-6-pos.bin',np.float32).reshape(-1,3).astype(float)+np.fromfile(w+'-6-d.bin',np.float32).reshape(-1,3); dl,_=cKDTree(P).query(LA); R=LA[(dl<.0008)]
for sg in (1,-1):
  E=R[np.sign(R[:,0])==sg]; cx_=np.median(E[:,0]); hw=np.ptp(E[:,0])/2; my=np.interp(E[:,0],np.sort(E[:,0])[[0,-1]],[np.median(E[:,1])]*2)
  for up in (1,-1):
    B=E[(E[:,1]-my)*up>.0005]; n_=120 if up>0 else 42; X=B[rng.integers(0,len(B),n_)]+rng.normal(size=(n_,3))*.0003; lat=(X[:,0]-cx_)/hw
    D1=np.c_[lat*.55,np.full(n_,.12 if up>0 else -.35),np.ones(n_)]+rng.normal(size=(n_,3))*.08; D1/=np.linalg.norm(D1,axis=1,keepdims=True); nr=np.tile([0,.6*up,.8],(n_,1))
    ln=(.0095 if up>0 else .0048)*(1-.35*np.abs(lat-.25*sg))*rng.uniform(.75,1.1,n_)
    v,o,f_=hairs(X,D1,nr,ln,np.tile([0,.30*up,-.05],(n_,1)),.00014,6); parts.append((v,o,np.full_like(v,.12),f_)); print('ciglia',sg,up,len(B))
fp=parts[1:]; off=np.cumsum([0]+[len(p[0]) for p in fp])
np.concatenate([p[0] for p in fp]).astype(np.float32).tofile(w+'-fv.bin'); np.concatenate([p[1] for p in fp]).astype(np.float32).tofile(w+'-fn.bin'); np.concatenate([p[2] for p in fp]).astype(np.float32).tofile(w+'-fc.bin'); np.concatenate([p[3]+off[i] for i,p in enumerate(fp)]).astype(np.uint32).tofile(w+'-ff.bin')
V.astype(np.float32).tofile(w+'-sv.bin'); NO.astype(np.float32).tofile(w+'-sn.bin'); np.clip(C,0,1.4).__truediv__(1.4).astype(np.float32).tofile(w+'-sc.bin'); F.astype(np.uint32).tofile(w+'-sf.bin'); print(len(V),len(F)//3)
