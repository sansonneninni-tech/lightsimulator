# acconciature: ogni taglio è una ricetta di lunghezze (campo sulla testa), pettinatura (campo di direzioni), volume a strati,
# onde e altezza di taglio. Le radici stanno sul cuoio capelluto; chi nasce più in alto passa sopra a chi nasce più in basso.
# uso: python3 capelli.py <ada|bruce> <w5|m1> <donna|uomo> [stili]
import numpy as np,sys,json,gzip
from scipy.spatial import cKDTree
from scipy.ndimage import gaussian_filter
import hairstyles as h
W=h.W; base,w,sex=sys.argv[1:4]; P,I,nn,eye,K,cz,hr,hx,top=h.P,h.I,h.nn,h.eye,h.K,h.cz,h.hr,h.hx,h.top; unit=h.unit; MAN=sex=='uomo'
sm=lambda x,a,b:(lambda t:t*t*(3-2*t))(np.clip((x-a)/(b-a),0,1))
PA,NA,tree=h.PA,h.NA,h.tree; G=np.array([0,-1.,0]); crown=np.array([.006*K,top,cz-.045*K])
head=cKDTree(P)
def fields(X,n):
  y=(X[:,1]-eye)/K; f=np.clip((X[:,2]-cz)/hr,-1.2,1.2); t=sm(y+.018*np.clip(f,0,1),.048,.084); return y,f,t
def tang(v,n): return v-n*(v*n).sum(1,keepdims=True)
def whorl(X,n):  # dal vortice verso fuori, con una leggera spirale
  r=tang(X-crown,n); r=unit(r); return unit(r+np.cross(n,r)*.35)
S={}
def style(**k):
  def d(fn): S[fn.__name__.replace('_','-')]=(fn,k); return fn
  return d
A=lambda *v:np.array(v,float)
N0=lambda X:np.ones(len(X))
sgn=lambda X,p=0,j=0:np.where(X[:,0]>p+j,1.,-1.)
def fade(y,lo,hi,a=-.055,b=.055): return lo+(hi-lo)*sm(y,a,b)**1.3
# ---- ogni ricetta restituisce: lunghezza, direzione alla radice, sollevamento, volume
@style(n=26000,m=5,w=.00042,clump=.0,dens=1.)
def cortissimi(X,n,y,f,t,r): return .0045+.0045*t,unit(whorl(X,n)*.8+A(0,-.25,.15)),.75+.25*r.random(len(X)),0*y
@style(n=24000,m=9,w=.00052,clump=.42,cl=14)
def corti(X,n,y,f,t,r):  # taglio moderno: sopra mosso e portato avanti di lato, lati sfumati
  s=.6; L=fade(y,.0035 if MAN else .012,.013 if MAN else .046)*(1-t)+t*(.034+.006*np.clip(f,0,1))*(1 if MAN else 1.45); side=A(.80,.05,.50); down=np.c_[0*y,-N0(X),-.45*N0(X)]
  return L*r.uniform(.72,1.06,len(X)),unit(down*(1-t)[:,None]+(side+whorl(X,n)*.35)*t[:,None]),.10+t*(.28+.22*np.clip(f,0,1)+.35*r.random(len(X))),(.003+.016*t)
@style(n=24000,m=12,w=.00055,clump=.45,cl=18)
def ciuffo(X,n,y,f,t,r):  # davanti alto e portato indietro, lati sfumati
  fr=sm(f,.1,.9)*(1-.75*sm(np.abs(X[:,0]),.028*K,.070*K)); L=fade(y,.003 if MAN else .010,.014 if MAN else .030)*(1-t)+t*(.034+.050*fr); down=np.c_[0*y,-N0(X),-.55*N0(X)]
  return L*r.uniform(.8,1.05,len(X)),unit(down*(1-t)[:,None]+np.c_[.42*N0(X),.1*N0(X),-N0(X)]*t[:,None]),.06+t*(.25+1.35*fr),.002+t*(.008+.030*fr)
@style(n=24000,m=14,w=.00055,clump=.5,cl=22)
def indietro(X,n,y,f,t,r):  # pettinati all'indietro, aderenti e lucidi
  L=fade(y,.008,.045)*(1-t)+t*(.085+.035*np.clip(f,0,1)); down=np.c_[0*y,-.62*N0(X),-N0(X)]
  return L*r.uniform(.86,1.04,len(X)),unit(down*(1-t)[:,None]+np.c_[X[:,0]*2,.0*N0(X),-N0(X)]*t[:,None]),.10+.38*t*np.clip(f,0,1),.002+.008*t
LONG=dict(n=21000,m=20,w=.00072,clump=.34,cl=26,long=1)
def parted(X,n,part,back,r):
  # la riga arriva al vortice; dietro i capelli scendono a ventaglio e coprono la nuca
  sd=sgn(X,part,r.normal(size=len(X))*.0034); q=sm(crown[2]+.045*K-X[:,2],0,.060*K)[:,None]; fr=np.clip((X[:,2]-cz)/hr,0,1)
  a=unit(np.c_[sd*1.,-.05*N0(X),-back*(1+.9*fr)]); c=unit(np.c_[(X[:,0]-crown[0])*9,-.55*N0(X),-.45*N0(X)]); return sd,unit(a*(1-q)+c*q)
@style(**{**LONG,'cut':-.30,'part':.010,'vol':.011})
def lunghi(X,n,y,f,t,r): sd,d=parted(X,n,.010,.42,r); return .52*N0(X),d,.34*N0(X),.011*N0(X)
@style(**{**LONG,'cut':-.265,'part':-.018,'vol':.018,'b0':.35,'wave':(.010,.085,.35),'m':32,'n':18000})
def mossi(X,n,y,f,t,r): sd,d=parted(X,n,-.018,.38,r); return .50*N0(X),d,.55*N0(X),.018*N0(X)
@style(**{**LONG,'cut':-.105 if MAN else -.175,'part':.0,'vol':.030,'curl':(.0105,.034),'n':16000,'m':44,'cl':110,'clump':1.0,'b0':.6,'w':.0008})
def ricci(X,n,y,f,t,r):  # senza riga: i ricci si aprono da un punto in alto
  d=unit(tang(X-A(.012*K,top,cz+.018*K),n)+r.normal(size=X.shape)*.2+np.c_[np.where(X[:,0]>0,1.5,-1.5),0*y,-1.*N0(X)]*sm(f,.45,.85)[:,None]); return .40*N0(X),d,.75*N0(X),.030*N0(X)
@style(**{**LONG,'cut':-.118,'part':.016,'vol':.012,'under':1,'m':16,'dietro':.2,'b0':.25})
def caschetto(X,n,y,f,t,r): sd,d=parted(X,n,.016,.34,r); return .33*N0(X),d,.40*N0(X),.012*N0(X)
@style(**{**LONG,'cut':-.185,'part':.0,'vol':.012,'fringe':1,'m':18,'dietro':.35,'b0':.2})
def frangia(X,n,y,f,t,r): sd,d=parted(X,n,.0,.40,r); return .40*N0(X),d,.40*N0(X),.012*N0(X)
@style(**{**LONG,'cut':-.150 if MAN else -.165,'part':.020,'vol':.013,'wave':(.006,.090,.3),'m':18})
def medi(X,n,y,f,t,r): sd,d=parted(X,n,.020,.75,r); return .36*N0(X),d,.48*N0(X),.013*N0(X)
@style(n=21000,m=26,w=.00062,clump=.22,cl=24,tie=(.012,-.112),tail=.30)
def coda(X,n,y,f,t,r): return .46*N0(X),None,.10*N0(X),.003+.004*t
@style(n=21000,m=26,w=.00062,clump=.22,cl=24,tie=(.034,-.104),bun=.044)
def chignon(X,n,y,f,t,r): return .36*N0(X),None,.10*N0(X),.003+.004*t
@style(n=25000,m=16,w=.00052,clump=.62,cl=26,afro=1)
def afro(X,n,y,f,t,r): return .085*N0(X),None,N0(X),N0(X)

EAR=np.array(h.J['FACIAL_L_Ear'][:3])+[0,-.004,0]
def roots(N,r):
  hd=P[:,1]-h.hairline(P); ok=(hd>-.004*K)&(np.abs(P[:,0])<hx+.004)&(P[:,2]>cz-hr*1.3); T=I[ok[I].all(1)]; ar=np.linalg.norm(np.cross(P[T[:,1]]-P[T[:,0]],P[T[:,2]]-P[T[:,0]]),axis=1); cw=np.hypot(P[T].mean(1)[:,0]-crown[0],P[T].mean(1)[:,2]-crown[2]-.012*K); dn=ar*(1+1.6*np.exp(-(cw/(.030*K))**2)); T=T[r.choice(len(T),int(N*1.45),p=dn/dn.sum())]
  a=r.random((len(T),2)); q=a.sum(1)>1; a[q]=1-a[q]; b=np.c_[1-a.sum(1),a][...,None]; X=(P[T]*b).sum(1); n=unit((nn[T]*b).sum(1)); hh=(X[:,1]-h.hairline(X))/K
  bk=sm(-X[:,2]+cz,.02,.05); soft=.0085+.020*bk*(1 if MAN else .4)
  er=np.hypot((X[:,1]-EAR[1])/1.25,X[:,2]-EAR[2])<.0245*K  # niente radici dentro e sull'orecchio
  k=(r.random(len(X))<np.clip((hh+.003)/soft,0,1)**.9)&~er; X,n,hh=X[k][:N],n[k][:N],hh[k][:N]; return X,n,np.clip(hh/.011,0,1)
def near(p): d,j=tree.query(p,workers=-1); m=NA[j]; return d,m,((p-PA[j])*m).sum(1)
def make(name):
  fn,o=S[name]; r=np.random.default_rng(7); X,n,edge=roots(o['n'],r); N=len(X); y,f,t=fields(X,n); L,D,lift,vol=fn(X,n,y,f,t,r); L=L*(.62+.38*edge) if not o.get('long') else L*N0(X); u01=r.random(N); M=o['m']; ST=44 if o.get('long') or 'tie' in o else max(14,M*2)
  sd=sgn(X,o.get('part',0))*bool(o.get('long')); lay=(.25+.75*u01**.8)
  if o.get('afro'):
    # massa sferica: ogni ciocca arriva a un ellissoide regolare; il riccio è un'elica stretta
    C=A(0,eye+.052*K,cz-.010*K); v=X-C; el=A(.142,.142,.150)*K*(1 if not MAN else .93); dirn=unit(unit(v)*1.2+n*.6); b=(v/el*(dirn/el)).sum(1); a=((dirn/el)**2).sum(1); c=((v/el)**2).sum(1)-1; Lm=(-b+np.sqrt(np.maximum(b*b-a*c,0)))/a; Lm=np.clip(Lm,.012,.12)*r.uniform(.80,1.0,N)*np.where(X[:,1]<eye-.03*K,.55,1)
    s=np.linspace(0,1,M)[None,:,None]; Q=X[:,None]+dirn[:,None]*Lm[:,None,None]*s; cid,cc=clusters(X,N,o['cl'],sd*0,r); e1=unit(np.cross(dirn,A(.3,.9,.2)+0*dirn)); e2=np.cross(dirn,e1); ph=r.random(cc)[cid]*6.283; hand=np.where(r.random(cc)<.5,1,-1)[cid]; turns=(Lm/.0105)[:,None]*np.linspace(0,1,M)[None]*2*np.pi
    pull=(o['clump']*np.linspace(0,1,M)**.7)[None,:,None]; ce=Q[first(cid,N,cc)[cid]]; Q=Q+(ce-Q)*pull; th=turns*hand[:,None]*.35+ph[:,None]; am=(.0042*np.clip(np.linspace(0,1,M)*3,0,1))[None,:]; Q=Q+e1[:,None]*(np.cos(th)*am)[...,None]+e2[:,None]*(np.sin(th)*am)[...,None]; O=np.repeat(dirn[:,None],M,1)*.4+unit(Q-C)*.8; return finish(name,o,Q,O,edge,r,cid,cc,ao_k=.9)
  cur=X-n*.0006; Q=[cur.copy()]; s_=np.zeros(N); step=(L/ST)[:,None]
  fr=np.zeros(N,bool)
  if o.get('fringe'): fr=(f>.42-.10*(np.abs(X[:,0])/.05)**2)&(np.abs(X[:,0])<.056*K/.85)&(y>.045); L=L.copy()
  tie=None
  if 'tie' in o: ty,tz=o['tie']; tie=A(0,eye+ty*K,min(P[head.query(A(0,eye+ty*K,-1))[1],2]-.014*K,cz+tz*K)); d=unit(n*lift[:,None]+unit(tang(tie-X,n)))
  else: d=unit(tang(D,n)*1.0+n*lift[:,None]); D=unit(D)
  done=np.zeros(N,bool); tb=np.zeros(N); tph=r.random(N)*6.283; trad=np.sqrt(r.random(N))
  if fr.any(): D[fr]=unit(np.c_[X[fr,0]*4.5,-.2*np.ones(fr.sum()),np.ones(fr.sum())]); d[fr]=unit(D[fr]+n[fr]*.45)
  for i in range(ST):
    dist,m,hg=near(cur); s_+=step[:,0]; ny=(cur[:,1]-eye)/K
    if tie is not None:
      hit=(np.linalg.norm(tie-cur,axis=1)<.016*K)&~done; done|=hit; tb+=done*step[:,0]
      go=unit(tang(tie-cur,m)*1.0+(tie-cur)*np.clip(1-dist/.03,0,1)[:,None]*.35)
      if o.get('bun'):  # si avvolge attorno a un nodo
        Bc=tie+A(0,.004*K,-.014*K); q=cur-Bc; ax=unit(A(.0,.25,-1)); axs=np.repeat(ax[None],N,0); rot=unit(np.cross(axs,q)); R=o['bun']*K*(.10+.90*trad); pl=q-axs*(q@ax)[:,None]; rr=np.linalg.norm(pl,axis=1); zz=q@ax; tgtz=.017*K*np.cos(tph)*np.sqrt(1.05-trad**2*.95); go2=unit(rot*1.0+unit(pl)*((R-rr)/(.012*K))[:,None]+axs*((tgtz-zz)/(.012*K))[:,None])
      else: go2=unit(np.c_[np.sin(tph)*trad*.16*np.exp(-tb*5)+np.sin(tph*2+tb*20)*.03,-N0(X)*(1-np.exp(-(tb+.01)/.05))+.10,-1.15*np.exp(-tb/.05)+np.cos(tph)*trad*.12*np.exp(-tb*5)-.02])
      want=np.where(done[:,None],go2,go); mix=.45
      free=done
    elif o.get('long'):
      k=np.exp(-s_/.055)[:,None]; low=sm(-ny,-.045,.03)[:,None]; want=D*k*1.1+G*(.40+1.6*low)-A(0,0,1)*(o.get('dietro',.75)*np.clip((X[:,2]-cz)/hr,0,1)*sm(s_,0,.02)*(1-low[:,0]))[:,None]; zr=X[:,2]>cz+.012; sho=sm(-ny,.10,.17)*(dist<.05)
      want=want+np.c_[0*s_,0*s_,np.where(zr&(not MAN),.55,-.80 if MAN else -.55)*sho]-np.c_[sd*.55*sho*(X[:,2]>cz-.02),0*s_,0*s_]
      if o.get('under'): want=want-np.c_[cur[:,0]/.07,0*s_,(cur[:,2]-cz)/.09]*(.75*sm(-ny,.075,.125))[:,None]
      if fr.any(): want[fr]=np.where((s_[fr]<.026)[:,None],D[fr],0)*.8+A(0,-1.15,.10)*np.where(s_[fr]<.026,.35,1)[:,None]
      mix=.34; free=np.zeros(N,bool)
    else:
      gr=sm(s_,.02,.09)[:,None]; want=D+G*.35*gr+m*(lift*1.15*np.exp(-s_/(.45*L+1e-6)))[:,None]; want=want+whorl(cur,m)*.0; mix=.30; free=np.zeros(N,bool)
    d=d*(1-mix)+want*mix; dn=(d*m).sum(1); hug=(~free)*np.clip(1-dist/.055,0,1)
    if not (o.get('long') or tie is not None): hug=hug*np.clip(1-lift,0,1)
    # strati: più strada hai fatto sulla testa, più in alto passi
    b0=o.get('b0',.10); tv=vol*(b0+(1-b0)*sm(s_,0,.075))*lay+.0006
    if o.get('long'): hug=hug*(1-.85*sm(-ny,.03,.09))
    d=d-m*(dn*hug)[:,None]+m*(np.clip((tv-hg)/.012,-1,1)*hug*.55)[:,None]; d=unit(d); cur=cur+d*step
    _,m,hg=near(cur); mn=np.where(s_<.012,.0004,.0012)+np.where((cur[:,1]<eye-.12*K),.006+.010*lay,0); cur=cur+m*np.maximum(mn-hg,0)[:,None]*(~(done if o.get('bun') else np.zeros(N,bool)))[:,None]
    if o.get('long'):  # il viso resta libero
      wx=.064*K/.853*(1 if not MAN else .97); q=(cur[:,2]>cz+.022)&(np.abs(cur[:,0])<wx)&(cur[:,1]<eye+.035*K)&(cur[:,1]>eye-.15*K)&~fr; cur[q,0]+=(sd[q]*wx-cur[q,0])*.35
    if o.get('long') and 'curl' not in o: q=cur[:,1]<eye-.10*K; xl=(.092+.020*lay)*K; ex=np.maximum(np.abs(cur[:,0])-xl,0); cur[q,0]-=(np.sign(cur[:,0])*ex*.16)[q]  # le ciocche ricadono, non si aprono sulle spalle
    if o.get('long'): q=(cur[:,1]<eye+.030*K)&(cur[:,1]>eye-.19*K)&~fr; zl=cz+(.036+.012*lay)*K; cur[q,2]-=np.maximum(cur[q,2]-zl[q],0)*.22
    Q.append(cur.copy())
  Q=np.stack(Q,1)
  # taglio: tutte le punte finiscono alla stessa altezza, come sotto le forbici
  l=np.concatenate([np.zeros((N,1)),np.cumsum(np.linalg.norm(np.diff(Q,axis=1),axis=2),1)],1); end=l[:,-1].copy()
  if 'cut' in o:
    cy=eye+o['cut']*K+(.020*K*np.clip(-X[:,2]/.08,-1,1)*(-1 if not o.get('under') else 1)) + r.normal(size=N)*.0045-(r.random(N)**3)*-.030; cy=np.where(fr,eye+.026*K+.010*K*(np.abs(X[:,0])/.05)**2*-1+r.normal(size=N)*.0022,cy); bel=Q[:,:,1]<cy[:,None]; a_=bel.argmax(1); q=bel.any(1); end[q]=l[np.arange(N),a_][q]
  if tie is not None: end=end-(tb-o.get('tail',.012)).clip(0)-r.random(N)**2*(.05 if 'tail' in o else .004)
  tt=np.linspace(0,1,M)[None]*end[:,None]; ix=np.clip((l[:,None,:]<=tt[...,None]).sum(2)-1,0,l.shape[1]-2); row=np.arange(N)[:,None]; l0,l1=l[row,ix],l[row,ix+1]; fz=((tt-l0)/np.maximum(l1-l0,1e-9))[...,None]; Q=Q[row,ix]*(1-fz)+Q[row,ix+1]*fz
  for _ in range(2 if M>10 else 0): Q[:,1:-1]=.5*Q[:,1:-1]+.25*(Q[:,:-2]+Q[:,2:])
  cid,cc=clusters(X,N,o['cl'] if o.get('cl') else 1,sd+fr*4,r); u=np.linspace(0,1,M); T=unit(np.gradient(Q,axis=1)); al=tt
  if o.get('clump'):
    big,bc=clusters(X,N,o['cl']*7,sd+fr*4,r); fi,fb=first(cid,N,cc)[cid],first(big,N,bc)[big]; ok=np.linalg.norm(Q[fi]-Q,axis=2,keepdims=True)<(.07 if 'curl' in o else .03); okb=np.linalg.norm(Q[fb]-Q,axis=2,keepdims=True)<.03; tw=(tie is None); pw=u[None,:,None]**1.2*(1 if tw else .35); pw=np.clip(al/.035,0,1)[...,None]*1.15 if 'curl' in o else pw; str_=(r.uniform(.4,1.15,(N,1,1)) if 'curl' not in o else r.uniform(.72,1.08,(N,1,1)))*(.25+.75*edge)[:,None,None]; Q=Q+(Q[fi]-Q)*ok*o['clump']*pw*str_*.8; Q=Q+(Q[fb]-Q)*okb*o['clump']*(.0 if 'curl' in o else .45)*pw*r.uniform(.2,1,(N,1,1))
  _,m,_=near(Q.reshape(-1,3)); B=m.reshape(Q.shape); ra=Q-A(0,0,cz-.01); ra[...,1]=0; lo=sm(-(Q[...,1]-eye)/K,.0,.09)[...,None]; O=unit(B*(1-lo)+unit(ra)*lo)
  if 'wave' in o:
    am,wl,st=o['wave']; ph=r.random(bc)[big]*6.283+r.normal(size=N)*.22; w_=np.clip((al-.05)/.10,0,1); wl_=wl*r.uniform(.85,1.15,bc)[big][:,None]; th=al/wl_*2*np.pi+ph[:,None]; Sx=unit(np.cross(T,O)); Q=Q+Sx*(np.sin(th)*am*w_)[...,None]+O*((np.cos(th)*.5+.5)*am*.9*w_)[...,None]
  if 'curl' in o:
    am,pt=o['curl']; ph=r.random(cc)[cid]*6.283+r.normal(size=N)*.10; hd_=np.where(r.random(cc)<.5,1,-1)[cid][:,None]; pi=pt*r.uniform(.8,1.3,cc)[cid][:,None]; w_=np.clip((al-.018)/.05,0,1); aa=am*r.uniform(.7,1.25,cc)[cid][:,None]*r.uniform(.88,1.06,N)[:,None]; th=al/pi*2*np.pi*hd_+ph[:,None]; Tc=T[fi]; Sx=unit(np.cross(Tc,O[fi])); O2=np.cross(Sx,Tc); Q=Q+Sx*(np.cos(th)*aa*w_)[...,None]+O2*((np.sin(th)*.8+.8)*aa*w_)[...,None]
  fl=r.random(N)<(.030 if o.get('long') or tie is not None else .0); dr=unit(r.normal(size=(N,3))); Q=Q+(dr[:,None]*(u[None,:,None]**1.5)*.010)*fl[:,None,None]  # qualche capello fuori posto
  sh=Q.shape; _,m,hg=near(Q.reshape(-1,3)); fix=np.maximum(.0008-hg,0); fix[np.arange(N)*M]=0; Q=Q+(m*fix[:,None]).reshape(sh)
  if o.get('long'):
    bad=((Q[...,2]>cz+.030*K)&(np.abs(Q[...,0])<.056*K/.853)&(Q[...,1]<eye+.030*K)&(Q[...,1]>eye-.145*K)).any(1)&~fr
    if MAN and 'curl' not in o: bad|=((Q[...,1]<eye-.165*K)&(Q[...,2]>cz-.012*K)).any(1)&~fr  # davanti al collo resterebbero solo fili sparsi
    if 'curl' in o: bad|=((Q[...,2]>cz+.055*K)&(np.abs(Q[...,0])<.052*K/.853)&(Q[...,1]<eye+.052*K)).any(1)
    # via i capelli isolati: una ciocca sola davanti al viso sembra un filo di ferro
    for j in (int(M*.4),int(M*.55),int(M*.7),int(M*.85)): q=Q[:,j]; nb=cKDTree(q).query(q,k=16)[0][:,-1]; bad|=nb>np.median(nb)*2.6
    g=~bad; Q,O,edge,cid=Q[g],O[g],edge[g],cid[g]; print('tolti dal viso',bad.sum())
  if o.get('bun'):
    # il nodo: ciocche avvolte ad anello, con le punte nascoste all'interno
    nb=9000; b=o['bun']*K; ax=unit(A(0,.28,-1)); e1=A(1.,0,0); e2=np.cross(ax,e1); Bc=tie+ax*b*.30; R0=b*.50; r0=b*.56; lk=r.integers(0,64,nb); p0=(lk/64*6.283*5)%6.283+r.normal(size=nb)*.075; t0=lk*2.399+r.normal(size=nb)*.30; sp=r.uniform(2.4,4.0,nb); tw=1.15; uu=np.linspace(0,1,M)[None]; th=t0[:,None]+sp[:,None]*uu; ph=p0[:,None]+tw*th*.5
    rho=r0*(.72+.28*np.sqrt(r.random(nb)))[:,None]*(.62+.38*np.sin(np.pi*uu)**.35)*(1+.05*np.sin(lk*7.7))[:,None]; er=np.cos(th)[...,None]*e1+np.sin(th)[...,None]*e2; On=np.cos(ph)[...,None]*er+np.sin(ph)[...,None]*ax*.92; Qb=Bc+R0*er+rho[...,None]*On; stray=r.random(nb)<.02; Qb=Qb+(unit(r.normal(size=(nb,3)))[:,None]*(uu[...,None]**2)*.008)*stray[:,None,None]
    Q=np.concatenate([Q,Qb]); O=np.concatenate([O,unit(On)]); edge=np.r_[edge,np.ones(nb)]; cid=np.r_[cid,cc+lk]; cc+=64
  finish(name,o,Q,O,edge,r,cid,cc)
def clusters(X,N,size,key,r):
  c=max(1,N//size); q=np.c_[X,key*.2]; i=r.permutation(N)[:c]; return cKDTree(q[i]).query(q)[1],c
def first(cid,N,c): o=np.zeros(c,int); o[cid[::-1]]=np.arange(N)[::-1]; return o
def finish(name,o,Q,O,edge,r,cid,cc,ao_k=1.):
  N,M=Q.shape[:2]; O=unit(O); T=unit(np.gradient(Q,axis=1))
  # ombra tra le ciocche: quanta massa di capelli sta sopra ogni punto
  vx=.0035*K; lo=Q.reshape(-1,3).min(0)-.05; a,b=Q[:,:-1],Q[:,1:]; pts=np.concatenate([a+(b-a)*k for k in (0,.33,.67)]).reshape(-1,3); ls=np.repeat(np.linalg.norm(b-a,axis=2).ravel()[None]/3,3,0).ravel(); dim=((Q.reshape(-1,3).max(0)+.05-lo)/vx).astype(int)+1; ii=((pts-lo)/vx).astype(int); H=np.zeros(dim,np.float32); np.add.at(H,tuple(ii.T),ls); H=gaussian_filter(H,.8); H*=o['w']*2/vx**2
  acc=np.zeros(N*M,np.float32); q=Q.reshape(-1,3); on=unit(O.reshape(-1,3)+A(0,.35,0))
  for k in range(1,9): j=((q+on*vx*(k*1.0)-lo)/vx).astype(int); j=np.clip(j,0,dim-1); acc+=H[tuple(j.T)]
  ao=np.exp(-acc*.32*ao_k).reshape(N,M); ao=np.clip(.34+.66*ao/np.quantile(ao[:,M//3:],.93),0,1.1)
  O=unit(O+r.normal(size=(N,1,3))*.22); Sx=unit(np.cross(T,O)); O=np.cross(Sx,T)
  c=r.normal(1.,.075,N).clip(.8,1.25)*(r.normal(1,.17,cc).clip(.62,1.4) if 'curl' in o else r.normal(1,.05,cc).clip(.88,1.12))[cid]; wd=o['w']*r.uniform(.75,1.2,N)*(.5+.5*edge)
  save(name,Q,O,c,wd,ao); print(name,N,M,'ao',ao.mean().round(2))
def save(name,Q,O,c,wd,ao):
  N,M=Q.shape[:2]; o=np.random.default_rng(1).permutation(N); Q,O,c,wd,ao=Q[o],O[o],c[o],wd[o],ao[o]; lo,hi=Q.reshape(-1,3).min(0),Q.reshape(-1,3).max(0)
  q=np.round((Q-lo)/(hi-lo)*8191).astype(np.int32); dq=np.concatenate([q[:,:1],np.diff(q,axis=1)],1).astype('<i2'); on=(np.round(O*31)*4).clip(-124,124).astype(np.int8)
  H=json.dumps(dict(n=N,m=M,q=8191,ao=1,lo=lo.tolist(),hi=hi.tolist())).encode(); H+=b' '*((-len(H)-4)%4)
  raw=np.uint32(len(H)).tobytes()+H+np.transpose(dq,(1,2,0)).tobytes()+np.transpose(on,(1,2,0)).tobytes()+np.clip(c*150,0,255).astype(np.uint8).tobytes()+np.clip(wd*1e5,1,255).astype(np.uint8).tobytes()+(np.round(ao.T*28)*8).clip(0,255).astype(np.uint8).tobytes()
  z=gzip.compress(raw,9); open(f'{W}out/{sex}-{name}.ciocche','wb').write(z); print(name,len(z)//1024,'KB')
if __name__=='__main__':
  for s in (sys.argv[4:] or S): make(s)
