# corpo intero e abiti per donna e uomo. Ogni capo si descrive rispetto al corpo sotto (osso, posizione lungo
# l'osso, distanza dalla pelle) e si riveste sull'altro corpo. Alcuni capi nascono accorciandone altri; la gonna è generata.
# uso: python3 garments.py
import numpy as np,json,gzip,sys
from scipy.spatial import cKDTree
from scipy.sparse import coo_matrix
from PIL import Image
A='/tmp/work/ab/'; W='/tmp/work/'; OUT=W+'out/'
unit=lambda v:v/np.maximum(np.linalg.norm(v,axis=-1,keepdims=True),1e-9)
import os,pickle
GREZZI=os.path.exists(A+'ada.json')  # maglie MetaHuman originali: non stanno nel repository, servono solo a rifare corpo, scarpe e capi aderenti
RIG={}
for b in ('ada','bo','bruce') if GREZZI else ():
  m=json.load(open(A+b+'.json')); RIG[b]=dict(B={k:np.array(v).reshape(4,4).T for k,v in m['bones'].items()},parts=m['parts'])
if GREZZI: RIG['ada0'],RIG['bruce0']=RIG['ada'],RIG['bruce']
NEW=pickle.load(open(W+'ossa.pkl','rb')) if os.path.exists(W+'ossa.pkl') else {}
for b in NEW: RIG[b]=dict(B=NEW[b]['B'],parts=RIG[b]['parts'] if GREZZI else [])   # corpo dalla scansione, con le ossa spostate dentro (ossa.py)
jp=lambda b,n:RIG[b]['B'][n][:3,3]
SEG=['torso']+[s+x for x in ('_l','_r') for s in ('arm','fore','hand','thigh','calf','foot')]
END={'arm':('upperarm','lowerarm'),'fore':('lowerarm','hand'),'thigh':('thigh','calf'),'calf':('calf','foot'),'foot':('foot','ball')}
def frame(b,s):
  if s=='torso': a,c=jp(b,'pelvis'),jp(b,'neck_01')
  else:
    k,x=s.rsplit('_',1)
    if k=='hand': a=jp(b,'hand_'+x); c=a+(jp(b,'hand_'+x)-jp(b,'lowerarm_'+x))*.36
    else: a,c=jp(b,END[k][0]+'_'+x),jp(b,END[k][1]+'_'+x)
  L=np.linalg.norm(c-a); d=(c-a)/L; z=np.array([0,0,1.]) if not s.startswith('foot') else np.array([0,1.,0]); e1=unit(z-d*(z@d)); e2=np.cross(d,e1)*(-1 if s.endswith('_r') else 1); return a,d,e1,e2,L
FR={b:{s:frame(b,s) for s in SEG} for b in RIG}
def segof(j):
  x=j[-2:]
  if j.startswith('upperarm'): return 'arm'+x
  if j.startswith('lowerarm'): return 'fore'+x
  if j.startswith(('hand','thumb','index','middle','ring','pinky')): return 'hand'+x
  if j.startswith('thigh'): return 'thigh'+x
  if j.startswith('calf'): return 'calf'+x
  if j.startswith(('foot','ball')): return 'foot'+x
  return 'torso'
def load(b,i):
  r=lambda k,t,n:np.fromfile(f'{A}{b}{i}-{k}',t).reshape(-1,n); p=RIG[b]['parts'][i]
  o=dict(P=r('p.f',np.float32,3).astype(float),N=r('n.f',np.float32,3).astype(float),U=r('u.f',np.float32,2).astype(float),I=r('i.u',np.uint32,3).astype(int),J=r('j.u',np.uint32,4).astype(int),W=r('w.f',np.float32,4).astype(float),names=p['joints'],rig=b if b=='bo' else b+'0')
  S=np.zeros((len(o['P']),len(SEG))); si=np.array([SEG.index(segof(n)) for n in o['names']])
  for k in range(4): np.add.at(S,(np.arange(len(S)),si[o['J'][:,k]]),o['W'][:,k])
  o['S']=S/S.sum(1,keepdims=True); return o
def loc(b,s,P):
  a,d,e1,e2,L=FR[b][s]; q=P-a; t=q@d; x,y=q@e1,q@e2; return t/L,np.hypot(x,y),np.arctan2(y,x)
NT,NA=60,36; TT=np.linspace(-.6,1.5,NT)
def table(b,parts,s,mode='mean'):
  T=np.full((NT,NA),np.nan); pts=[]
  for g in parts:
    k=g['S'][:,SEG.index(s)]>.5; pts.append(np.c_[loc(b,s,g['P'][k])])if k.any() else 0
  pts=[p if p.shape[1]==3 else p.T for p in pts]
  if sum(map(len,pts))<60: return None
  q=np.concatenate(pts); L=FR[b][s][4]; r0=np.median(q[:,1]); f=lambda t,a:np.c_[t*L,np.cos(a)*r0,np.sin(a)*r0]; tr=cKDTree(f(q[:,0],q[:,2])); ang=(np.arange(NA)+.5)/NA*2*np.pi-np.pi; g=np.array(np.meshgrid(TT,ang,indexing='ij')); d,j=tr.query(f(g[0].ravel(),g[1].ravel()),k=6); w=1/(d+.004)**2; v=q[j,1]; r=(v*w).sum(1)/w.sum(1) if mode=='mean' else v.min(1); r=r.reshape(NT,NA); far=(d[:,0]>.05).reshape(NT,NA); return r,far
def samp(T,t,a):
  x=np.clip((t+.6)/2.1*(NT-1),0,NT-1.001); y=((a+np.pi)/(2*np.pi)*NA-.5)%NA; i=x.astype(int); j=y.astype(int); f,g=x-i,y-j; k=(j+1)%NA; j%=NA
  return (T[i,j]*(1-f)+T[i+1,j]*f)*(1-g)+(T[i,k]*(1-f)+T[i+1,k]*f)*g
def blur(T,n=2):
  for _ in range(n):
    p=np.pad(T,((1,1),(0,0)),'edge'); T=.5*T+.25*(p[:-2]+p[2:]); T=.5*T+.25*(np.roll(T,1,1)+np.roll(T,-1,1))
  return T
MKN=dict(root='pelvis',spine05='spine_01',spine04='spine_02',spine03='spine_03',spine02='spine_04',spine01='spine_05',neck01='neck_01',neck02='neck_02',neck03='neck_02',head='head')
def mkname(n):
  if n in MKN: return MKN[n]
  x='_'+n[-1].lower() if n[-2:] in('.L','.R') else ''; k=n.split('.')[0]
  for p,q in (('breast','spine_04'),('pelvis','pelvis')):
    if k.startswith(p): return q
  for p,q in (('clavicle','clavicle'),('shoulder','clavicle'),('upperarm','upperarm'),('lowerarm','lowerarm'),('wrist','hand'),('finger','hand'),('metacarpal','hand'),('upperleg','thigh'),('lowerleg','calf'),('foot','foot'),('toe','ball')):
    if k.startswith(p): return q+x
  return 'head'
def loadmk(sex):
  r=json.load(open(A+f'mk-{sex}.json')); d=next(o['d'] for o in r['out'] if o.get('d')); q={n:np.array(v,float) for n,*v in r['bones']}; b='mk-'+sex; J=lambda n:q[n]
  B={}
  for x in 'LR':
    y='_'+x.lower()
    for m,n in (('upperarm01','upperarm'),('lowerarm01','lowerarm'),('wrist','hand'),('upperleg01','thigh'),('lowerleg01','calf'),('foot','foot'),('toe1-1' ,'ball')): B[n+y]=J(m+'.'+x)
  th=(B['thigh_l']+B['thigh_r'])/2; B['pelvis']=th+np.array([0,.03,0]); B['neck_01']=J('neck01'); RIG[b]=dict(B={k:np.block([[np.eye(3),v[:,None]],[np.zeros((1,3)),np.ones((1,1))]]) for k,v in B.items()}); FR[b]={t:frame(b,t) for t in SEG}
  P=np.array(d['p']).reshape(-1,3); names=[mkname(n) for n,*_ in r['bones']]; un=sorted(set(names)); mp=np.array([un.index(n) for n in names])
  g=dict(P=P,U=P[:,:2]*0,I=np.array(d['i']).reshape(-1,3),J=mp[np.array(d['j'],int).reshape(-1,4)],W=np.array(d['w'],float).reshape(-1,4),names=un,rig=b)
  S=np.zeros((len(P),len(SEG))); si=np.array([SEG.index(segof(n)) for n in un])
  for k in range(4): np.add.at(S,(np.arange(len(P)),si[g['J'][:,k]]),g['W'][:,k])
  g['S']=S/S.sum(1,keepdims=True); g['names']=un; return g
if GREZZI:
  MK={x:loadmk(x) for x in('donna','uomo')}; SX={'ada0':'donna','bo':'uomo','bruce0':'uomo'}
  BO=load('bo',2); CL={'ada0':[load('ada',0),load('ada',1)],'bruce0':[load('bruce',0),load('bruce',1)],'bo':[load('bo',0),load('bo',1)]}; SK={'ada0':[load('ada',2)],'bo':[BO],'bruce0':[load('bruce',3)]}
  RT={'mk-donna':{},'mk-uomo':{},'ada0':{},'bo':{},'bruce0':{},'ada':{},'bruce':{}}
  def scan(b):
    q=NEW[b]; g=dict(P=q['P'],U=q['P'][:,:2]*0,I=q['I'],J=q['J'],W=q['W'],names=q['names'],rig=b); S=np.zeros((len(g['P']),len(SEG))); si=np.array([SEG.index(segof(n)) for n in g['names']])
    for k in range(4): np.add.at(S,(np.arange(len(S)),si[g['J'][:,k]]),g['W'][:,k])
    g['S']=S; return g
  SC={b:scan(b) for b in NEW}
  for s in SEG:
    if s.startswith(('hand','foot')): continue
    for x in MK: RT['mk-'+x][s]=blur(table('mk-'+x,[MK[x]],s)[0],1)
    for b in SC: RT[b][s]=blur(table(b,[SC[b]],s)[0],1)
    for b in ('ada0','bo','bruce0'):
      m='mk-'+SX[b]; R=RT[m][s]; k=(FR[b][s][4]/FR[m][s][4]+FR[b]['torso'][4]/FR[m]['torso'][4])/2; X=R*k
      c=table(b,SK[b],s)  # dove la pelle vera del MetaHuman esiste, il raggio è il suo
      if c is not None:
        V,far=c; q=blur(np.where(far,0,1.).astype(float),2); X=X*(1-q)+np.where(far,X,V)*q
      c=table(b,CL[b],s,'min')
      if c is not None:
        C,far=c; C=blur(C,1)-.005; X=np.minimum(X,np.where(far,9,C))
      X=blur(X,2)
      if s.startswith('arm') and b=='bruce0':  # niente strozzature a metà braccio: dove i dati veri mancano il profilo resta teso tra spalla e gomito
        n=len(X); u=np.arange(n)
        for q in range(X.shape[1]):
          H=[]
          for i in u:
            while len(H)>1 and (X[H[-1],q]-X[H[-2],q])*(i-H[-2])<=(X[i,q]-X[H[-2],q])*(H[-1]-H[-2]): H.pop()
            H.append(i)
          X[:,q]=X[:,q]*.1+.9*np.interp(u,H,X[H,q])*(1-.13*np.exp(-((TT-.55)/.3)**2))
      RT[b][s]=X
def fit(g,to,body=False,tight=1.):
  b=g['rig']; Q=np.zeros_like(g['P'])
  if b==to and not body: return g['P'].copy()
  for i,s in enumerate(SEG):
    w=g['S'][:,i]; k=w>1e-4
    if not k.any(): continue
    a,d,e1,e2,L=FR[b][s]; a2,d2,f1,f2,L2=FR[to][s]; P=g['P'][k]; q=P-a; kk=s.split('_')[0]
    if kk in('hand','foot'):
      l=L2/L if kk=='foot' else FR[to]['fore_l'][4]/FR[b]['fore_l'][4]; h=l*(1 if kk=='hand' else .97); R=a2+np.outer(q@d,d2)*l+np.outer(q@e1,f1)*h+np.outer(q@e2,f2)*h
    else:
      t,r,an=loc(b,s,P); r0,r1=samp(RT[b][s],t,an),samp(RT[to][s],t,an); r2=r/r0*r1 if body else np.maximum(r1+(r-r0)*tight,r1+.0025)
      R=a2+np.outer(t*L2,d2)+np.outer(np.cos(an)*r2,f1)+np.outer(np.sin(an)*r2,f2)
    Q[k]+=R*w[k][:,None]
  return Q
def weld(P): _,i=np.unique(np.round(P,5),axis=0,return_inverse=True); return i.ravel()
def adj(I,n): E=np.concatenate([I[:,[0,1]],I[:,[1,2]],I[:,[2,0]]]); M=coo_matrix((np.ones(len(E)*2),(np.r_[E[:,0],E[:,1]],np.r_[E[:,1],E[:,0]])),(n,n)).tocsr(); M.data[:]=1; return M,np.maximum(np.asarray(M.sum(1)),1)
def normals(P,I,wid):
  n=np.zeros((wid.max()+1,3)); f=np.cross(P[I[:,1]]-P[I[:,0]],P[I[:,2]]-P[I[:,0]])
  for k in range(3): np.add.at(n,wid[I[:,k]],f)
  return unit(n)[wid]
def relax(P0,P,I,wid,it):  # toglie le increspature della rivestitura, non le pieghe del capo
  n=wid.max()+1; D=np.zeros((n,3)); c=np.bincount(wid)[:,None]; np.add.at(D,wid,P-P0); D/=c; M,dg=adj(wid[I],n)
  for _ in range(it): D=.5*D+.5*(M@D)/dg
  return P0+D[wid]
def compact(g,keep):
  I=g['I'][keep]; u,inv=np.unique(I,return_inverse=True); return {**{k:(v[u] if isinstance(v,np.ndarray) and k!='I' and len(v)==len(g['P']) else v) for k,v in g.items()},'I':inv.reshape(-1,3)}
def cut(g,segs,tmax,sign=1):
  # taglia oltre tmax lungo l'osso e raddrizza l'orlo
  b=g['rig']; ov=np.zeros(len(g['P'])); mv=np.zeros_like(g['P'])
  for s in segs:
    k=g['S'][:,SEG.index(s)]; a,d,e1,e2,L=FR[b][s]; t=((g['P']-a)@d)/L; near=(k+g['S'][:,SEG.index(s.replace('arm','fore').replace('thigh','calf'))]+g['S'][:,SEG.index(s.replace('arm','hand').replace('thigh','foot'))]>.3)|('thigh' in s)
    side=(g['P'][:,0]>0)==(s.endswith('_l')); e=np.where(near&side&(t>tmax),(t-tmax)*L,0); ov=np.maximum(ov,e); mv-=np.outer(e,d)
  out=ov[g['I']]>0; keep=~out.all(1); g={**g,'P':g['P']+np.where(ov[:,None]<.05,mv,0)}; return compact(g,keep&(ov[g['I']].max(1)<.05))
def write(name,sex,g,P,extra={}):
  wid=weld(g['P']); I=g['I']; N=normals(P,I,wid); used=sorted(set(g['J'][g['W']>0])); mp={j:i for i,j in enumerate(used)}; J=np.vectorize(lambda j:mp.get(j,0))(g['J']).astype(np.uint8); w=np.round(g['W']/g['W'].sum(1,keepdims=True)*255).astype(int); w[:,0]+=255-w.sum(1); lo,hi=P.min(0),P.max(0); ul,uh=g['U'].min(0),g['U'].max(0); n=len(P)
  e=lambda a,b:np.linalg.norm(a-b,axis=1); mu=np.median(e(P[I[:,0]],P[I[:,1]])/np.maximum(e(g['U'][I[:,0]],g['U'][I[:,1]]),1e-6))
  H=json.dumps(dict(n=n,t=len(I),lo=lo.tolist(),hi=hi.tolist(),ulo=ul.tolist(),uhi=uh.tolist(),joints=[g['names'][j] for j in used],metri=round(float(mu),3),**extra)).encode(); H+=b' '*((-len(H)-4)%4)
  pad=lambda b:b+b'\0'*((-len(b))%4); di=np.diff(I.ravel(),prepend=0).astype('<i4')
  raw=np.uint32(len(H)).tobytes()+H+pad(np.round((P-lo)/(hi-lo)*65535).astype('<u2').T.tobytes())+pad(np.round((g['U']-ul)/(uh-ul)*65535).astype('<u2').T.tobytes())+di.tobytes()+pad(np.round(N*127).astype(np.int8).T.tobytes())+pad(J.T.tobytes())+pad(w.astype(np.uint8).T.tobytes())
  z=gzip.compress(raw+g.get('mask',b''),9,mtime=0); open(OUT+f'{sex}-{name}.capo','wb').write(z); return len(z)
def reweight(g1,P,wd,g,BP):
  # la stoffa si muove con la pelle che copre: manica e busto prendono gli stessi pesi e non si staccano alle spalle
  nj=len(g['names']); D=np.zeros((len(BP),nj)); np.add.at(D,(np.arange(len(BP))[:,None],g['J']),g['W']); sd=np.sign(BP[:,0]); n=wd.max()+1; X=np.zeros((n,3)); X[wd]=P
  d,j=cKDTree(BP).query(X,k=8); w=1/(d+.004)**2; w/=w.sum(1,keepdims=True); Q=(D[j]*w[...,None]).sum(1); M,dg=adj(wd[g1['I']],n)
  for _ in range(6): Q=.5*Q+.5*(M@Q)/dg
  Q=Q[wd]; J=np.argsort(-Q,1)[:,:4]; W_=np.take_along_axis(Q,J,1); W_=np.where(W_<.01,0,W_); return {**g1,'names':g['names'],'J':J,'W':W_/W_.sum(1,keepdims=True)}
def cover(P,I,wid,BP,BN,reach=1e9,rad=.034):
  # quali punti del corpo spariscono sotto il capo: la stoffa deve stare sopra e continuare tutt'intorno
  a,b,c=P[I[:,0]],P[I[:,1]],P[I[:,2]]; S=np.concatenate([P,(a+b+c)/3,(a+b)/2,(b+c)/2,(a+c)/2]); T=cKDTree(S); d,j=T.query(BP,k=12,distance_upper_bound=.12); ok=np.isfinite(d); j=np.where(ok,j,0); v=S[j]-BP[:,None]; h=(v*BN[:,None]).sum(2); lat=np.linalg.norm(v-h[...,None]*BN[:,None],axis=2); m=(ok&(h>-.012)&(h<reach)&(lat<.016+.25*np.abs(h))).any(1)
  e1=unit(np.cross(BN,np.where(np.abs(BN[:,1:2])<.9,[[0,1.,0]],[[1.,0,0]]))); e2=np.cross(BN,e1)
  for i in np.where(m)[0]:
    q=S[T.query_ball_point(BP[i],rad+.012)]-BP[i]; hh=q@BN[i]; x,y=q@e1[i],q@e2[i]; r=np.hypot(x,y); k=(hh>-.014)&(r>.35*rad)
    if k.sum()<6: m[i]=False; continue
    t=np.sort(np.arctan2(y[k],x[k])); m[i]=max(np.diff(t).max(),t[0]+2*np.pi-t[-1])<1.45
  return m
def subdiv(g):
  P,I=g['P'],g['I']; E=np.sort(np.concatenate([I[:,[0,1]],I[:,[1,2]],I[:,[2,0]]]),1); u,inv=np.unique(E,axis=0,return_inverse=True); inv=inv.ravel()+len(P); n=len(I); a,b,c=inv[:n],inv[n:2*n],inv[2*n:]
  mid=lambda k:np.concatenate([g[k],(g[k][u[:,0]]+g[k][u[:,1]])/2]); nj=len(g['names']); D=np.zeros((len(P),nj)); np.add.at(D,(np.arange(len(P))[:,None],g['J']),g['W']); D=np.concatenate([D,(D[u[:,0]]+D[u[:,1]])/2]); J=np.argsort(-D,1)[:,:4]; W=np.take_along_axis(D,J,1)
  return {**g,'P':mid('P'),'U':mid('U'),'S':mid('S'),'I':np.concatenate([np.c_[I[:,0],a,c],np.c_[a,I[:,1],b],np.c_[c,b,I[:,2]],np.c_[a,b,c]]),'J':J,'W':W/W.sum(1,keepdims=True)}
def clip(g,f,extra=None):
  # tiene la superficie dove f>0, con l'orlo tagliato netto
  I=g['I']; n=len(g['P']); T=[]; cutp={}; A1=[];B1=[];TT1=[]
  F=f[I]>0; k=F.sum(1); T.append(I[k==3])
  def v(i,j):
    e=(min(i,j),max(i,j))
    if e not in cutp: cutp[e]=n+len(A1); t=f[e[0]]/(f[e[0]]-f[e[1]]); A1.append(e[0]);B1.append(e[1]);TT1.append(t)
    return cutp[e]
  N=[]
  for t,m in zip(I[(k==1)|(k==2)],F[(k==1)|(k==2)]):
    i=int(np.argmax(m) if m.sum()==1 else np.argmin(m)); a,b,c=t[i],t[(i+1)%3],t[(i+2)%3]; p,q=v(a,b),v(a,c)
    N+= [[a,p,q]] if m.sum()==1 else [[p,b,c],[p,c,q]]
  A1,B1,TT1=np.array(A1,int),np.array(B1,int),np.array(TT1)[:,None]; o=dict(g); 
  for q in('P','U','S'): o[q]=np.concatenate([g[q],g[q][A1]*(1-TT1)+g[q][B1]*TT1])
  pick=np.where(TT1<.5,A1[:,None],B1[:,None]).ravel(); o['J']=np.concatenate([g['J'],g['J'][pick]]); o['W']=np.concatenate([g['W'],g['W'][pick]]); o['I']=np.concatenate(T+[np.array(N,int).reshape(-1,3)]); return compact(o,np.ones(len(o['I']),bool))
def snap(P,N,g,QP,QN,band):
  # appoggia la pelle nuova su quella vera (collo, polsi) e la sfuma più in là
  d,j=cKDTree(QP).query(P); h=((QP[j]-P)*QN[j]).sum(1); lat=np.sqrt(np.maximum(d**2-h**2,0)); w=np.exp(-(lat/band)**2)*np.clip(1-(d-.05)/.03,0,1); return P+QN[j]*((h-.0006)*w)[:,None],(lat<.004)&(d<.03),w,j
def body(sex,b):
  g=dict(SC[b]); P=g['P']; ank=max(jp(b,'foot_l')[1],0)
  k=g['S'][:,[SEG.index('hand_l'),SEG.index('hand_r')]].sum(1)<.55; ft=(g['S'][:,[SEG.index('foot_l'),SEG.index('foot_r')]].sum(1)<.6)|((P[:,1]>jp(b,'foot_l')[1]-.055)&(np.abs(P[:,2]-jp(b,'foot_l')[2])<.085)); keep=((k&ft)[g['I']].all(1))&(P[g['I']][...,1].max(1)<jp(b,'neck_01')[1]+.012); g=compact(g,keep)
  # sotto l'intimo la superficie resta liscia
  P=g['P']; wid=weld(P); M,dg=adj(wid[g['I']],wid.max()+1); X=np.zeros((wid.max()+1,3)); X[wid]=P; crot=jp(b,'thigh_l')[1]; wt=(np.exp(-((X[:,1]-crot+.05)/.06)**2)*(np.abs(X[:,0])<.07))[:,None]
  for it in range(24): X=X+(((M@X)/dg-X)*.6)*wt
  g['P']=X[wid]; g=subdiv(g); wid=weld(g['P']); N=normals(g['P'],g['I'],wid)
  F=np.fromfile(W+f'{b}-fin-pos.bin',np.float32).reshape(-1,3).astype(float); FI=np.fromfile(W+f'{b}-0-idx.bin',np.uint32).reshape(-1,3).astype(int); FN=normals(F,FI,weld(F)); m=F[:,1]<jp(b,'neck_01')[1]+.07
  P,o1,w1,j1=snap(g['P'],N,g,F[m],FN[m],.045); hd=SK[b+'0'][0]; HP=hd['P'].copy()
  for x in('l','r'):  # le mani MetaHuman sui polsi della scansione
    s,R,t=NEW[b]['hand']['hand_'+x]; q=(hd['P'][:,0]>0)==(x=='l'); HP[q]=s*hd['P'][q]@R.T+t
  NEW[b]['HP']=HP; hs=hd['S'][:,[SEG.index(x) for x in('hand_l','hand_r')]].sum(1)>.5; hs|=np.array([min(np.linalg.norm(p-jp(b,'hand_l')),np.linalg.norm(p-jp(b,'hand_r')))<.05 for p in HP]); HN=normals(HP,hd['I'],weld(HP)); arm=g['S'][:,[SEG.index(x) for x in('fore_l','fore_r','hand_l','hand_r')]].sum(1)>.5; P2,o2,w2,j2=snap(P,N,g,HP[hs],HN[hs],.03); P=np.where(arm[:,None],P2,P); g['P']=P
  # piedi di Bo, come li ha messi ossa.py
  s=[SEG.index('foot_l'),SEG.index('foot_r')]; ft=BO['S'][:,s].sum(1); Q=BO['P'].copy()
  for x in('_l','_r'): sc,R,t=NEW[b]['foot'][x]; q=(Q[:,0]>0)==(x=='_l'); Q[q]=sc*BO['P'][q]@R.T+t
  fg={**BO,'P':Q}; fg=compact(fg,(ft[BO['I']]>.5).all(1))
  # caviglia: la gamba si stringe attorno al bordo del piede e ci finisce dentro, senza gradini né fessure
  P=g['P']; Fp=fg['P']; fw=weld(Fp); e=np.sort(np.concatenate([fw[fg['I']][:,q] for q in([0,1],[1,2],[2,0])]),1); u,c=np.unique(e,axis=0,return_counts=True); be=np.unique(u[c==1]); rep=np.zeros((fw.max()+1,3)); rep[fw]=Fp; R=rep[be]
  for sg in(1,-1):
    r=R[(R[:,0]*sg>0)&(R[:,1]>jp(b,'foot_l')[1]-.045)]; ce=np.array([(r[:,0].min()+r[:,0].max())/2,(r[:,2].min()+r[:,2].max())/2]); an=lambda q:np.arctan2(q[:,0]-ce[0],q[:,2]-ce[1]); rad=lambda q:np.hypot(q[:,0]-ce[0],q[:,2]-ce[1])
    def ring(q,v): a=an(q); o=np.argsort(a); a,v=a[o],v[o]; g_=np.linspace(-np.pi,np.pi,49); da=np.abs((g_[:,None]-a[None]+np.pi)%(2*np.pi)-np.pi); w=np.exp(-(da/.16)**2)+1e-9; m=(w*v).sum(1)/w.sum(1); return lambda t:np.interp(t,g_,m)
    ry=ring(r,r[:,1]); rf=ring(r,rad(r)); print(b,sg,len(r),'bordo',r[:,1].min().round(3),r[:,1].max().round(3),'raggio',rad(r).min().round(3),rad(r).max().round(3))
    k=np.where((P[:,0]*sg>0)&(P[:,1]<r[:,1].max()+.11)&(rad(P)<.14))[0]; q=P[k]; a=an(q); up=q[:,1]-ry(a); band=np.abs(up)<.016; rp=ring(q[band],rad(q[band])); w=np.clip(1-up/.085,0,1); w=w*w*(3-2*w); f=1+(rf(a)*1.004/rp(a)-1)*w; rr=rad(q)*f; low=up<.004; rr=np.where(low,np.minimum(rr,rf(a)*(1.0-np.clip((.004-up)/.02,0,1)*.16)),rr)
    f=rr/np.maximum(rad(q),1e-6); P[k,0]=ce[0]+(q[:,0]-ce[0])*f; P[k,2]=ce[1]+(q[:,2]-ce[1])*f
  g['P']=P; return g,wid,fg,(o1,arm&o2)
TOPS=lambda:{'camicia':load('ada',1),'maglietta':load('bo',1),'giacca':load('bruce',0)}
ARM=('arm_l','arm_r'); FORE=('fore_l','fore_r')
def catalogue():
  t=TOPS(); c={}
  c['camicia']=t['camicia']; c['camicia-corta']=cut(t['camicia'],ARM,.72); c['maglietta']=t['maglietta']; c['giacca']=t['giacca']; c['felpa']=t['giacca']
  sl=load('ada',0); c['pantaloni']=sl; c['pantaloncini']=load('bo',0); c['cargo']=load('bruce',1); c['bermuda']=cut(sl,('thigh_l','thigh_r'),.80); c['ballerine']=load('ada',3); c['scarponi']=load('bruce',2); return c
def skirt(b,BP,length,flare,folds):
  # gonna: anelli attorno al corpo dalla vita in giù, pieghe che crescono verso l'orlo
  a,d,e1,e2,L=FR[b]['torso']; y0=a[1]+L*.20; kn=jp(b,'calf_l')[1]; y1=y0-(y0-kn)*length; nr,na=44,180; ys=np.linspace(y0,y1,nr); th=np.linspace(0,2*np.pi,na+1); P=[];U=[];prev=None
  for i,y in enumerate(ys):
    B=BP[np.abs(BP[:,1]-y)<.014]; B=B[np.abs(B[:,0])<.26]; c=np.array([0,a[2]]); dr=np.c_[np.sin(th),np.cos(th)]; r=((B[:,[0,2]]-c)@dr.T).max(0) if len(B) else np.zeros(na+1); r=np.maximum(r,0)  # inviluppo convesso
    for _ in range(3): r[:-1]=.5*r[:-1]+.25*(np.roll(r[:-1],1)+np.roll(r[:-1],-1)); r[-1]=r[0]
    f=i/(nr-1); h=.5*(1+np.cos(0*th)); nrm=c+dr*(r[:,None]*0); r2=r+.005 if prev is None else np.maximum(r+.006,prev+flare*(y0-y1)/nr*(1 if y<y0-L*.25 else .35)); prev=r2.copy(); fo=folds*(f**1.2)*(np.sin(th*17+np.sin(th*5)*1.2)*.6+np.sin(th*29+1)*.25); r3=r2+fo; P.append(np.c_[c[0]+dr[:,0]*r3,np.full(na+1,y),c[1]+dr[:,1]*r3]); U.append(np.c_[th/(2*np.pi),np.full(na+1,f*.5)])
  P=np.concatenate(P);U=np.concatenate(U); q=np.arange((nr-1)*(na+1)).reshape(nr-1,-1)[:,:na].ravel(); I=np.concatenate([np.c_[q,q+na+1,q+1],np.c_[q+1,q+na+1,q+na+2]]); s=np.clip((jp(b,'thigh_l')[1]+.02-P[:,1])/.13,0,1); ky=jp(b,'calf_l')[1]; c=np.clip((ky+.06-P[:,1])/.12,0,1)*.92; lx=1/(1+np.exp(-P[:,0]/.045)); names=['pelvis','thigh_l','thigh_r','calf_l','calf_r']; D=np.c_[1-s,s*lx*(1-c),s*(1-lx)*(1-c),s*lx*c,s*(1-lx)*c]; J=np.argsort(-D,1)[:,:4]; WW=np.take_along_axis(D,J,1); return dict(P=P,U=U,I=I,J=J,W=WW,names=names,rig=b)
def loadmkc(sex,name,part=None):
  m=json.load(open(A+f'mkc-{sex}-{name}.json'))[0]; M0=json.load(open(A+f'mk-{sex}.json')); bn=[n for n,*_ in M0['bones']]; names=[mkname(n) for n in bn]; un=sorted(set(names)); mp=np.array([un.index(n) for n in names]); P=np.array(m['p']).reshape(-1,3); U=np.array(m['u']).reshape(-1,2); U[:,1]=1-U[:,1]
  g=dict(P=P,U=U,I=np.array(m['i']).reshape(-1,3),J=mp[np.array(m['j'],int).reshape(-1,4)],W=np.array(m['w'],float).reshape(-1,4),names=un,rig='mk-'+sex); S=np.zeros((len(P),len(SEG))); si=np.array([SEG.index(segof(n)) for n in un])
  for k in range(4): np.add.at(S,(np.arange(len(P)),si[g['J'][:,k]]),g['W'][:,k])
  g['S']=S/S.sum(1,keepdims=True)
  if part=='top':
    from scipy.sparse.csgraph import connected_components as CC
    M,_=adj(g['I'],len(P)); n,l=CC(M); big=np.bincount(l,minlength=n); cy=np.bincount(l,P[:,1],minlength=n)/big; w=jp('mk-'+sex,'pelvis')[1]+.05; g=compact(g,cy[l[g['I'][:,0]]]>w)
  return g
def hat(sex,b):
  g=loadmkc(sex,'fedora'); H=MK[sex]; hw=(H['W']*(np.array(H['names'])=='head')[H['J']]).sum(1); A0=H['P'][hw>.95]; F=np.fromfile(W+f'{b}-fin-pos.bin',np.float32).reshape(-1,3).astype(float); c=lambda Q:Q[Q[:,1]>Q[:,1].max()-.13]
  Q0,Q1=c(A0),c(F); l0,h0,l1,h1=Q0.min(0),Q0.max(0),Q1.min(0),Q1.max(0); sc=((h1-l1)/(h0-l0)); sc[1]=(sc[0]+sc[2])/2; sc=sc*1.10; c0=(l0+h0)/2; c1=(l1+h1)/2; c0[1],c1[1]=h0[1],h1[1]+.004; P=(g['P']-c0)*sc+c1; print(sex,'cappello',sc); g['P']=P; g['rig']=b; g['names']=['head']; g['J']=np.zeros((len(P),4),int); g['W']=np.tile([1.,0,0,0],(len(P),1)); return g
def shells(sex,b,g):
  P=g['P']; N=normals(P,g['I'],weld(P)); L=FR[b]['torso'][4]; pv,nk=jp(b,'pelvis'),jp(b,'neck_01'); y=P[:,1]; ax=np.abs(P[:,0]); h=lambda t:pv[1]+t*L; sh=jp(b,'upperarm_l'); front=np.clip((P[:,2]-nk[2]-.01)/.06,0,1); crot=jp(b,'thigh_l')[1]; kn=jp(b,'calf_l')[1]; an=jp(b,'foot_l')[1]
  arm=np.maximum(loc(b,'arm_l',P)[0]*(P[:,0]>0),loc(b,'arm_r',P)[0]*(P[:,0]<0)); k=L/.46
  def neck(a,df,db): c=nk[1]+.02*k; d=(df*front+db*(1-front))*k; return (np.hypot(ax/(a*k),np.minimum(y-c,0)/d)-1)*.05
  def hole(r): return np.hypot(ax-sh[0]-.012*k,(y-sh[1])*.62)-r*k
  up=lambda lo:y-lo; armw=g['S'][:,[SEG.index(q+x) for q in('arm','fore','hand') for x in('_l','_r')]].sum(1); legs=lambda lo:y-lo
  D={'canotta':(np.minimum.reduce([up(h(-.06)),neck(.076,.13,.05),hole(.052),.45-armw]),.006,10),'sport':(np.minimum.reduce([up(h(.42)),neck(.076,.13,.07),hole(.060),.45-armw]),.003,3),'slip':(np.minimum(h(.13)-y,y-(crot-.075*k+np.maximum(ax-.018,0)*.95)),.0025,2),'leggings':(np.minimum(h(.27)-y,y-an-.06),.0025,2),'ciclisti':(np.minimum(h(.27)-y,y-kn-.08),.0025,2),'aderente':(np.minimum.reduce([up(h(-.04)),neck(.072,.055,.02),(.93-np.maximum(loc(b,'fore_l',P)[0]*(P[:,0]>0),loc(b,'fore_r',P)[0]*(P[:,0]<0)))*.2]),.0035,4)}
  if sex=='donna':  # t-shirt da donna: la stoffa cade dal seno, maniche a metà braccio
    al=loc(b,'arm_l',P)[0]*(P[:,0]>0)+loc(b,'arm_r',P)[0]*(P[:,0]<0); D['maglietta']=(np.minimum.reduce([up(h(-.10)),neck(.074,.06,.02),np.where(armw>.3,(.60-al)*.2,1)]),.0075,16)
  out={}
  for n,(f,off,it) in D.items():
    if n in('slip','leggings','ciclisti'): f=np.minimum(f,.5-armw)
    o=clip({**g,'P':P+N*off,'N':N},f); X=o['P']; wd=weld(X); M,dg=adj(wd[o['I']],wd.max()+1); Y=np.zeros((wd.max()+1,3)); Y[wd]=X; base=Y.copy(); E=np.sort(np.concatenate([wd[o['I']][:,[0,1]],wd[o['I']][:,[1,2]],wd[o['I']][:,[2,0]]]),1); u,c=np.unique(E,axis=0,return_counts=True); bd=np.zeros(len(Y),bool); bd[np.unique(u[c==1])]=1; NN=np.zeros_like(Y); np.add.at(NN,wd,normals(X,o['I'],wd)); NN=unit(NN)
    for _ in range(it): Y=np.where(bd[:,None],Y,.4*Y+.6*(M@Y)/dg); pen=((Y-base)*NN).sum(1); Y+=NN*np.maximum(-pen-.0004,0)[:,None]  # tende la stoffa, mai dentro la pelle
    Yb=(Y-0); o['P']=Y[wd]; r=np.hypot(o['P'][:,0],o['P'][:,2]-pv[2]); o['U']=np.c_[np.arctan2(o['P'][:,0],o['P'][:,2]-pv[2])*.16,o['P'][:,1]]*2.5; out[n]=o
  return out
SH=('canotta','sport','aderente','maglietta')
TIGHT={('donna','giacca'):.75,('donna','felpa'):.75,('donna','cargo'):.7,('donna','maglietta'):.2,('uomo','maglietta'):.7,('donna','pantaloncini'):.42,('uomo','pantaloncini'):.8}
def push(P,I,wid,BP,BN,m,rip=3,cap=.03):
  # niente stoffa dentro la pelle: spinge fuori e distribuisce lo spostamento attorno
  t=cKDTree(BP); M,dg=adj(wid[I],wid.max()+1); c=np.bincount(wid)[:,None]
  for r in range(rip):
    d,j=t.query(P,k=4); w=1/(d+.002)**2; h=(((P[:,None]-BP[j])*BN[j]).sum(2)*w).sum(1)/w.sum(1); n=unit((BN[j]*w[...,None]).sum(1)); e=np.where((d[:,0]<.05),np.maximum(m-h,0),0)[:,None]; D=np.zeros((wid.max()+1,3)); np.add.at(D,wid,n*np.minimum(e,cap)); D/=c; rep=np.zeros((len(D),3)); rep[wid]=P; dk,jk=cKDTree(rep).query(rep,k=28); nr=np.linalg.norm(D,axis=1); near=np.where(dk<.016,nr[jk],-1); D=D[jk[np.arange(len(D)),near.argmax(1)]]  # gli strati di uno stesso orlo si muovono insieme
    wk=np.exp(-(dk/.009)**2)
    for _ in range(2): D=(D[jk]*wk[...,None]).sum(1)/wk.sum(1)[:,None]
    P=P+D[wid]
  return P
RIGID=('cappello','scarponi','stringate','ballerine','gonna','minigonna','gonna-lunga')
def finish(n,sex,c,g1,P):
  # maschera della pelle nascosta e scrittura del file
  b,g,FB,BP,AP,AN,VP,VN,vl=(c[k] for k in('b','g','FB','BP','AP','AN','VP','VN','vl')); wd=weld(g1['P'])
  m=cover(P,g1['I'],wd,AP,AN)
  if n in('jeans','pantaloni','pantaloncini','cargo','bermuda','leggings','ciclisti','slip'): m&=np.r_[g['S'][:,[SEG.index(q+x) for q in('arm','fore','hand') for x in('_l','_r')]].sum(1),np.zeros(len(FB))]<.3  # il polso accanto alla coscia non è coperto
  if n in('jeans','pantaloni','cargo','bermuda','pantaloncini'): m[:len(BP)]|=(BP[:,1]<P[:,1].max()-.018)&(BP[:,1]>jp(b,'thigh_l')[1]-.06)&(g['S'][:,[SEG.index(q+x) for q in('arm','fore','hand') for x in('_l','_r')]].sum(1)<.3)
  if n in('pantaloncini','bermuda'):  # da seduti si guarda dentro la gamba: la pelle continua per un palmo sotto la stoffa
    m[:len(BP)]&=~((BP[:,1]<P[:,1].min()+.10)&(g['S'][:,[SEG.index(q+x) for q in('arm','fore','hand') for x in('_l','_r')]].sum(1)<.3))
  if n in('jeans','pantaloni','cargo','bermuda','pantaloncini'): m[:len(BP)]&=~((BP[:,1]>P[:,1].max()-.05)&(BP[:,2]<-.02))  # dietro, da seduti, la cintura si stacca
  if n in('felpa','giacca'): m[:len(BP)]&=~(BP[:,1]<P[:,1].min()+.08)|(g['S'][:,[SEG.index(q+x) for q in('arm','fore','hand') for x in('_l','_r')]].sum(1)>.3)
  if n in('jeans','pantaloni','cargo'):  # sotto il fondo gamba la caviglia sparisce appena sopra l'orlo
    AL=np.concatenate([BP,FB]); hy=P[:,1].min()+.045; m|=(AL[:,1]>hy)&(AL[:,1]<jp(b,'calf_l')[1])
  if n=='sneakers':  # la pelle si ferma appena sotto il bordo della scarpa, punto per punto
    from scipy.spatial import cKDTree as KD
    AL=np.concatenate([BP,FB]); m[:]=False; m[len(BP):]|=FB[:,1]<FB[:,1].min()+.055; q=np.where(AL[:,1]<FB[:,1].min()+.13)[0]
    for i_,v in zip(q,KD(P[:,[0,2]]).query_ball_point(AL[q][:,[0,2]],.014)):
      if len(v)>4: y_=np.sort(P[v,1]); m[i_]|=AL[i_,1]<np.percentile(y_,85)-.005
  if n in('giacca','felpa'):  # manica e busto chiusi: sotto non resta pelle nemmeno all'ascella
    fo=np.maximum(loc(b,'fore_l',BP)[0]*(BP[:,0]>.2),loc(b,'fore_r',BP)[0]*(BP[:,0]<-.2)); m[:len(BP)]|=(BP[:,1]>P[:,1].min()+.10)&(BP[:,1]<jp(b,'neck_01')[1]-.06)&(fo<.7)&(g['S'][:,[SEG.index('hand_l'),SEG.index('hand_r')]].sum(1)<.1)
  if n in('maglietta','camicia','camicia-corta','blazer'):  # sotto maniche e spalle la pelle non deve spuntare quando il braccio si alza
    sh=jp(b,'upperarm_l'); nk=jp(b,'neck_01'); ax=np.abs(BP[:,0]); al=np.maximum(loc(b,'arm_l',BP)[0]*(BP[:,0]>0),loc(b,'arm_r',BP)[0]*(BP[:,0]<0)); fo=np.maximum(loc(b,'fore_l',BP)[0]*(BP[:,0]>.2),loc(b,'fore_r',BP)[0]*(BP[:,0]<-.2)); arm=g['S'][:,[SEG.index(q+x) for q in('arm','fore','hand') for x in('_l','_r')]].sum(1)
    bust=(arm<.5)&(BP[:,1]>P[:,1].min()+.06)&((BP[:,1]<nk[1]-.16)|((ax>sh[0]*.72)&(BP[:,1]<nk[1]+.02))); hand=g['S'][:,[SEG.index('hand_l'),SEG.index('hand_r')]].sum(1)
    slv=(arm>=.5)&(hand<.1)&((fo<.7) if n in('camicia','blazer') else (al<(.50 if sex=='donna' else .60))); m[:len(BP)]|=bust|slv
  if 'gonna' in n: hem=P[:,1].min(); arm=np.r_[g['S'][:,[SEG.index(q+x) for q in('arm','fore','hand') for x in('_l','_r')]].sum(1),np.zeros(len(FB))]; lim=hem+np.where((AP[:,2]<-.01)&(n=='minigonna'),.10,.21); m&=AP[:,1]>lim; m|=(AP[:,1]>lim)&(AP[:,1]<P[:,1].max()-.02)&(arm<.3)
  vm=np.zeros(len(VP),bool); vm[vl]=cover(P,g1['I'],wd,VP[vl],VN[vl],.02,.03)&(VP[vl][:,1]<jp(b,'neck_01')[1]+.01); gola=lambda A:(np.abs(A[:,0])<.010)&(A[:,1]>jp(b,'neck_01')[1]-.050)&(A[:,2]>jp(b,'neck_01')[2])
  if n in('blazer','camicia','camicia-corta'): vm=(vm|(VP[:,1]<jp(b,'neck_01')[1]-.066))&~gola(VP)  # tra le punte del colletto si vede la gola
  if n=='blazer':  # sotto la giacca la camicia è stretta al collo: lì la pelle non serve
    ny=jp(b,'neck_01')[1]; vm|=(np.abs(VP[:,0])>.028)&(VP[:,1]<ny+.028); m[:len(BP)]|=(np.abs(BP[:,0])>.028)&(np.abs(BP[:,0])<.16)&(BP[:,1]<ny+.028)&(BP[:,1]>ny-.2)
  if n in('canotta','aderente') and P[:,1].min()<jp(b,'spine_02')[1]: m[:len(BP)]|=(BP[:,1]>P[:,1].min()+.03)&(BP[:,1]<jp(b,'spine_02')[1]+.12)&(g['S'][:,[SEG.index(q+x) for q in('arm','fore','hand') for x in('_l','_r')]].sum(1)<.3)
  g1={**g1,'mask':np.packbits(m[:len(BP)],bitorder='little').tobytes()+np.packbits(m[len(BP):],bitorder='little').tobytes()+np.packbits(vm,bitorder='little').tobytes()}; return write(n,sex,g1,P)
if __name__=='__main__':
  C=catalogue(); prev={}; state={}
  for sex,b in (('donna','ada'),('uomo','bruce')):
    g,wid,fg,ov=body(sex,b); BP=g['P']; BN=normals(BP,g['I'],wid); g['U']=np.c_[np.arctan2(BP[:,0],BP[:,2])*.15+BP[:,0]*.5,BP[:,1]]*4; z=[]
    z.append(('pelle',write('pelle',sex,g,BP))); FB=fg['P']; fw=weld(FB); FN=normals(FB,fg['I'],fw); z.append(('piedi',write('piedi',sex,fg,FB))); items=[]; prev[sex]={'pelle':(BP,g['I']),'piedi':(FB,fg['I'])}; VP=np.fromfile(W+f'{b}-fin-pos.bin',np.float32).reshape(-1,3).astype(float); VI=np.fromfile(W+f'{b}-0-idx.bin',np.uint32).reshape(-1,3).astype(int); VN=normals(VP,VI,weld(VP)); vb=gzip.decompress(open(OUT+f'{sex}.viso','rb').read()); vn=int.from_bytes(vb[:4],'little'); vh=json.loads(vb[4:4+vn]); vq=np.frombuffer(vb,np.uint16,vh['n']*3,4+vn).reshape(3,-1).T/65535*(np.array(vh['hi'])-vh['lo'])+vh['lo']; VN=VN[cKDTree(VP).query(vq)[1]]; VP=vq; vl=np.where(VP[:,1]<jp(b,'neck_01')[1]+.09)[0]; AP,AN=np.concatenate([BP,FB]),np.concatenate([BN,FN]); vc=vl[(VP[vl][:,1]>jp(b,'neck_01')[1]-.035)&(np.abs(VP[vl][:,0])<.07)]; dp,jp_=cKDTree(BP).query(VP[vl]); vs=vl[(((VP[vl]-BP[jp_])*BN[jp_]).sum(1)<.008)&(VN[vl][:,1]>-.2)]; QP,QN=np.concatenate([AP,VP[vc]]),np.concatenate([AN,VN[vc]])  # il petto del viso finisce sotto la pelle: spinge solo il collo
    L=[(n,o) for n,o in C.items() if not(sex=='donna' and n=='maglietta')]+[(n,{**o,'rig':b}) for n,o in shells(sex,b,g).items()]
    if sex=='donna': L+= [('gonna',skirt(b,BP,.98,.35,.010)),('minigonna',skirt(b,BP,.52,.22,.004)),('gonna-lunga',skirt(b,BP,1.75,.22,.013))]
    L+=[('stringate',loadmkc(sex,'shoes01')),('blazer',loadmkc(sex,'blazer','top')),('cappello',hat(sex,b))]
    OUTER=('maglietta','giacca','felpa','blazer'); L.sort(key=lambda t:t[0] in OUTER)
    for n,g1 in L:
      wd=weld(g1['P']); P=fit(g1,b,tight=TIGHT.get((sex,n),1.)) if g1['rig']!=b else g1['P'].copy()
      if g1['rig']!=b: P=relax(g1['P'],P,g1['I'],wd,5); P=push(P,g1['I'],wd,QP,QN,.0045 if n in('jeans','pantaloni','cargo','bermuda','pantaloncini') else .003,7 if n in('giacca','felpa','cargo') else 3)
      if n in OUTER:  # l'orlo sta fuori dai pantaloni
        for q in ('pantaloni','cargo'):
          p,i=prev[sex][q]; k=np.abs(p[:,0])<.3; wq=weld(p); P=push(P,g1['I'],wd,p[k],normals(p,i,wq)[k],.005)
      if n in SH: P=push(P,g1['I'],wd,VP[vc],VN[vc],.0045); P=push(P,g1['I'],wd,VP[vs],VN[vs],.0035,2,.004)
      if n=='maglietta' and sex=='donna':  # la stoffa si tende e cade liscia, sempre fuori da pelle e pantaloni
        p,i=prev[sex]['pantaloni']; k=np.abs(p[:,0])<.3; OP=np.concatenate([BP,VP[vl],p[k]]); ON=np.concatenate([BN,VN[vl],normals(p,i,weld(p))[k]]); nw=wd.max()+1; M,dg=adj(wd[g1['I']],nw); ar=np.zeros(nw); ar[wd]=g1['S'][:,1:].sum(1) if 'S' in g1 else 0; rate=(.75*np.clip(1-ar*1.2,0.15,1))[:,None]; Y=np.zeros((nw,3)); Y[wd]=P; Y0=Y.copy()
        for r in range(6):
          for _ in range(14): Z=(M@Y)/dg; Z[:,1]=Y[:,1]*.85+Z[:,1]*.15; Y=Y+(Z-Y)*rate
          Y[:,1]=Y[:,1]+(Y0[:,1]-Y[:,1])*.8; P=push(Y[wd],g1['I'],wd,OP,ON,.0055); Y[wd]=P
      g1=reweight(g1,P,wd,g,BP) if n not in RIGID else g1; items.append((n,g1,P)); prev[sex][n]=(P,g1['I'])
    state[sex]=dict(b=b,g=g,wid=wid,fg=fg,FB=FB,BP=BP,BN=BN,AP=AP,AN=AN,VP=VP,VN=VN,vl=vl,vc=vc,items=items)
    print(sex,z)
  import pickle; pickle.dump(state,open(W+'stato.pkl','wb')); print('ora: python3 drape.py')
