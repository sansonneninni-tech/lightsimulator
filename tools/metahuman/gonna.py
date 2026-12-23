# gonne vere: davanti, dietro e cintura. La mini è dritta e un po' svasata con le pinces, le altre sono tagliate a ruota
# (settori di cerchio) e le pieghe nascono dal peso. uso: python3 gonna.py donna <minigonna|gonna|gonna-lunga> [stoffa]
import sys,pickle,numpy as np,cade,tessuto as T
from jeans import corpo0,ricampiona,maglia,lung,RES,W
from scipy.spatial import ConvexHull,cKDTree
from scipy.interpolate import PchipInterpolator as Pc
HC=.030; TOP=1.045
C={'minigonna':dict(orlo=.625),'gonna':dict(orlo=.47,ruota=1.25),'gonna-lunga':dict(orlo=.115,ruota=.78)}  # ruota: apertura di mezza gonna in radianti
def disegna(sex,capo):
    c_=C[capo]; sez,ing,N=corpo0(sex); yt=TOP; yw=yt-HC; c=lambda y:ConvexHull(sez(1,y)[:,[0,2]]).area; Ww=c(yw)+.012; Wt=c(yt)+.010; yc=ing; Lg=yw-c_['orlo']; yh=ing+.085; Ch=max(c(y) for y in np.arange(yc+.03,yw,.02))+.030
    print(sex,capo,'vita',round(Ww,3),'fianchi',round(Ch,3),'lunga',round(Lg,3))
    a_=c_.get('ruota'); D={}
    for p in'fb':
        h=Ww/4+(.003 if p=='f' else -.003)
        if a_:
            R0=2*h/a_; t=np.linspace(-a_/2,a_/2,120); arco=lambda r:np.c_[r*np.sin(t),yw+R0-r*np.cos(t)]; v=arco(R0); o=arco(R0+Lg); D[p]=dict(vita=v,orlo=o[::-1],fd=np.array([v[-1],o[-1]]),fs=np.array([o[0],v[0]]),R0=R0)
        else:
            h2=Ch/4+(.002 if p=='f' else -.002); x_=Pc([yw-Lg,yh,yh+.05,yw],[h2+.020,h2,h2-.008,h+.010]); ys=np.linspace(yw,yw-Lg,120); fd=np.c_[x_(ys),ys]; cu=lambda y0,w,al:np.c_[(q:=np.linspace(-w,w,90)),y0+al*(q/w)**2]; v=cu(yw-.010,h+.010,.010); o=cu(yw-Lg-.006,fd[-1,0],.006); D[p]=dict(vita=v,orlo=o[::-1],fd=fd,fs=(fd*[-1,1])[::-1],R0=None)
    nf=int(round(lung(D['f']['fd'])/RES))+1; ST={}
    def anello(y):  # sezione del corpo a quella quota, un dito fuori, per angolo dal fianco sinistro
        k=round(np.clip(y,.12,yw+.04)/.006)
        if k not in ST:
            q=sez(1,k*.006)[:,[0,2]]; H=ConvexHull(q); p=q[H.vertices]; m=(p.min(0)+p.max(0))/2; ST[k]=(p,m)
        return ST[k]
    pg,mg=anello(yh)
    def giro(p,m,sg,n=240):  # mezzo giro dal fianco destro (-x) al sinistro (+x), davanti o dietro
        u=p-m; an=np.arctan2(u[:,1]*sg,u[:,0]); q=np.r_[p,p[:1]]; s=np.linspace(0,1,40)[:-1]; e=np.concatenate([q[i]+(q[i+1]-q[i])*s[:,None] for i in range(len(p))]); u=e-m; an=np.arctan2(u[:,1]*sg,u[:,0]); k=(an>=0); o=np.argsort(-an[k]); w=e[k][o]; return ricampiona(w,n)
    def posa(p,xy):
        sg=1 if p=='f' else -1; d=D[p]; o=np.zeros((len(xy),3)); cache={}
        for i,(x,y) in enumerate(xy):
            if a_: r=np.hypot(x,yw+d['R0']-y); f=np.arctan2(x,yw+d['R0']-y)/a_+.5; l=r-d['R0']; apre=a_*2/(2*np.pi); fu=max(0,l-.10)*apre*.93; Y=yw-l*np.sqrt(1-(apre*.93*np.clip((l-.10)/.02,0,1))**2)
            else: Y=y; xl=np.interp(-min(max(y,yw-Lg),yw),-d['fd'][:,1],d['fd'][:,0]); f=x/xl/2+.5; fu=0.
            k=round(np.clip(max(Y,yh) if Y<yh else Y,.1,1.1)/.004)
            if k not in cache: b,m=anello(k*.004); g=giro(b,m,sg); w=cade.unit(g-m); cache[k]=(g,w)
            g,w=cache[k]; j=np.clip(f,0,1)*(len(g)-1); z=[np.interp(j,np.arange(len(g)),g[:,q]+w[:,q]*(.018+fu)) for q in(0,1)]; o[i]=[z[0],Y,z[1]]
        return o
    V=[];U=[];F=[];lab=[];nomi=[];lati={};off=0
    for p in'fb':
        d=D[p]; e=[ricampiona(d['vita'],int(round(lung(d['vita'])/RES))+1),ricampiona(d['fd'],nf),ricampiona(d['orlo'],int(round(lung(d['orlo'])/RES))+1),ricampiona(d['fs'],nf)]; b=np.concatenate([q[:-1] for q in e]); st=np.r_[0,np.cumsum([len(q)-1 for q in e])]
        v,t=maglia(b[::-1]); nb=len(b); inv=nb-1-np.arange(nb); nome='gonna_'+p
        for j,k in enumerate(('vita','fd','orlo','fs')): lati[nome,k]=off+inv[np.arange(st[j],st[j+1]+1)%nb]
        lati[nome,'fs']=lati[nome,'fs'][::-1]; V.append(posa(p,v)); U.append(v*[1 if p=='f' else -1,1]); F.append((t if p=='f' else t[:,::-1])+off); lab+=[len(nomi)]*len(v); nomi.append(nome); off+=len(v)
    AV=np.concatenate(V); AU=np.concatenate(U); sotto=list(lati['gonna_f','vita'][::-1])+list(lati['gonna_b','vita']); s=[0.]
    for a,b in zip(sotto[:-1],sotto[1:]): s.append(s[-1]+(np.linalg.norm(AU[a]-AU[b]) if lab[a]==lab[b] else 0.))
    s=np.array(s); uni=np.r_[True,np.diff(s)>1e-9]; su=s[uni]; Wb=su[-1]; nr=4; nc=len(su); base=np.array([AV[i] for i in sotto])[uni]; X3=np.stack([base*[1,0,1]+[0,yw+HC*k/(nr-1),0] for k in range(nr)])
    uu=np.stack([np.tile(su,(nr,1)),np.repeat(np.arange(nr)[:,None]*HC/(nr-1),nc,1)],-1).reshape(-1,2); R=HC*Wb/max(Wb-Wt,1e-3); an=uu[:,0]/R; us=np.c_[(R-uu[:,1])*np.sin(an),R-(R-uu[:,1])*np.cos(an)]
    q=np.arange((nr-1)*nc).reshape(nr-1,nc)[:,:-1].ravel(); t=np.r_[np.c_[q,q+1,q+nc],np.c_[q+1,q+nc+1,q+nc]]; V.append(X3.reshape(-1,3)); F.append(t[:,::-1]+off); lab+=[2]*(nr*nc); nomi.append('wb')
    V=np.concatenate(V); Us=np.concatenate([AU,us]); U=np.concatenate([AU,uu]); F=np.concatenate(F); lab=np.array(lab); n=len(V); pa=np.arange(n)
    def r(a):
        while pa[a]!=a: pa[a]=pa[pa[a]]; a=pa[a]
        return a
    def cuci(A,B):
        for a,b in zip(A,B): pa[r(a)]=r(b)
    cuci(lati['gonna_f','fd'],lati['gonna_b','fd']); cuci(lati['gonna_f','fs'],lati['gonna_b','fs']); cuci(sotto,off+np.cumsum(uni)-1); cuci(off+np.arange(nr)*nc,off+np.arange(nr)*nc+nc-1)
    rt=np.array([r(i) for i in range(n)]); _,glob=np.unique(rt,return_inverse=True); o=np.argsort(glob,kind='stable'); g=glob[o]; k=np.where(g[1:]==g[:-1])[0]; S=np.c_[o[k],o[k+1]]
    rng=np.random.default_rng(5); V[:off]+=rng.normal(size=(off,3))*.0008*[1,0,1]
    print('  vertici',n,'cintura',round(Wb,3),'orlo m',round(sum(lung(D[p]['orlo']) for p in'fb'),2)); return dict(V=V*100,U=U*100,Us=Us*100,F=F,S=S,glob=glob,lab=lab,nomi=nomi,vl={},mio=dict(tipo='gonna',capo=capo,yw=yw,yc=yc,yt=yt,ye=.5,linee=D,Wb=Wb,ruota=a_))
def cuoci(sex,capo):
    from PIL import Image,ImageDraw
    from scipy.ndimage import distance_transform_edt as edt,gaussian_filter as gf
    from denim import fitta,lisci,su,R,OUT
    r=pickle.load(open(W+f'{sex}_{capo}_fatto.pkl','rb')); m=r['mio']; U,S=T.disponi(r); lab=r['lab']; px=S/R; rng=np.random.default_rng(3); mini=capo=='minigonna'
    tmp=Image.new('L',(R,R),255); dr=ImageDraw.Draw(tmp); [dr.polygon([tuple(v) for v in (U[t]*R-.5).tolist()],fill=int(lab[t[0]])) for t in r['Fu']]
    lb=np.asarray(tmp).astype(int); dent=lb<255; yy,xx=(np.mgrid[:R,:R]+.5)*px; H=np.zeros((R,R)); D=np.ones((R,R)); gr=lisci(.8,1,rng)
    if mini: tw=np.sin((xx+yy)/.0016*2*np.pi); H+=tw*.00003+gr*.00003; D*=1+gr*.012+.012*su(lisci(3,2,rng))
    else: H+=lisci((2.4,.7),1,rng)*.00002; D*=1+gr*.006
    for i,nome in enumerate(r['nomi']):
        sel=lb==i; jj,ii=np.where(sel); q=(slice(max(jj.min()-6,0),jj.max()+7),slice(max(ii.min()-6,0),ii.max()+7)); v0=np.where(lab==i)[0][0]; du=U[v0]*S-r['U'][v0]; x=xx[q]-du[0]; y=yy[q]-du[1]; mk=sel[q]; sh=y.shape; Hq=np.zeros(sh); Dq=np.ones(sh); P=np.c_[x.ravel()*(-1 if nome=='gonna_b' else 1),y.ravel()]
        def dist(p,mx=.05): pp,t=fitta(p); d,j=cKDTree(pp).query(P,distance_upper_bound=mx); ok=j<len(pp); s=np.zeros(len(P)); s[ok]=t[j[ok]]; return np.where(ok,d,mx).reshape(sh),s.reshape(sh)
        def filo(d,s,k=1.):
            nonlocal Hq,Dq
            e=np.exp(-(d/.0006)**2)*np.clip(1.6*np.cos(2*np.pi*s/.0028)+1.1,0,1)*k; Hq+=.0003*e-.0003*np.exp(-(d/.0016)**2)*k; Dq*=(1+.08*e)*(1-.12*np.exp(-(d/.0016)**2)*k)
        if nome=='wb': Dq*=1-.34*np.exp(-(y/.0016)**2); Hq+=.0006+.0006*np.exp(-((y-HC+.003)/.002)**2); mini and [filo(np.abs(y-h),x) for h in(.0025,HC-.0030)]; zp=np.exp(-(np.minimum(x,m['Wb']-x)/.0011)**2); Dq*=1-.4*zp
        else:
            l=m['linee'][nome[-1]]; d1,_=dist(l['fd']); d2,_=dist(l['fs']); d=np.minimum(d1,d2); k=1. if mini else .5; Hq+=k*(.0008*np.exp(-((d-.004)/.0032)**2)-.0013*np.exp(-(d/.0011)**2)); Dq*=1-.32*k*np.exp(-(d/.0013)**2); do,so=dist(l['orlo']); h=.026 if mini else .012
            Hq+=.0005*(do<h); filo(np.abs(do-h),so,1. if mini else .7); dv,_=dist(l['vita']); Dq*=1-.20*np.exp(-(dv/.003)**2)
            if mini:  # pinces e tasche a filetto
                lp=.085 if nome[-1]=='f' else .115; xp=.072; e=np.abs(np.abs(x)-xp+(m['yw']-y)*(-.06)); k_=np.clip((y-m['yw']+lp)/.012,0,1); Hq-=.0010*np.exp(-(e/.0014)**2)*k_; Hq+=.0005*np.exp(-((e-.004)/.003)**2)*k_; Dq*=1-.20*np.exp(-(e/.0012)**2)*k_
        H[q]+=Hq*mk; D[q]=np.where(mk,D[q]*Dq,D[q])
    j=edt(~dent,return_distances=False,return_indices=True); H,D=(a[tuple(j)] for a in(H,np.clip(D,.3,1.5))); gy,gx=np.gradient(gf(H,.55),px); nz=1/np.sqrt(gx**2+gy**2+1); NN=np.stack([-gx*nz,-gy*nz,nz],2); sv=lambda a,n,q:Image.fromarray(np.clip(a,0,255).astype(np.uint8)).save(f'{OUT}capo-{sex}-{capo}-{n}.webp',quality=q,method=4); sv(NN*127.5+127.5,'n',88); sv(np.repeat((D*184)[...,None],3,2),'c',86); print(capo,'lato m',round(S,2))
if __name__=='__main__':
    sex,capo=sys.argv[1:3]
    if 'stoffa' in sys.argv: cuoci(sex,capo)
    else: pickle.dump(disegna(sex,capo),open(W+f'{sex}_{capo}.pkl','wb'))
