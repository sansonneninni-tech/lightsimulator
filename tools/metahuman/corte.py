# acconciature raccolte, corte, ricce e afro: ciocche pettinate sulla testa con un verso per ogni taglio.
# uso: python3 corte.py <donna|uomo> <cortissimi|indietro|coda|chignon|afro> ...
import numpy as np,sys
from scipy.spatial import cKDTree
from carte import *
from stendi import radici,PIENE,RADE
CORTE=[(.003,.038),(.050,.083),(.094,.118),(.132,.158),(.170,.199),(.211,.240),(.246,.270),(.278,.310)]  # ciuffetti corti dell'atlante: v .852-.985
class Testa:
    def __init__(s,sex):
        s.sex=sex; s.T,s.TN=testa(sex); cr=dict(donna='d7',uomo='u7')[sex]; s.CP=rd(cr+'-cp.bin'); s.CN=rd(cr+'-cn.bin'); R=radici(sex); d,j=cKDTree(s.T).query(R); R=s.T[j[d<.02]]
        T=s.T; s.top=T[:,1].max(); s.eye=s.top-.118; s.cz=T[T[:,1]>s.top-.09][:,2].mean(); s.cen=np.array([0,s.top-.095,s.cz]); s.front=T[:,2].max(); yy=T[:,1]-s.eye; vic=cKDTree(R).query(T)[0]<.007
        k=[-.012,-.010,-.007,-.002,.007,.020,.060] if sex=='donna' else [-.010,-.003,.004,.008,.014,.026,.062]
        s.k=k; s.ky=[-.01,.02,.04,.055,.07,.082,.092]
        zl=s.cz+np.interp(yy,[-.01,.02,.04,.055,.07,.082,.092],k); sc=(vic&((T[:,2]<zl)|(yy<-.01)))|((yy>.035)&(T[:,2]<zl)); bz=s.cz+np.interp(yy,[-.05,-.030,-.005,.02],[-.060,-.052,-.030,-.010] if sex=='donna' else [-.060,-.030,-.018,-.010])
        sc&=(yy>.02)|(T[:,2]<bz)|(np.abs(T[:,0])<.03); sc|=(T[:,2]<s.cz-.085+np.clip(-yy-.02,0,1)*.2)&(yy>-.070)&(yy<.05)&(np.abs(T[:,0])<.052); sc|=(yy>-.052)&(yy<.05)&(T[:,2]<s.cz-np.interp(yy,[-.05,-.01,.02],[.106,.094,.078]))&(np.abs(T[:,0])<.083); sc&=yy>-.074-.006*np.cos(T[:,0]*60); sc=np.where(sc)[0]; s.F=T[sc]; s.FN=s.TN[sc]; s.kt=cKDTree(T); s.zl=zl
        s.all=np.r_[T,s.CP]; s.alln=np.r_[s.TN,s.CN]; s.ka=cKDTree(s.all)
    def sparse(s,n,rng,F=None):
        F=s.F if F is None else F; a=rng.integers(len(F)); d=np.linalg.norm(F-F[a],axis=1); o=[a]
        for _ in range(n-1): k=int(np.argmax(d*rng.uniform(.9,1.1,len(F)))); o.append(k); d=np.minimum(d,np.linalg.norm(F-F[k],axis=1))
        return np.array(o)
    def su(s,P,tutto=False):  # altezza sulla pelle e normale, morbide
        k,A,N=(s.ka,s.all,s.alln) if tutto else (s.kt,s.T,s.TN); q=P.reshape(-1,3); d,j=k.query(q,k=6,workers=4); w=1/(d+.004)**2; w/=w.sum(1,keepdims=True); m=unit((N[j]*w[...,None]).sum(1)); h=((q-(A[j]*w[...,None]).sum(1))*m).sum(1); return h.reshape(P.shape[:-1]),m.reshape(P.shape)
def densi(s,n,rng):  # n radici: prima regolari, poi a caso tra i vertici con uno spostamento
    k=np.r_[s.sparse(min(n,600),rng),rng.integers(len(s.F),size=max(n-600,0))]; X=s.F[k]; p=s.kt.query(s.F,k=5)[0][:,4]; w=p*p; k[600:]=rng.choice(len(s.F),max(n-600,0),p=w/w.sum()); X=s.F[k]; t=rng.normal(size=X.shape)*np.clip(p[k]*.55,.0018,.006)[:,None]; t-=s.FN[k]*(t*s.FN[k]).sum(1,keepdims=True); X=X+t*(np.arange(n)>=600)[:,None]; h,m=s.su(X); return X-m*h[:,None],m
class Foglio:
    def __init__(s): s.l=[[],[],[],[],[]]; s.o=0
    def add(s,Q,wid,br,strip,v0,v1,rng,cen,prof=((0,.1,.5,1),(.6,.85,1,1.08)),larg=((0,.12,.6,1),(.55,1,1,.55)),nor=None,tilt=.22):
        n,M=Q.shape[:2]; Tn=unit(np.gradient(Q,axis=1)); O=unit(Q-cen) if nor is None else nor
        O=unit(O-Tn*(O*Tn).sum(2,keepdims=True)); a=rng.normal(size=(n,1,1))*tilt; S=np.cross(Tn,O); S,O=S*np.cos(a)+O*np.sin(a),O*np.cos(a)-S*np.sin(a); t=np.linspace(0,1,M); wd=np.broadcast_to(wid,(n,))[:,None]*rng.uniform(.8,1.2,n)[:,None]*np.interp(t,*larg)[None]; P,N,U,C,I=s.l; r=np.arange(M-1)
        for i in range(n):
            a_,b_=strip[rng.integers(len(strip))]; a_,b_=(b_,a_) if rng.random()<.5 else (a_,b_)
            for e,q in enumerate((-1,0,1)): P.append(Q[i]+S[i]*(wd[i]*.5*q)[:,None]-O[i]*(abs(q)*wd[i]*.12)[:,None]); N.append(unit(O[i]+S[i]*.45*q)); U.append(np.c_[np.full(M,a_+(b_-a_)*e/2),v0+(v1-v0)*t]); C.append(br[i]*np.interp(t,*prof))
            for e in(0,1): x=s.o+e*M+r; y=x+M; I.append(np.c_[x,x+1,y]); I.append(np.c_[y,x+1,y+1])
            s.o+=3*M
    def salva(s,sex,nome): P,N,U,C,I=map(np.concatenate,s.l); salva(sex,nome,P,N,U,I,C*.95,'lisci')
def cresci(t,X,N,L,verso,alt,M,alza=.5):  # la ciocca segue il pettine restando all'altezza voluta sulla testa
    cur=X-N*.001; Q=[cur.copy()]; ds=(L/(M-1))[:,None]; d=unit(N*alza+unit(verso(cur))); 
    for s in range(1,M):
        h,m=t.su(cur); w=verso(cur); w=unit(w-m*(w*m).sum(1,keepdims=True)); d=unit(d*.45+w*.55); cur=cur+d*ds; h,m=t.su(cur); cur+=m*((alt(s/(M-1))-h)*(.65 if s>1 else .3))[:,None]; Q.append(cur.copy())
    Q=np.stack(Q,1)
    for _ in range(3): Q[:,1:-1]=.5*Q[:,1:-1]+.25*(Q[:,:-2]+Q[:,2:])
    return Q
def cortissimi(t,f,rng,L0=.0095):
    e=t.eye; X,N=densi(t,9000,rng); n=len(X); L=rng.uniform(.8,1.2,n)*L0*np.interp(X[:,1]-e,[-.09,-.02,.05],[.55,.75,1.15]); gi=rng.normal(size=n)*.6; v=lambda P:np.stack([P[:,0]*5+gi,-.6*np.ones(n),np.interp(P[:,1]-e,[.0,.06],[-.5,.9])],-1)
    Q=cresci(t,X,N,L,v,lambda s:.0008+s*L*.45,4,.9); f.add(Q,.0060,rng.uniform(.65,1.05,n),PIENE,.05,.13,rng,t.cen,prof=((0,.3,1),(.55,.9,1.1)),tilt=.5)
    if L0:  # nuca e basette: peli più fini e fitti, che sfumano
        b=t.F[:,1]-e<.012; F,FN=t.F,t.FN; t.F,t.FN=F[b],FN[b]; X,N=densi(t,4200,rng); t.F,t.FN=F,FN; n=len(X); L=rng.uniform(.6,1.1,n)*L0*.55; Q=cresci(t,X,N,L,lambda P:np.stack([P[:,0]*2,-np.ones(n),-.3*np.ones(n)],-1),lambda s:.0006+s*L*.3,4,.6); f.add(Q,.0050,rng.uniform(.6,.95,n),PIENE,.05,.11,rng,t.cen,tilt=.4)
def indietro(t,f,rng):
    e=t.eye; cz=t.cz
    for lv,(n,al,st,w,b) in enumerate(((520,.003,PIENE,.022,.6),(520,.0065,PIENE,.020,.8),(480,.0100,PIENE,.017,1.),(260,.0125,RADE,.015,1.1))):
        k=t.sparse(n,rng); k=k[~((t.F[k][:,1]-e<.024)&(t.F[k][:,2]>t.cz-.056)&(t.F[k][:,1]-e>-.045))]; n=len(k); X,N=t.F[k],t.FN[k]; y=X[:,1]-e; alto=np.clip((y-.03)/.05,0,1); L=(.055+.105*alto)*rng.uniform(.85,1.1,n)*(1 if t.sex=='uomo' else 1.05); L=np.minimum(L,np.maximum(.022,(X[:,1]-(e-.100))*1.15+np.clip(X[:,2]-(cz-.07),0,1)*.6)); ore=np.clip((.035-y)/.02,0,1)*np.clip((X[:,2]-cz+.060)/.02,0,1); L=L*(1-ore)+.020*ore; A=al*rng.uniform(.85,1.15,n)*(.55+.75*alto)*(1-.6*ore)
        v=lambda P:np.stack([P[:,0]*1.5,-np.interp(P[:,1]-e,[-.06,.02,.09],[1.6,.55,.0])-np.clip((cz-.05-P[:,2])/.05,0,1)*1.4,-np.ones(len(P))],-1)
        v0=v; v=lambda P:v0(P)*np.c_[np.ones(n),1-.8*ore,np.ones(n)]; Q=cresci(t,X,N,L,v,lambda s:np.minimum(A,.0016+s*L*.16)+alto*.006*np.sin(np.pi*min(1,s*1.3+.1)),20,.55); f.add(Q,w,b*rng.uniform(.86,1.1,n),st,.008,.346,rng,t.cen)
def raccolta(t,f,rng,K,rk=.010):  # tutte le ciocche tirate verso il punto K
    e=t.eye; M=22
    for lv,(n,al,st,w,b) in enumerate(((560,.0022,PIENE,.022,.62),(560,.0045,PIENE,.019,.82),(520,.0068,PIENE,.016,1.),(240,.0085,RADE,.014,1.1))):
        k=t.sparse(n,rng); k=k[~((t.F[k][:,1]-e<.024)&(t.F[k][:,2]>t.cz-.056)&(t.F[k][:,1]-e>-.045))]; n=len(k); X,N=t.F[k],t.FN[k]; v0=unit(X-t.cen); vk=unit(K-t.cen); an=np.arccos(np.clip((v0*vk).sum(1),-1,1)); s=np.linspace(0,1,M)[None]; sa=np.maximum(np.sin(an),1e-3)[:,None]
        D=(np.sin((1-s)*an[:,None])/sa)[...,None]*v0[:,None]+(np.sin(s*an[:,None])/sa)[...,None]*vk; D=unit(D)
        # dal centro si esce fino alla pelle, poi all'altezza dello strato
        r=np.linalg.norm(X-t.cen,axis=1)[:,None]*(1-s)+np.linalg.norm(K-t.cen)*s; Q=t.cen+D*r[...,None]
        for _ in range(6): h,m=t.su(Q); tgt=.0004+np.minimum(1,s*7)*al*rng.uniform(.9,1.1,(n,1))*(1-.0*s); Q+=m*(tgt-h)[...,None]*.8
        g=rng.normal(size=(n,3)); g-=vk*(g*vk).sum(1,keepdims=True); fine=K+unit(g)*rk*rng.uniform(.5,1,n)[:,None]; q=np.clip((s-.72)/.28,0,1)**1.6; Q=Q*(1-q[...,None])+fine[:,None]*q[...,None]; Q[:,0]=X-N*.001
        for _ in range(3): Q[:,1:-1]=.5*Q[:,1:-1]+.25*(Q[:,:-2]+Q[:,2:])
        f.add(Q,w,b*rng.uniform(.86,1.1,n),st,.008,.346,rng,t.cen,larg=((0,.1,.6,1),(.6,1,.8,.45)),prof=((0,.1,.5,1),(.7,.9,1,.8)))
def anello(f,rng,K,asse,r,sp,n=46,br=.8):  # ciocca avvolta attorno all'elastico
    asse=unit(asse); a=unit(np.cross(asse,[1,.0,0])); b=np.cross(asse,a); M=16; ph=rng.uniform(0,2*np.pi,n); s=np.linspace(0,2.6,M)[None]; q=ph[:,None]+s; R=(r+rng.uniform(-.0015,.0015,n))[:,None]; o=rng.uniform(-sp,sp,n)[:,None]
    N=np.cos(q)[...,None]*a+np.sin(q)[...,None]*b; f.add(K+N*R[...,None]+o[...,None]*asse,.009,br*rng.uniform(.8,1.1,n),PIENE,.03,.32,rng,K,nor=N,tilt=.1,prof=((0,1),(1,1)),larg=((0,1),(1,1)))
def coda(t,f,rng):
    e=t.eye; back=t.T[np.abs(t.T[:,1]-e-.045)<.006][:,2].min(); K=np.array([0,e+.048,back-.012]); raccolta(t,f,rng,K); d0=unit(np.array([0,.25,-1.])); K2=K+d0*.012; anello(f,rng,K+d0*.006,d0,.0125,.007)
    n=430; M=34; L=rng.uniform(.24,.33,n)*(1 if t.sex=='donna' else .55); ds=(L/(M-1))[:,None]; th=rng.uniform(0,2*np.pi,n); rr=np.sqrt(rng.random(n)); a=np.array([1.,0,0]); b=np.cross(d0,a); rad=a*np.cos(th)[:,None]+b*np.sin(th)[:,None]; cur=K+rad*(rr*.009)[:,None]; d=unit(d0+rad*.28*rr[:,None]); Q=[cur.copy()]
    for s in range(1,M):
        u=s/(M-1); d=unit(d*(1-.25)+np.array([0,-1.,.10])*.25); cur=cur+d*ds; c=K2+(cur-K2)*[0,1,1]; ideale=.021*np.sin(np.pi*min(1,.12+u*.8))**.8+.004
        cur+=np.c_[(rad[:,0]*rr*ideale-cur[:,0])*.25,np.zeros((n,2))]; h,m=t.su(cur,True); cur+=m*np.clip(.004+rr*.012-h,0,.02)[:,None]*(h>-.03)[:,None]; Q.append(cur.copy())
    Q=np.stack(Q,1)
    for _ in range(6): Q[:,2:-1]=.5*Q[:,2:-1]+.25*(Q[:,1:-2]+Q[:,3:])
    ax=Q.mean(0,keepdims=True); f.add(Q,.018,(.6+.42*rr)*rng.uniform(.88,1.1,n),PIENE+RADE[:2],.008,.346,rng,K,nor=unit(Q-ax+rad[:,None]*.004),larg=((0,.1,.6,1),(.6,1,1,.5)))
def chignon(t,f,rng):
    e=t.eye; back=t.T[np.abs(t.T[:,1]-e-.030)<.006][:,2].min(); K=np.array([0,e+.030,back-.003]); raccolta(t,f,rng,K,.016); d0=unit(np.array([0,.18,-1.])); C=K+d0*.014; R=.031 if t.sex=='donna' else .025; a=np.array([1.,0,0]); b=np.cross(d0,a); M=26
    # ciambella: ciocche avvolte attorno al centro, a strati
    for n,k,br in((150,.80,.55),(170,.92,.8),(150,1.,1.),(40,1.05,1.1)):
        ph=rng.uniform(0,2*np.pi,n); s=np.linspace(0,1,M)[None]; q=ph[:,None]+s*rng.uniform(1.8,3.2,n)[:,None]; w0=rng.uniform(-.5,2.9,n)[:,None]; w=w0+(s-.5)*rng.uniform(.5,1.3,n)[:,None]
        rt=.0195*k; rc=R*.58; rad=np.cos(q)[...,None]*a+np.sin(q)[...,None]*b; N=np.cos(w)[...,None]*rad+np.sin(w)[...,None]*d0; P=C+rad*rc+N*(rt*np.array(1.))+0; f.add(P,.013,br*rng.uniform(.85,1.1,n),PIENE,.02,.335,rng,C,nor=N,tilt=.12,prof=((0,1),(1,1)),larg=((0,.15,.85,1),(.5,1,1,.4)))
def riccioli(t,f,rng,n,L,amp,passo,M,spinta,giu,w,br,strip,alza,viso=0):  # molle che escono dalla testa
    X,N=densi(t,n,rng); e=t.eye; L=L(X)*rng.uniform(.75,1.12,n); d=unit(N*spinta+unit(X-t.cen)*.6+rng.normal(size=(n,3))*.16); cur=X-N*.001; Q=[cur.copy()]; ds=(L/(M-1))[:,None]
    lato=np.where(X[:,0]>.012,1.,-1.)
    for s in range(1,M):
        d=unit(d+np.array([0,-giu,0]))
        if viso: q=np.clip((cur[:,2]-t.cz+.01)/.03,0,1)*np.clip((.078-np.abs(cur[:,0]))/.03,0,1); d=unit(d+np.c_[lato*.9*q,np.zeros(n),-.55*q]*viso)
        cur=cur+d*ds; h,m=t.su(cur,True); cur+=m*np.clip(alza*min(1,s/4)-h,0,.012)[:,None]; 
        if viso==1: tet=.024+rng.uniform(0,.008,n)*(s==1) if s==1 else tet; cur-=m*(np.clip(h-tet,0,.03)*.8*np.clip((cur[:,1]-e-.02)/.03,0,1))[:,None]  # in cima i ricci ricadono, non restano ritti
        Q.append(cur.copy())
    Q=np.stack(Q,1); Tn=unit(np.gradient(Q,axis=1)); a=unit(np.cross(Tn,[.3,.2,1.])); b=np.cross(Tn,a); u=np.linspace(0,1,M)[None]*L[:,None]; ph=rng.uniform(0,6.28,n)[:,None]; vv=rng.choice([-1,1],n)[:,None]; q=ph+vv*2*np.pi*u/(passo*rng.uniform(.8,1.25,n)[:,None]); r=amp*rng.uniform(.7,1.3,n)[:,None]*np.clip(u/.012,0,1); H=np.cos(q)[...,None]*a+np.sin(q)[...,None]*b; Q=Q+H*r[...,None]
    fc=((np.abs(Q[...,0])<(.060 if viso else .052))&(Q[...,2]>t.cz+(.02 if viso else .035))&(Q[...,1]<e+(.055 if viso else .045))&(Q[...,1]>e-.14)).any(1); k=~fc; r_=np.linalg.norm(Q-t.cen,axis=2); prof=np.interp(np.linspace(0,1,M),[0,.25,1],[.35,.65,1.12]); 
    f.add(Q[k],w,br*rng.uniform(.7,1.15,k.sum()),strip,.008,.346,rng,t.cen,nor=unit(unit(Q[k]-t.cen)*.8+H[k]*.5),tilt=.5,prof=(np.linspace(0,1,M),prof),larg=((0,.1,.8,1),(.6,1,1,.6)))
def afro(t,f,rng):
    e=t.eye; L=lambda X:np.interp(X[:,1]-e,[-.08,-.02,.05,.12],[.018,.038,.054,.058])*(1-.30*np.clip((X[:,2]-t.cz+.01)/.04,0,1))*(1 if t.sex=='donna' else .62); 
    riccioli(t,f,rng,2600,lambda X:L(X)*.8,.0030,.012,17,1.,.0,.011,.75,PIENE,.004); riccioli(t,f,rng,2400,lambda X:L(X)*1.15,.0038,.014,17,1.,.0,.010,1.,PIENE,.004)
def ricci(t,f,rng):
    e=t.eye; don=t.sex=='donna'; L=lambda X:np.interp(X[:,1]-e,[-.09,-.02,.06,.12],[.08,.13,.19,.215] if don else [.02,.035,.065,.075]); 
    if don:
        for n,k,br,al in((900,.85,.65,.004),(900,1.,.85,.010),(700,1.05,1.05,.016)): riccioli(t,f,rng,n,lambda X:L(X)*k,.0058,.034,40,.35,.26,.014,br,PIENE,al,1)
    else:
        for n,k,br,al in((1500,.8,.65,.004),(1500,1.05,1.,.008)): riccioli(t,f,rng,n,lambda X:L(X)*k,.0046,.024,18,.6,.13,.011,br,PIENE,al,.6)
def frangetta(sex):  # ciocche che scendono dalla sommità alla fronte, da unire a una chioma
    t=Testa(sex); f=Foglio(); rng=np.random.default_rng(5); e=t.eye; F=t.F; z=t.cz+np.interp(F[:,1]-e,t.ky,t.k); ok=(F[:,1]>e+.066)&(F[:,2]>t.cz-.012)&(np.abs(F[:,0])<.058); Fr,FN=F[ok],t.FN[ok]
    for n,al,st,w,b in((150,.0035,PIENE,.017,.6),(170,.0060,PIENE,.015,.8),(170,.0085,PIENE,.013,1.),(70,.0100,RADE,.011,1.1)):
        k=t.sparse(n,rng,Fr); X,N=Fr[k],FN[k]; fine=e+.031+np.abs(X[:,0])*-.10+rng.normal(size=n)*.0025; M=22; L=np.full(n,.17); q0=rng.normal(size=n)*.05
        v=lambda P:np.stack([P[:,0]*3.2+q0,-np.interp(P[:,1]-e,[.03,.105],[1.4,.35]),np.ones(n)*.9],-1); Q=cresci(t,X,N,L,v,lambda s:np.minimum(al,.0015+s*.05),40,.6)
        y=Q[...,1]; W_=np.zeros((n,M,3)); buone=np.zeros(n,bool)
        for i in range(n):
            j=np.argmax(y[i]<fine[i])
            if j>4: a=j-1+(y[i,j-1]-fine[i])/max(y[i,j-1]-y[i,j],1e-6); u=np.linspace(0,a,M); q=np.minimum(np.floor(u).astype(int),38); c=(u-q)[:,None]; W_[i]=Q[i,q]*(1-c)+Q[i,q+1]*c; buone[i]=True
        f.add(W_[buone],w,b*rng.uniform(.86,1.1,buone.sum()),st,.008,.346,rng,t.cen,tilt=.15)
    return tuple(map(np.concatenate,f.l))
def barba(t,f,rng,lunga=False):
    from PIL import Image
    b=BASE[t.sex]; m=np.asarray(Image.open(f'{W}out/barba-zona.png').convert('L'))/255.; P=rd(b+'-fin-pos.bin'); U=rd(b+'-0-uv.bin',2); H,Wd=m.shape; v=m[np.clip((U[:,1]*H).astype(int),0,H-1),np.clip((U[:,0]*Wd).astype(int),0,Wd-1)]; d,j=cKDTree(P).query(t.T); v=v[j]; e=t.eye; y=t.T[:,1]-e
    ok=v>.5; F,FN=t.F,t.FN; t.F,t.FN=t.T[ok],t.TN[ok]; X,N=densi(t,9000,rng); t.F,t.FN=F,FN; n=len(X); y=X[:,1]-e; lab=np.clip(1-np.hypot(X[:,0]/.032,(y+.066)/.013),0,1); mento=np.clip((-y-.075)/.03,0,1)*np.clip(1-np.abs(X[:,0])/.05,0,1); base=(.0055 if not lunga else .012+.016*mento)*np.interp(y,[-.05,-.02],[1,.55]); L=base*rng.uniform(.7,1.2,n)
    g=rng.normal(size=(n,3))*.25; vv=lambda P:np.stack([np.sign(P[:,0])*.15*(np.abs(P[:,0])<.03),-np.ones(n),.25*np.ones(n)],-1)+g; Q=cresci(t,X,N,L,vv,lambda s:.0006+s*L*(.35 if not lunga else .45),7,.8); f.add(Q,.0050,rng.uniform(.65,1.1,n),PIENE,.03,.13 if not lunga else .32,rng,t.cen,prof=((0,.3,1),(.6,.9,1.1)),tilt=.4)
def barba_lunga(t,f,rng): barba(t,f,rng,True)
if __name__=='__main__':
    t=Testa(sys.argv[1])
    for n in sys.argv[2:]: f=Foglio(); globals()[n](t,f,np.random.default_rng(11)); f.salva(sys.argv[1],n)
