# capelli a ciocche: ogni acconciatura è una ricetta (lunghezza, direzione, onda, raccolto). Le radici stanno
# sul cuoio capelluto, le ciocche seguono la testa e cadono senza entrare in viso, collo e vestiti.
# uso: python3 hairstyles.py <base ada|bo> <prefisso forma> <uomo|donna> <stile...>
import numpy as np,sys,json
from scipy.spatial import cKDTree
W='/tmp/work/'; base,w,sex=sys.argv[1:4]
STY=dict(
 lunghi=dict(n=15000,len=.42,part=.012),
 mossi=dict(n=14000,len=.36,part=-.02,wave=.98,freq=.40,vol=1.5),
 ricci=dict(n=13000,len=.26,part=.0,wave=1.5,freq=1.25,vol=2.2,clump=.12),
 caschetto=dict(n=14000,len=.225,part=.018,turn=.5),
 frangia=dict(n=15000,len=.26,part=.0,fringe=.066),
 coda=dict(n=14000,len=.46,tie=(0,.018,-.112)),
 chignon=dict(n=13000,len=.20,tie=(0,.02,-.105),bun=.036),
 medi=dict(n=14000,len=.16,part=.02,back=.6,vol=1.1),
 corti=dict(n=13000,len=.055,short=1,back=-.25,side=.5,vol=1.),
 ciuffo=dict(n=13000,len=.085,short=1,back=.9,side=.35,vol=1.5,fade=.35),
 indietro=dict(n=13000,len=.12,back=1.6,part=None,vol=.8,fade=.6),
 cortissimi=dict(n=17000,len=.016,short=1,back=-.4,side=.2,vol=.6,stand=.5),
 afro=dict(n=15000,len=.055,short=1,stand=1.2,wave=2.6,freq=1.9,vol=3,clump=.0),
)
P=(np.fromfile(W+f'{base}-0-pos.bin',np.float32)+np.fromfile(w+'-0-d.bin',np.float32)).reshape(-1,3).astype(float); I=np.fromfile(W+f'{base}-0-idx.bin',np.uint32).reshape(-1,3)
_,wid=np.unique(np.round(P,6),axis=0,return_inverse=True); wid=wid.ravel(); nn=np.zeros((wid.max()+1,3)); fn=np.cross(P[I[:,1]]-P[I[:,0]],P[I[:,2]]-P[I[:,0]])
for k in range(3): np.add.at(nn,wid[I[:,k]],fn)
nn/=np.maximum(np.linalg.norm(nn,axis=1,keepdims=True),1e-12); nn=nn[wid]
J=json.load(open(W+base+'-meta.json'))['J']; up=P[P[:,1]>J['FACIAL_L_EyelidUpperA'][1]+.03]; eye=J['FACIAL_L_EyelidUpperA'][1]+(np.fromfile(w+'-3-d.bin',np.float32).reshape(-1,3)[:,1].mean()); top=P[:,1].max(); K=(top-eye)/.113
cz=(up[:,2].max()+up[:,2].min())/2; hr=(up[:,2].max()-up[:,2].min())/2; hx=np.abs(up[:,0]).max()
def hairline(P,men=sex=='uomo'):
  f=np.clip((P[:,2]-cz)/hr,-1,1); v=[-.055,-.045,-.012,-.004,.028,.056,.064,.066]
  if men: v=[-.060,-.050,-.014,-.006,.030,.064,.070,.067]
  l=eye+K*np.interp(f,[-1,-.45,-.12,.12,.38,.62,.85,1],v)-K*.012*np.clip((np.abs(P[:,0])-.05)/.02,0,1)*(f>.3)
  # leggera irregolarità: una linea perfetta sembra una parrucca
  return l+K*(.0022*np.sin(P[:,0]*410)+.0016*np.sin(P[:,0]*930+1.3))
CP=np.fromfile(w+'-cp.bin',np.float32).reshape(-1,3).astype(float); CN=np.fromfile(w+'-cn.bin',np.float32).reshape(-1,3).astype(float)
PA,NA=np.r_[P,CP],np.r_[nn,CN]; tree=cKDTree(PA)
unit=lambda v:v/np.maximum(np.linalg.norm(v,axis=-1,keepdims=True),1e-9)
def grow(name,o):
  rng=np.random.default_rng(7); N=o['n']; h=P[:,1]-hairline(P); near=np.abs(P[:,0])<hx+.004
  # le radici si diradano nei 7 mm dell'attaccatura
  ok=(h>-.003*K)&near&(P[:,2]>cz-hr*1.3); t=I[ok[I].all(1)]; ar=np.linalg.norm(np.cross(P[t[:,1]]-P[t[:,0]],P[t[:,2]]-P[t[:,0]]),axis=1); t=t[rng.choice(len(t),int(N*1.35),p=ar/ar.sum())]
  a=rng.random((len(t),2)); a[a.sum(1)>1]=1-a[a.sum(1)>1]; b=np.c_[1-a.sum(1),a]; X=(P[t]*b[...,None]).sum(1); n=unit((nn[t]*b[...,None]).sum(1))
  hh=(X[:,1]-hairline(X))/K; keep=rng.random(len(X))<np.clip((hh+.003)/.009,.0,1)**.8; X,n,hh=X[keep][:N],n[keep][:N],hh[keep][:N]; N=len(X); edge=np.clip(hh/.012,0,1)
  part=o.get('part',.0); side=np.where(X[:,0]>(part or 0)+rng.normal(size=N)*.0012,1.,-1.); ST=o.get('st',10 if o.get('short') else 22); L=o['len']*(.55+.45*edge)*rng.uniform(.84,1.04,N)
  if 'fade' in o: L*=1-o['fade']*np.clip((eye+.065*K-X[:,1])/(.07*K),0,1)
  front=np.clip((X[:,2]-cz)/hr,-1,1)
  if o.get('fringe'): fr=(front>.45)&(np.abs(X[:,0])<.058); L[fr]=o['fringe']*rng.uniform(.93,1.03,fr.sum())
  else: fr=np.zeros(N,bool)
  step=(L/ST)[:,None]; nc=max(200,N//34); cl=cKDTree(X[:nc]).query(X)[1]; ph=rng.random(nc)*6.283; vol=((rng.random(N)**1.1*.015+.002)*o.get('vol',1)*(.25+.75*edge))[:,None]
  if o.get('short'): comb=np.c_[np.clip(X[:,0]/.05,-1,1)*o.get('side',.3),np.full(N,-.25),-o.get('back',0)*np.ones(N)]
  elif 'tie' in o: comb=None
  else: comb=np.c_[side*(1.0 if part is not None else .0),np.full(N,-.15),-.35-.5*np.clip(front,0,1)-o.get('back',0)]
  if comb is not None: comb[fr]=[0,-.3,1.2]; comb=unit(comb)
  tie=None
  if 'tie' in o: tie=np.array([o['tie'][0],eye+o['tie'][1]*K,min(up[:,2].min()-.012,cz+o['tie'][2]*1.0)])
  d=unit(n*(.55 if not o.get('stand') else 1.2)+(comb if comb is not None else unit(tie-X))*.8); cur=X.copy(); Q=[X-n*.001]; done=np.zeros(N,bool); tb=np.zeros(N); wv,fq=o.get('wave',.0),o.get('freq',.62); G=np.array([0,-1.,0]); vol0=vol
  for s in range(ST):
    u=s/ST; low=np.clip((eye+.05*K-cur[:,1])/.07,0,1)[:,None]
    if tie is not None:
      to=tie-cur; dt=np.linalg.norm(to,axis=1); hit=(dt<.017)&~done; done|=hit; tb+=done
      dirt=unit(to); fall=np.c_[np.sin(ph[cl])*.13,-np.ones(N),-.55*np.exp(-tb*.35)+.10*np.cos(ph[cl])]
      if o.get('bun'):
        r=cur-(tie+[0,0,-.022]); e1=unit(np.cross(np.c_[np.sin(ph[cl]),np.cos(ph[cl]),np.zeros(N)],r)); fall=e1-unit(r)*np.clip((np.linalg.norm(r,axis=1)-o['bun']*rng.uniform(.75,1,N))/.01,-1,1)[:,None]
      want=np.where(done[:,None],unit(fall),dirt)
    else:
      want=comb*(1-low)+G*(.35+1.5*low)*(0.25 if o.get('short') else 1)+np.c_[-side*.22*np.clip((eye-.09-cur[:,1])/.05,0,1)*(1+3*o.get('turn',0)*np.clip(u*2-1,0,1)),np.zeros(N),np.zeros(N)]
      if o.get('stand'): want=want*.35+n*o['stand']
      want[fr]=[0,-1,.05] if u>.28 else [0,.1,1.]
    d=d*.62+want*.38
    amp=.075+wv*.42*np.clip(u*2.2,0,1)
    d+=np.c_[np.sin(ph[cl]+s*fq*(1+wv)),np.zeros(N),np.cos(ph[cl]*1.7+s*fq*(1+wv)*.95)]*(amp*np.clip(u*2,.0 if not o.get('short') else .4,1) if np.ndim(amp)==0 else amp)
    if wv>1: d+=np.c_[np.zeros(N),np.cos(ph[cl]*2.3+s*fq*2.1),np.zeros(N)]*wv*.25
    dist,j=tree.query(cur); m=NA[j]; hgt=((cur-PA[j])*m).sum(1,keepdims=True); on=np.clip((cur[:,1:2]-(eye-.035))/.05,0,1)
    if o.get('stand'): on=on*.0
    if tie is not None: on=on*(~done)[:,None]
    if o.get('short'): on=on*.8
    vv=vol if not o.get('short') else vol*(.3+1.1*u)
    dn=(d*m).sum(1,keepdims=True); d=d-m*dn*on*(1. if s>1 else .3)-m*np.clip(hgt-vv-.004,0,.03)*14*on
    d=unit(d); cur=cur+d*step
    cur+=(cur[cl]-cur)*o.get('clump',.055)*np.clip(u*2.2,0,1)
    for _ in range(2):
      dist,j=tree.query(cur); m=NA[j]; hgt=((cur-PA[j])*m).sum(1,keepdims=True); body=np.clip((eye-.15-cur[:,1])/.03,0,1)[:,None]
      need=(np.minimum(vv,.006*(1-.6*u)) if tie is not None else vv)+(.0015 if o.get('short') else .004)*min(1,.3+u*3)+body*.004; cur=cur+m*np.maximum(need-hgt,0)*(dist[:,None]<.05)
      f=(cur[:,2]>.035)&(np.abs(cur[:,0])<.066)&(cur[:,1]<eye+.03)&(cur[:,1]>eye-.13)&~fr&(X[:,1]<9) if not o.get('short') else np.zeros(N,bool); cur[f,0]+=(side*.066-cur[:,0])[f]*.6
    Q.append(cur.copy())
  Q=np.stack(Q,1); M=ST+1
  if wv<1:
    for _ in range(2): Q[:,1:-1]=.5*Q[:,1:-1]+.25*(Q[:,:-2]+Q[:,2:])
  T=unit(np.gradient(Q,axis=1)); _,j=tree.query(Q.reshape(-1,3)); O=NA[j].reshape(Q.shape)
  if tie is not None: ax=Q-np.array([tie[0],0,tie[2]-.012]); ax[...,1]=0; k=np.clip((np.linalg.norm(X-tie,axis=1)[:,None]*0+np.linspace(0,1,M)[None]-.45)*4,0,1)[...,None]; O=unit(O*(1-k)+unit(ax)*k)
  for _ in range(3): O[:,1:-1]=(O[:,:-2]+O[:,1:-1]+O[:,2:])/3
  O=O+rng.normal(size=(N,1,3))*.35; S=unit(np.cross(T,O)); O=np.cross(S,T)
  wd=o.get('w',.00105 if not o.get('short') else .00062)*rng.uniform(.7,1.3,(N,1,1))*(.45+.55*edge)[:,None,None]*np.interp(np.arange(M)/ST,[0,.08,.7,1],[.5,1,1,.12])[None,:,None]
  c=rng.uniform(.8,1.3,N)*rng.uniform(.85,1.15,nc)[cl]; save(name,Q,O,c,wd[:,min(3,M-1),0]); 
  V=np.stack([Q-S*wd,Q+S*wd],2).reshape(-1,3); NO=unit(np.stack([O-S*.55,O+S*.55],2)).reshape(-1,3); b0=((np.arange(N)[:,None]*M+np.arange(ST)[None])*2).ravel(); F=np.stack([b0,b0+1,b0+2,b0+1,b0+3,b0+2],1).reshape(-1)
  C=np.repeat((c[:,None]*np.interp(np.arange(M)/ST,[0,.15,1],[.65,1,1.25])[None]).reshape(-1),2); C=np.clip(np.stack([C,C**1.04,C**1.1],1),0,1.4)/1.4
  p=f'{W}out/{sex}-{name}'; V.astype(np.float32).tofile(p+'-v.bin'); NO.astype(np.float32).tofile(p+'-n.bin'); C.astype(np.float32).tofile(p+'-c.bin'); F.astype(np.uint32).tofile(p+'-f.bin'); print(name,N,M,'' if tie is None else done.mean())
def save(name,Q,O,c,wd):
  # solo la linea di ogni ciocca: il nastro lo costruisce l'app. Ordine mescolato: la versione leggera prende le prime
  import gzip
  N,M=Q.shape[:2]; o=np.random.default_rng(1).permutation(N); Q,O,c,wd=Q[o],O[o],c[o],wd[o]; lo,hi=Q.reshape(-1,3).min(0),Q.reshape(-1,3).max(0)
  q=np.round((Q-lo)/(hi-lo)*16383).astype(np.int32); dq=np.concatenate([q[:,:1],np.diff(q,axis=1)],1).astype('<i2'); on=np.round(O*127).astype(np.int8)
  H=json.dumps(dict(n=N,m=M,lo=lo.tolist(),hi=hi.tolist())).encode(); H+=b' '*((-len(H)-4)%4)
  raw=np.uint32(len(H)).tobytes()+H+np.transpose(dq,(1,2,0)).tobytes()+np.transpose(on,(1,2,0)).tobytes()+np.clip(c*150,0,255).astype(np.uint8).tobytes()+np.clip(wd*1e5,1,255).astype(np.uint8).tobytes()
  open(f'{W}out/{sex}-{name}.ciocche','wb').write(gzip.compress(raw,9))
def lashes():
  rng=np.random.default_rng(5); LA=(np.fromfile(W+f'{base}-6-pos.bin',np.float32)+np.fromfile(w+'-6-d.bin',np.float32)).reshape(-1,3).astype(float); dl,_=cKDTree(P).query(LA); R=LA[dl<.0009]; QQ=[];OO=[]; st=7
  for sg in (1,-1):
    E=R[np.sign(R[:,0])==sg]; cx_=(E[:,0].min()+E[:,0].max())/2; hw=np.ptp(E[:,0])/2; my=np.median(E[:,1])
    for up,n_ in ((1,190 if sex=='donna' else 130),(-1,80 if sex=='donna' else 60)):
      # radici a passo regolare lungo il bordo, non a caso: così non si formano ciuffi
      B=E[(E[:,1]-my)*up>.0004]; B=B[np.argsort(B[:,0])]; at=(np.arange(n_)+rng.uniform(.15,.85,n_))/n_; at=.04+.92*at; g=np.linspace(B[0,0],B[-1,0],26); mid=(g[1:]+g[:-1])/2; kn=np.array([B[np.argsort(np.abs(B[:,0]-m))[:6]].mean(0) for m in mid]); xs=B[0,0]+at*(B[-1,0]-B[0,0]); X=np.stack([xs]+[np.interp(xs,mid,kn[:,k]) for k in (1,2)],1)
      X=B[cKDTree(B).query(X)[1]]*.35+X*.65+rng.normal(size=(n_,3))*np.array([.0001,.00008,.0002]); lat=(X[:,0]-cx_)/hw; d=unit(np.c_[lat*.62,np.full(n_,-.10 if up>0 else -.42),np.ones(n_)]+rng.normal(size=(n_,3))*.045); ln=((.0098 if sex=='donna' else .0070) if up>0 else .0040)*(1-.45*np.clip(np.abs(lat-.25*sg),0,1)**1.5)*rng.uniform(.75,1.05,n_); c=X.copy(); q=[c.copy()]
      for s in range(st): d=unit(d+[0,(.30 if up>0 else .02),-.03]); c=c+d*ln[:,None]/st; q.append(c.copy())
      QQ.append(np.stack(q,1)); OO.append(np.tile(unit(np.array([0,.75*up,.65])),(n_,st+1,1)))
  Q=np.concatenate(QQ); O=np.concatenate(OO); save('ciglia',Q,O,np.full(len(Q),.15),np.full(len(Q),.00008)); print('ciglia',len(Q))
def beard():
  # barba e baffi pelo per pelo: più lunga sul mento, corta sulle guance, i baffi scendono di lato verso gli angoli della bocca.
  # la lunghezza è quella massima: l'app la accorcia con il cursore
  from PIL import Image
  import gzip
  rng=np.random.default_rng(11); hd=json.loads(gzip.decompress(open(f'{W}out/{sex}.viso','rb').read())[4:].split(b'}')[0]+b'}'); mo=hd['mouth']; UV=np.fromfile(W+f'{base}-0-uv.bin',np.float32).reshape(-1,2)
  M=np.asarray(Image.open(f'{W}out/{sex}-maschera.webp').convert('RGB').resize((512,512),Image.BOX)).astype(float)[...,2]/255
  c=P[I].mean(1); ar=np.linalg.norm(np.cross(P[I[:,1]]-P[I[:,0]],P[I[:,2]]-P[I[:,0]]),axis=1); ok=(c[:,1]<mo[1]+.06)&(c[:,1]>mo[1]-.09)&(c[:,2]>eyez-.14); T_=I[ok]; ar=ar[ok]
  t=T_[rng.choice(len(T_),300000,p=ar/ar.sum())]; a=rng.random((len(t),2)); f=a.sum(1)>1; a[f]=1-a[f]; b=np.c_[1-a.sum(1),a][...,None]; X=(P[t]*b).sum(1); n=unit((nn[t]*b).sum(1)); q=(UV[t]*b).sum(1); ix=np.clip((q*512).astype(int),0,511)
  x,y=np.abs(X[:,0]),X[:,1]-mo[1]
  lt=np.interp(x,[0,.005,.011,.021,.030,.036],[.0128,.0143,.0145,.0128,.0095,.0045]); lb=np.interp(x,[0,.012,.022,.030,.036],[-.0165,-.0165,-.0135,-.009,-.0045]); lip=np.clip(np.minimum(lt-y,y-lb)/.0012+1,0,1)*(x<.036)
  mous=np.clip((y-lt)/.0012,0,1)*np.clip((np.interp(x,[0,.008,.018,.028,.040],[.0195,.0235,.022,.020,.012])-y)/.003,0,1)*np.clip((.042-x)/.008,0,1)*np.clip((n[:,2]+.05)/.2,0,1)*np.clip(.35+x/.004,0,1)
  # ai lati della bocca i baffi si uniscono alla barba
  giu=np.clip((.0055-np.abs(x-(.0385+.10*np.clip(-y,0,.02))))/.002,0,1)*np.clip((.011-y)/.004,0,1)*np.clip((y+.034)/.004,0,1)*.42*(n[:,2]>-.2)
  den=np.maximum(np.clip(M[ix[:,1],ix[:,0]]*1.35-.08,0,1),np.maximum(mous,giu))*(1-lip); den*=1-.6*np.clip((.012-np.abs(x-.019))/.006,0,1)*np.clip((y+.030)/.004,0,1)*np.clip((-.014-y)/.004,0,1)
  den=np.clip(den,0,1); k=rng.random(len(X))<den**1.15*np.where(mous>.1,.85,np.where(giu>.1,.55,.30)); X,n,x,y,mous,den=[v[k][:10500] for v in (X,n,x,y,mous,den)]; N=len(X); ms=mous>.1; st=7
  chin=np.clip(1-x/.05,0,1)*np.clip((-.012-y)/.02,0,1); L=(.0065+.0125*chin)*rng.uniform(.6,1.12,N)*(.45+.55*np.clip(den*1.4,0,1)); L[ms]=(.0095*rng.uniform(.7,1.1,N))[ms]
  sd=np.sign(X[:,0]); nc=N//9; cl=cKDTree(X[:nc]).query(X)[1]; ph=rng.random(nc)*6.283
  comb=np.c_[sd*.10*(1-chin)-sd*.25*chin*np.clip(x/.03,0,1),-np.ones(N),.05+.25*chin]; comb[ms]=np.c_[sd*np.clip(x/.010,.15,1)*.95,-.75*np.ones(N),.10*np.ones(N)][ms]; comb=unit(comb+rng.normal(size=(N,3))*.20)
  d=unit(n*.75+comb*.75); cur=X-n*.0004; Q=[cur.copy()]
  for s in range(st):
    d=unit(d*.72+comb*.28+np.c_[np.sin(ph[cl]+s*.8),np.zeros(N),np.cos(ph[cl]*1.7+s*.7)]*.09); cur=cur+d*(L/st)[:,None]; cur+=(cur[cl]-cur)*.03*(s/st)
    _,j=tree.query(cur); h_=((cur-PA[j])*NA[j]).sum(1); cur+=NA[j]*np.maximum(.0004+.0016*min(1,s/3)*rng.uniform(.5,1.2,N)-h_,0)[:,None]; Q.append(cur.copy())
  Q=np.stack(Q,1); O=np.repeat(n[:,None],st+1,1)+rng.normal(size=(N,1,3))*.4; O=unit(O); save('barba',Q,O,rng.uniform(.75,1.35,N)*rng.uniform(.85,1.15,nc)[cl],np.full(N,.00013)*rng.uniform(.7,1.25,N)); print('barba',N,ms.sum())
if __name__=='__main__':
  eyez=J['FACIAL_L_EyelidUpperA'][2]
  if 'barba' in sys.argv: beard(); sys.exit()
  lashes()
  if 'ciglia' in sys.argv: sys.exit()
  for s in (sys.argv[4:] or STY): grow(s,STY[s])
