# cartamodello di un vero jeans a cinque tasche, disegnato sulle misure del corpo: cavallo all'altezza dell'inguine,
# gamba dritta, forcella davanti corta e dietro lunga, cintura sagomata. uso: python3 jeans.py <donna|uomo> [jeans|pantaloni|cargo|bermuda|pantaloncini]
import sys,pickle,numpy as np,cade
from scipy.spatial import ConvexHull,Delaunay
from scipy.interpolate import PchipInterpolator as Pc
class Path:  # punto dentro un poligono
    def __init__(s,p): s.p=p
    def contains_points(s,g):
        a,b=s.p[:-1],s.p[1:]; y=g[:,1:2]; m=(a[:,1]>y)!=(b[:,1]>y); x=a[:,0]+(y-a[:,1])*(b[:,0]-a[:,0])/np.where(b[:,1]==a[:,1],1e-12,b[:,1]-a[:,1]); return (m&(g[:,:1]<x)).sum(1)%2==1
W='/tmp/work/sarto/'; RES=.0095; HC=.038
MIS=dict(donna=dict(top=1.022,agio=.026,vita=.008,gin=.425,orlo=.375,fondo=.058,ef=.040,eb=.100,tilt=.030),uomo=dict(top=1.118,agio=.045,vita=.012,gin=.470,orlo=.415,fondo=.066,ef=.045,eb=.112,tilt=.030))
def corpo0(sex):
    pose,F,N,_=cade.corpo(sex); P=pose(0); arm=(N['W']*np.isin(N['J'],[k for k,z in enumerate(N['names']) if z.startswith(('upperarm','lowerarm','hand','thumb','index','middle','ring','pinky'))])).sum(1)>.4
    e=np.concatenate([F[:,[0,1]],F[:,[1,2]],F[:,[2,0]]]); e=e[~arm[e].any(1)]
    def sez(ax,v):
        a,b=P[e[:,0]],P[e[:,1]]; m=(a[:,ax]-v)*(b[:,ax]-v)<0; u=(v-a[m,ax])/(b[m,ax]-a[m,ax]); return a[m]+u[:,None]*(b[m]-a[m])
    q=sez(0,0.); return sez,q[(q[:,1]>.6)&(q[:,1]<1.1)][:,1].min(),N
def ricampiona(p,n):
    p=np.asarray(p); s=np.r_[0,np.cumsum(np.linalg.norm(np.diff(p,axis=0),axis=1))]; t=np.linspace(0,s[-1],n); return np.c_[np.interp(t,s,p[:,0]),np.interp(t,s,p[:,1])]
lung=lambda p:np.linalg.norm(np.diff(p,axis=0),axis=1).sum()
def maglia(b):  # triangoli regolari dentro un contorno fitto
    lo,hi=b.min(0),b.max(0); h=RES*.866; g=np.array([(x+(RES/2 if k%2 else 0),y) for k,y in enumerate(np.arange(lo[1],hi[1],h)) for x in np.arange(lo[0]-RES,hi[0]+RES,RES)]); pa=Path(np.r_[b,b[:1]])
    from scipy.spatial import cKDTree
    g=g[pa.contains_points(g)]; g=g[cKDTree(b).query(g)[0]>RES*.62]; V=np.r_[b,g]; T=Delaunay(V).simplices; c=V[T].mean(1); T=T[pa.contains_points(c)]; a=V[T]; ar=(a[:,1,0]-a[:,0,0])*(a[:,2,1]-a[:,0,1])-(a[:,1,1]-a[:,0,1])*(a[:,2,0]-a[:,0,0]); T=T[np.abs(ar)>1e-8]; ar=ar[np.abs(ar)>1e-8]; T[ar<0]=T[ar<0][:,::-1]; return V,T
# gli altri pantaloni: stessa costruzione, altre misure. corto: quota dell'orlo rispetto a inguine (i) o ginocchio (g)
ALTRI=dict(jeans=dict(donna={},uomo={}),pantaloni=dict(donna=dict(agio=.050,gin=.440,orlo=.365,fondo=.056),uomo=dict(agio=.060,gin=.480,orlo=.390,fondo=.062)),cargo=dict(donna=dict(agio=.075,vita=.012,gin=.500,orlo=.420,eb=.108),uomo=dict(agio=.090,vita=.016,gin=.540,orlo=.450,eb=.118)),
 bermuda=dict(donna=dict(agio=.050,gin=.470,orlo=.42,corto=('g',.035)),uomo=dict(agio=.070,gin=.540,orlo=.47,corto=('g',.030))),pantaloncini=dict(donna=dict(agio=.050,gin=.52,orlo=.44,corto=('i',-.085)),uomo=dict(agio=.075,gin=.56,orlo=.48,corto=('i',-.150))))
def disegna(sex,capo='jeans'):
    m={**MIS[sex],**ALTRI[capo][sex]}; sez,ing,N=corpo0(sex); yc=ing-.010; yt=m['top']; yw=yt-HC; c=lambda y:ConvexHull(sez(1,y)[:,[0,2]]).area
    Ch=max(c(y) for y in np.arange(yc+.03,yw,.02))+m['agio']; Ww=c(yw)+m['vita']; Wt=c(yt)+m['vita']; yf=m['fondo']; yk=N['B']['calf_l'][1,3]+.02; ye=yf if 'corto' not in m else (yk if m['corto'][0]=='g' else yc)+m['corto'][1]; yh=yc+.075
    print(sex,'inguine',round(ing,3),'fianchi',round(Ch,3),'vita',round(Ww,3),round(Wt,3))
    def pezzo(q,ext,lato,tilt,alza,kw,ow,sp):  # x: 0 fianco, cresce verso l'interno
        cx=(q+ext)/2+sp; xs=Pc([yf,yk,yc-.02,yh,yw],[cx-ow/2,cx-kw/2,.004,0,q-tilt-lato]); ys=np.linspace(yw,ye,160); fianco=np.c_[xs(ys),ys]
        x0,x1=q-tilt,q; ya=yc+.078; t=np.linspace(0,1,40); ret=np.c_[x0+(x1-x0)*t,(yw+alza)+(ya-yw-alza)*t]; a=np.linspace(0,np.pi/2,60); cur=np.c_[x1+ext*(1-np.cos(a))**.9,ya-(ya-yc)*np.sin(a)**.9]; cav=np.r_[ret,cur[1:]]
        xi=Pc([yf,yk,yc-.09,yc-.03,yc],[cx+ow/2,cx+kw/2,(q+ext)*.55+(cx+kw/2)*.45-.012,q+ext-.018,q+ext]); ys=np.linspace(yc,ye,140); interno=np.c_[xi(ys),ys]
        return dict(vita=np.array([fianco[0],cav[0]]),cav=cav,interno=interno,orlo=np.array([interno[-1],fianco[-1]]),fianco=fianco)
    D=dict(f=pezzo(Ch/4-.008,m['ef'],Ww/4-.004,.010,0.,m['gin']/2-.010,m['orlo']/2-.010,0.),b=pezzo(Ch/4+.008,m['eb'],Ww/4+.004,m['tilt'],.022,m['gin']/2+.010,m['orlo']/2+.010,-.016))
    print('  interno',[round(lung(D[k]['interno']),3) for k in'fb'],'fianco',[round(lung(D[k]['fianco']),3) for k in'fb'],'coscia',round(sum(D[k]['interno'][0,0]-D[k]['fianco'][:,0].min() for k in'fb'),3),'cavallo',[round(lung(D[k]['cav']),3) for k in'fb'])
    nn={k:int(round(np.mean([lung(D[p][k]) for p in'fb'])/RES))+1 for k in('interno','fianco')}; n1={(p,k):int(round(lung(D[p][k])/RES))+1 for p in'fb' for k in('vita','cav','orlo')}
    # sezioni del corpo: il pannello parte già avvolto, un dito fuori dalla pelle
    def strada(y,dav):
        q=sez(1,y)[:,[0,2]]; s=1 if dav else -1; sopra=y>ing+.004
        if sopra: H=ConvexHull(q); p=q[H.vertices]; k=p.argmax(0)[0]; p=np.roll(p,-k,0); p=p if (p[1:len(p)//4+1,1].mean()-p[0,1])*s>0 else np.r_[p[:1],p[1:][::-1]]; j=np.argmax(p[:,0]<0); a,b=p[j-1],p[j]; cf=a+(b-a)*a[0]/(a[0]-b[0]); zm=(q[:,1].min()+q[:,1].max())/2-.01; w=np.r_[p[:j],[cf]]; ce=np.array([.06,zm]); w=w+cade.unit(w-ce)*.02; w[-1,0]=.0; k1=len(w)-1; w=np.r_[w,[[0.002,zm]]]
        else: q=q[q[:,0]>0]; H=ConvexHull(q); p=q[H.vertices]; k=p.argmax(0)[0]; p=np.roll(p,-k,0); p=p if (p[1:len(p)//4+1,1].mean()-p[0,1])*s>0 else np.r_[p[:1],p[1:][::-1]]; j=p.argmin(0)[0]; ce=(q.min(0)+q.max(0))/2; w=p[:j+1]; w=w+cade.unit(w-ce)*.02; w[:,0]=np.maximum(w[:,0],.002); k1=None
        L=np.r_[0,np.cumsum(np.linalg.norm(np.diff(w,axis=0),axis=1))]; return w,L,(L[k1] if k1 else L[-1])
    ST={}
    def posa(p,xy,sg):
        d=D[p]; o=np.zeros((len(xy),3)); Yc=np.minimum.accumulate(d['cav'][:,1])
        for i,(x,y) in enumerate(xy):
            k=(p,round(np.clip(y,.06,yw+.05)/.006)); 
            if k not in ST: ST[k]=strada(k[1]*.006,p=='f')
            w,L,cf=ST[k]; xl=np.interp(-y,-d['fianco'][:,1],d['fianco'][:,0]); q=d['cav'][39,0]; ext=d['cav'][-1,0]-q
            if y>yc: xr=np.interp(-y,-Yc,d['cav'][:,0]); fine=cf+(L[-1]-cf)*np.clip((xr-q)/ext,0,1)
            else: xr=np.interp(-y,-d['interno'][:,1],d['interno'][:,0]); fine=L[-1]
            s=np.clip((x-xl)/max(xr-xl,1e-6),0,1)*fine; o[i]=[np.interp(s,L,w[:,0])*sg,y,np.interp(s,L,w[:,1])]
        return o
    V=[];U=[];F=[];lab=[];nomi=[];lati={};off=0
    for p,sg in(('f',1),('f',-1),('b',1),('b',-1)):
        d=D[p]; e=[ricampiona(d['vita'],n1[p,'vita']),ricampiona(d['cav'],n1[p,'cav']),ricampiona(d['interno'],nn['interno']),ricampiona(d['orlo'],n1[p,'orlo']),ricampiona(d['fianco'][::-1],nn['fianco'])]
        b=np.concatenate([q[:-1] for q in e]); st=np.r_[0,np.cumsum([len(q)-1 for q in e])]; v,t=maglia(b); nb=len(b); nome=f"pant_{p}_{'l' if sg>0 else 'r'}"
        for j,k in enumerate(('vita','cav','interno','orlo','fianco')): lati[nome,k]=off+(np.arange(st[j],st[j+1]+1)%nb)
        lati[nome,'fianco']=lati[nome,'fianco'][::-1]; f=-1. if (p=='f')==(sg>0) else 1.; u=v*[f,1]; t=t if f>0 else t[:,::-1]
        V.append(posa(p,v,sg)); U.append(u); F.append(t+off); lab+=[len(nomi)]*len(v); nomi.append(nome); off+=len(v)
    # cintura: un pezzo solo che gira dal bottone al bottone
    giro=[('pant_f_l',-1),('pant_b_l',1),('pant_b_r',-1),('pant_f_r',1)]; idx=[]; 
    for k,(nm,vs) in enumerate(giro): q=lati[nm,'vita'][::vs]; idx.append(q if k==0 else q)
    sotto=[]; [sotto.append(i) for q in idx for i in q]  # con i doppi agli incroci
    AV=np.concatenate(V); AU=np.concatenate(U); s=[0.]; 
    for a,b in zip(sotto[:-1],sotto[1:]): s.append(s[-1]+(np.linalg.norm(AU[a]-AU[b]) if lab[a]==lab[b] else 0.))
    s=np.array(s); uni=np.r_[True,np.diff(s)>1e-9]; su=s[uni]; Wb=su[-1]; nr=5; nc=len(su); X3=np.zeros((nr,nc,3)); base=np.array([AV[i] for i in sotto])[uni]
    for r_ in range(nr): X3[r_]=base+[0,HC*r_/(nr-1),0]
    uu=np.stack([np.tile(su,(nr,1)),np.repeat(np.arange(nr)[:,None]*HC/(nr-1),nc,1)],-1).reshape(-1,2); dW=max(Wb-Wt,1e-3); R=HC*Wb/dW; an=uu[:,0]/R; us=np.c_[(R-uu[:,1])*np.sin(an),R-(R-uu[:,1])*np.cos(an)]
    q=np.arange((nr-1)*nc).reshape(nr-1,nc)[:,:-1].ravel(); T=np.r_[np.c_[q,q+1,q+nc],np.c_[q+1,q+nc+1,q+nc]]; V.append(X3.reshape(-1,3)); F.append(T+off); lab+=[4]*(nr*nc); nomi.append('wb')
    U=np.concatenate(U+[uu]); Us=np.concatenate([AU,us]); V=np.concatenate(V); F=np.concatenate(F); lab=np.array(lab); n=len(V); pa=np.arange(n)
    def r(a):
        while pa[a]!=a: pa[a]=pa[pa[a]]; a=pa[a]
        return a
    def cuci(A,B):
        for a,b in zip(A,B): pa[r(a)]=r(b)
    for x in'lr': cuci(lati['pant_f_'+x,'fianco'],lati['pant_b_'+x,'fianco']); cuci(lati['pant_f_'+x,'interno'],lati['pant_b_'+x,'interno'])
    cuci(lati['pant_f_l','cav'],lati['pant_f_r','cav']); cuci(lati['pant_b_l','cav'],lati['pant_b_r','cav']); cw=np.cumsum(uni)-1; cuci(sotto,off+cw); cuci(off+np.arange(nr)*nc,off+np.arange(nr)*nc+nc-1)
    rt=np.array([r(i) for i in range(n)]); _,glob=np.unique(rt,return_inverse=True); o=np.argsort(glob,kind='stable'); g=glob[o]; k=np.where(g[1:]==g[:-1])[0]; S=np.c_[o[k],o[k+1]]
    print('  vertici',n,'cuciture',len(S),'cintura',round(Wb,3)); linee={p:{k:D[p][k] for k in D[p]} for p in D}
    return dict(V=V*100,U=U*100,Us=Us*100,F=F,S=S,glob=glob,lab=lab,nomi=nomi,vl={},mio=dict(yw=yw,yc=yc,yt=yt,yk=yk,ye=ye,linee=linee,Wb=Wb))
if __name__=='__main__':
    sex=sys.argv[1]; c=sys.argv[2] if len(sys.argv)>2 else 'jeans'; pickle.dump(disegna(sex,c),open(W+f'{sex}_{c}.pkl','wb'))
