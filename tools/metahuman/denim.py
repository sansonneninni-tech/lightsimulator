# il denim del jeans, disegnato in centimetri veri sul cartamodello di jeans.py: patta, tasche, carré, impunture ocra, rivetti,
# etichetta, scolorito dall'uso. uso: python3 denim.py <donna|uomo>   scrive out/capo-<sex>-jeans-{c,col,n}.webp
import numpy as np,pickle,sys
from PIL import Image,ImageDraw
from scipy.ndimage import distance_transform_edt as edt,gaussian_filter as gf
from scipy.interpolate import LinearNDInterpolator
from scipy.spatial import cKDTree
import tessuto as T
OUT='/tmp/work/out/'; R=2048; FILO=np.array([196,150,96.]); RAME=np.array([158,104,66.])
EXTRA=dict(passante=(.013,.052),bottone=(.024,.024))
lisci=lambda a,s,r:gf(r.normal(size=(R//s,R//s)),a)/gf(r.normal(size=(R//s,R//s)),a).std()
su=lambda a:np.asarray(Image.fromarray(a.astype(np.float32)).resize((R,R),Image.BICUBIC)).astype(float)
def fitta(p,s=.0004):
    p=np.asarray(p,float); L=np.r_[0,np.cumsum(np.linalg.norm(np.diff(p,axis=0),axis=1))]; t=np.arange(0,L[-1],s); return np.c_[np.interp(t,L,p[:,0]),np.interp(t,L,p[:,1])],t
STILE=dict(jeans='jeans',pantaloni='sartoria',cargo='cargo',bermuda='chino',pantaloncini='jeans')
def cuoci(sex,capo='jeans'):
    global FILO
    st=STILE[capo]; jn=st=='jeans'; sa=st=='sartoria'; cg=st=='cargo'; FILO=np.array([196,150,96.]) if jn else None
    r=pickle.load(open(T.W+f'{sex}_{capo}_fatto.pkl','rb')); m=r['mio']; U,S=T.disponi(r); nomi=list(r['nomi']); lab=r['lab']; px=S/R; X=r['X1'][r['glob']]; rng=np.random.default_rng(7); yw,yc,yk=m['yw'],m['yc'],m['yk']; donna=sex=='donna'
    tmp=Image.new('L',(R,R),255); dr=ImageDraw.Draw(tmp)
    for t in r['Fu']: dr.polygon([tuple(v) for v in (U[t]*R-.5).tolist()],fill=int(lab[t[0]]))
    lb=np.asarray(tmp).astype(int); dent=lb<255; yy,xx=(np.mgrid[:R,:R]+.5)*px
    H=np.zeros((R,R)); D=np.ones((R,R)); C=np.zeros((R,R,3)); K=np.zeros((R,R))  # K: quanto si vede il colore proprio (filo, rame, pelle)
    def tinta(k,c): nonlocal C,K; k=np.clip(k,0,1); n=np.maximum(K,k); a=(k/np.maximum(n,1e-6))[...,None]; C=C*(1-a)+np.asarray(c,float)*a; K=n
    wn=lisci(1.2,2,rng); usura=su(lisci(2.2,4,rng)); H+=su(wn)*.00006
    # scolorito largo, dal capo indossato: davanti sulla coscia e sul ginocchio, dietro sul sedere e sotto
    lo=R//4; g=np.mgrid[:lo,:lo][::-1].reshape(2,-1).T/lo; campo=lambda v:su(np.nan_to_num(LinearNDInterpolator(U,v)(g).reshape(lo,lo)))
    alt=campo(X[:,1]); 
    # pieghe vere del capo: conca più scura, dosso consumato
    from scipy.sparse import coo_matrix
    F=r['F']; Y=r['X1']; n=len(Y); A=coo_matrix((np.ones(len(F)*6),(F[:,[0,1,1,2,2,0]].ravel(),F[:,[1,0,2,1,0,2]].ravel())),(n,n)).tocsr(); A.data[:]=1; dg=np.maximum(np.asarray(A.sum(1)),1); f=np.cross(Y[F[:,1]]-Y[F[:,0]],Y[F[:,2]]-Y[F[:,0]]); N=np.zeros((n,3)); [np.add.at(N,F[:,k],f) for k in range(3)]; N/=np.maximum(np.linalg.norm(N,axis=1,keepdims=True),1e-12); Z=Y
    for _ in range(24): Z=.5*Z+.5*(A@Z)/dg
    D*=1+np.clip(campo(((Y-Z)*N).sum(1)[r['glob']])/.0035,-1,1)*.13
    for i,nome in enumerate(nomi):
        sel=lb==i
        if not sel.any(): continue
        jj,ii=np.where(sel); a0,a1,b0,b1=max(jj.min()-6,0),jj.max()+7,max(ii.min()-6,0),ii.max()+7; q=(slice(a0,a1),slice(b0,b1)); v0=np.where(lab==i)[0][0]; du=U[v0]*S-r['U'][v0]; ux=xx[q]-du[0]; y=yy[q]-du[1]
        f_=1. if nome=='wb' else (-1. if (nome[5]=='f')==(nome[-1]=='l') else 1.); x=ux*f_; P=np.c_[x.ravel(),y.ravel()]; sh=x.shape; mk=sel[q]; Hq=np.zeros(sh); Dq=np.ones(sh)
        def dist(p,mx=.03): pp,t=fitta(p); d,j=cKDTree(pp).query(P,distance_upper_bound=mx); ok=j<len(pp); s=np.zeros(len(P)); s[ok]=t[j[ok]]; return np.where(ok,d,mx).reshape(sh),s.reshape(sh)
        def filo(d,s,dove=True,forte=1.):  # impuntura: punti di 3 mm in filo ocra che affondano nella tela
            nonlocal Hq,Dq
            tr=np.clip(1.6*np.cos(2*np.pi*s/.0033)+1.1,0,1); k=np.exp(-(d/.00074)**2)*tr*dove*forte; 
            if jn: kk=np.zeros((R,R)); kk[q]=k*mk; tinta(kk,FILO*.86)
            else: Dq*=1+.16*k
            Hq+=(.00045*k-.0004*np.exp(-(d/.0016)**2)*dove)*mk; Dq*=1-.16*np.exp(-(d/.0022)**2)*dove
        def rivetto(c):
            nonlocal Hq,Dq
            d=np.hypot(x-c[0],y-c[1]); kk=np.zeros((R,R)); kk[q]=np.clip((.0046-d)/.0006,0,1)*mk; cc=np.zeros((R,R,3)); lu=1+.35*((x-c[0])*.4+(y-c[1])*.9)/.0046-.35*np.exp(-((d-.0021)/.0007)**2); cc[q]=RAME*lu[...,None]; tinta(kk,cc); Hq+=np.clip((.0046-d)/.0012,0,1)*.0011; Dq*=1-.35*np.exp(-((d-.0052)/.0011)**2)
        def bordo(d,lato):  # un pezzo cucito sopra: spigolo in rilievo, ombra accanto, consumo sullo spigolo
            nonlocal Hq,Dq
            Hq+=np.where(lato,np.minimum(d,.0016)/.0016*.0010,0); Dq*=np.where(lato,1+.20*np.exp(-(d/.0016)**2),1-.42*np.exp(-(d/.0020)**2))
        if nome=='wb':
            s,v=ux,y; Wb=m['Wb']; Hq+=.0006; ds=np.minimum(s,Wb-s)
            if not sa: [filo(np.abs(v-h),s,ds>.003) for h in(.0028,.0352)]; filo(np.abs(s-.0035),v); filo(np.abs(Wb-s-.0035),v)
            Dq*=1-.35*np.exp(-(v/.0016)**2); Dq*=1+.14*np.exp(-((v-.0375)/.002)**2)
            if jn:  # etichetta di pelle dietro a destra, liscia
              c0,c1=Wb/2+.050,Wb/2+.108; e=np.minimum(np.minimum(s-c0,c1-s),np.minimum(v+.002,.036-v)); kk=np.zeros((R,R)); kk[q]=np.clip(e/.0006,0,1); cc=np.zeros((R,R,3)); cc[q]=np.array([98,64,42.])*(1+.10*usura[q]-.25*np.exp(-(e/.0012)**2))[...,None]; tinta(kk,cc); Hq+=np.clip(e/.001,0,1)*.0010; k2=np.zeros((R,R)); k2[q]=np.exp(-((e-.0032)/.0006)**2)*(np.cos(2*np.pi*(s+v)/.0033)>-.4); tinta(k2,[206,158,98])
        else:
            L=m['linee'][nome[5]]; fi=L['fianco']; cv=L['cav']; it=L['interno']; ds,ss=dist(fi); di,si=dist(it); dc,sc=dist(cv); dv,_=dist(L['vita']); do=y-m['ye']; xs=np.interp(y,fi[::-1,1],fi[::-1,0]); cor=.5+.5*np.sin(ss/.011*2*np.pi+usura[q]*1.6); ci=.5+.5*np.sin(si/.011*2*np.pi+usura[q]*1.6)
            for d,c in((ds,cor),(di,ci)): Hq+=(1 if jn else .35 if sa else .6)*.0011*np.exp(-((d-.0045)/.0036)**2)*(.7+.3*c)-.0014*np.exp(-(d/.0012)**2); Dq*=1-.40*np.exp(-(d/.0014)**2); Dq*=1+(.17 if jn else 0)*np.exp(-((d-.0045)/.0030)**2)*c
            Hq+=.0008*np.exp(-((dc-.004)/.0034)**2)-.0014*np.exp(-(dc/.0012)**2); Dq*=1-.42*np.exp(-(dc/.0015)**2)
            sin=nome[-1]=='l'
            # orlo: doppio giro, una cucitura, il cordone scolorito
            if sa: Hq+=.0003*(do<.040)*np.exp(-np.abs(do-.02)/.02)
            else:
              or_=.0112 if jn else .024
              if not jn: Hq+=.0007*(do<or_+.001); Dq*=1-.18*np.exp(-((do-or_-.0015)/.0012)**2); filo(np.abs(do-or_),x)
            if jn: Hq+=.0009*(do<.0125); Dq*=1-.30*np.exp(-((do-.0132)/.0012)**2); filo(np.abs(do-.0112),x); co=.5+.5*np.sin((x*.8+do*.6)/.0095*2*np.pi+usura[q]); Dq*=1+(.10+.22*co)*np.exp(-((do-.003)/.004)**2); Hq+=.0005*co*(do<.011)
            if jn or cg: filo(np.abs(di-.0032),si,nome[5]=='b'); filo(np.abs(di-.0090),si,nome[5]=='b')
            if cg: filo(np.abs(ds-.0032),ss,nome[5]=='b'); filo(np.abs(ds-.0090),ss,nome[5]=='b')
            asse=(fi[-1,0]+it[-1,0])/2; ax=x-asse
            if nome[5]=='f':
                if jn: filo(np.abs(ds-.0030),ss,ss<.17)
                # tasca davanti
                a,b=.105,.074; x0=float(np.interp(yw,fi[::-1,1],fi[::-1,0])); t=np.linspace(0,np.pi/2,90); arco=np.c_[x0-.012+(a+.012)*np.sin(t)**1.0,yw-b*np.cos(t)-.004*0]; arco=np.c_[x0-.010+(a+.010)*np.sin(t),yw-b*np.cos(t)]
                if not jn:  # tasca a filo, obliqua
                    p0=np.array([x0+.040,yw]); p1=np.array([float(np.interp(yw-.165,fi[::-1,1],fi[::-1,0])),yw-.165]); d,s=dist([p0,p1]); n_=np.array([p0[1]-p1[1],-(p0[0]-p1[0])]); n_/=np.linalg.norm(n_); fuori=((x-p1[0])*n_[0]+(y-p1[1])*n_[1])>0; z_=(y>yw-.165); bordo(np.where(z_,d,.03),fuori); Dq*=np.where(~fuori&z_,.93,1); filo(np.abs(d-(.0055 if sa else .0070)),s,fuori&z_,.7 if sa else 1.)
                if jn: d,s=dist(arco,.05); dentro=(((x-x0+.010)/(a+.010))**2+((y-yw)/b)**2)<1; bordo(d,~dentro); Dq*=np.where(dentro,.90,1); Hq-=dentro*.0008; [filo(np.abs(d-h),s,~dentro) for h in(.0024,.0085)]; rivetto((x0+a-.004+.012,yw-.007)); xb=float(np.interp(yw-b,fi[::-1,1],fi[::-1,0])); rivetto((xb+.009,yw-b-.006))
                if jn and not sin:  # taschino dell'orologio, solo a destra
                    top=yw-.030; w0,w1=x0+.020,x0+.083; e=np.minimum(np.minimum(x-w0,w1-x),top-y); ins=dentro&(e>0); de,sd=dist([[w0,yw-.09],[w0,top],[w1,top],[w1,yw-.09]],.03); bordo(np.where(dentro,de,.03),ins)
                    for h in(.0022,.0068): filo(np.abs(top-y-h),x,ins)
                # patta: a sinistra la J
                cf=np.interp(-y,-np.minimum.accumulate(cv[:,1]),cv[:,0]); lun=.125 if donna else .140
                if sin:
                    yy_=np.linspace(yw,yw-lun+.045,40); vert=np.c_[np.interp(-yy_,-cv[:,1],cv[:,0])-.036,yy_]; t=np.linspace(0,np.pi/2,40); xf=float(np.interp(-(yw-lun),-cv[:,1],cv[:,0]))-.003; j_=np.c_[vert[-1,0]+(xf-vert[-1,0])*(1-np.cos(t)),vert[-1,1]-.045*np.sin(t)]; J=np.r_[vert,j_[1:]]; d,s=dist(J)
                    filo(d,s); xj=np.interp(y,J[::-1,1],J[::-1,0]); filo(np.abs(d-.0062),s,((x>xj-.0005)|(y<yw-lun))&jn); 
                    fl=(y>yw-lun)&(cf-x<.030); Hq+=.0006*fl; Hq+=.0008*np.exp(-((dc-.003)/.003)**2)*(y>yw-lun)
                    for (bx,by) in((xf-.012,yw-lun+.004),(vert[-1,0]+.003,yw-lun+.040)): k=np.exp(-((x-bx)/.0011)**4-((y-by)/.0042)**4)*(not sa); kk=np.zeros((R,R)); kk[q]=k*jn; jn and tinta(kk,FILO*.9); Hq+=.0006*k
                giu=y<yw-lun; (sa or filo(np.abs(dc-.0030),sc,giu&sin)); (jn and filo(np.abs(dc-.0088),sc,giu&sin))
                # consumo: coscia, ginocchio, baffi all'inguine
                if sa: pg_=np.exp(-(ax/.0011)**2)*np.clip((yc+.02-y)/.10,0,1); Hq+=.0009*np.exp(-(ax/.0030)**2)*np.clip((yc+.02-y)/.10,0,1); Dq*=1+.14*pg_  # piega stirata
                Dq*=1+jn*.30*np.exp(-(ax/.050)**2)*np.exp(-((y-(yk+.16))/.17)**2)+jn*.16*np.exp(-(ax/.055)**2)*np.exp(-((y-yk)/.07)**2)
                bx,by=float(cv[-1,0])-.03,yc+.045
                for k,(an,l,fz) in enumerate(((.05,.15,.8),(.26,.17,1),(.48,.16,.9),(-.18,.14,.6))):
                    ux_=-(x-bx)*np.cos(an)+(y-by)*np.sin(an); w_=(x-bx)*np.sin(an)+(y-by)*np.cos(an)-.10*ux_**2/.15-.010*k+.012; e=np.clip(ux_/.03,0,1)*np.clip((l-ux_)/.07,0,1); fz*=1 if jn else .28; Dq*=1+fz*e*(.17*np.exp(-(w_/.0042)**2)-.10*np.exp(-((w_+.0085)/.004)**2)); Hq+=fz*e*.0006*np.exp(-(w_/.004)**2)
                for k in range(5):
                    w_=y-(yk-.035+.021*k)-.10*np.sin(ax*16+k*2.1)*.10; e=(1 if jn else .25)*np.exp(-((ax-.012*(-1)**k)/.042)**4); Dq*=1+e*(.06*np.exp(-(w_/.0045)**2)-.05*np.exp(-((w_+.008)/.004)**2)); Hq+=e*.0005*np.exp(-(w_/.004)**2)
            else:
                # carré
                xa=float(np.interp(yw,fi[::-1,1],fi[::-1,0])); ca=yw+.022-.078; xc=float(np.interp(-ca,-np.minimum.accumulate(cv[:,1]),cv[:,0])); car=np.array([[xa-.02,yw-.034],[xc+.02,ca-.003]]); d,s=dist(car); ly=np.interp(x,car[:,0],car[:,1]); so=y>ly
                if jn: bordo(d,so); [filo(np.abs(d-h),s,so) for h in(.0024,.0085)]; filo(np.abs(dc-.0030),sc,sin); filo(np.abs(dc-.0088),sc,sin)
                else:  # pince
                    xp=(xa+xc)/2+.004; dp_=np.abs(x-xp-(y-yw)*.05); k=(y>yw-.085); Hq-=.0009*np.exp(-(dp_/.0012)**2)*k; Dq*=1-.30*np.exp(-(dp_/.0012)**2)*k; sa or filo(np.abs(dc-.0030),sc,sin)
                # tasca: cinque lati, più stretta in fondo
                w,h=(.066,.138) if donna else (.074,.152); inc=np.arctan2(car[1,1]-car[0,1],car[1,0]-car[0,0])*.75; cx=(xa+xc)/2+.004; cy=np.interp(cx,car[:,0],car[:,1])-.026; X_=(x-cx)*np.cos(inc)+(y-cy)*np.sin(inc); Y_=-(x-cx)*np.sin(inc)+(y-cy)*np.cos(inc)

                if jn:
                    pol=np.array([[-w,0],[w,0],[w*.86,-h],[0,-h-.022],[-w*.86,-h],[-w,0]]); inv=lambda p:np.c_[cx+p[:,0]*np.cos(inc)-p[:,1]*np.sin(inc),cy+p[:,0]*np.sin(inc)+p[:,1]*np.cos(inc)]; d,s=dist(inv(pol),.09); wi=w-.14*w*np.clip(-Y_/h,0,1); ins=(Y_<0)&(np.abs(X_)<wi)&(Y_>-h-.022*(1-np.abs(X_)/(w*.86))); bordo(d,ins)
                    for z in(.0022,.0080): filo(np.abs(d-z),s,ins&(-Y_>.0035+z))
                    filo(np.abs(-Y_-.0025),X_,ins); filo(np.abs(-Y_-.0215),X_,ins)
                    for sg in(-1,1): k=np.exp(-((X_-sg*(w-.006))/.0044)**4-((Y_+.004)/.0011)**4)*ins; kk=np.zeros((R,R)); kk[q]=k; tinta(kk,FILO*.9); Hq+=.0006*k
                else:  # tasca a doppio filo, con bottoncino; nel cargo con pattina
                    e=np.maximum(np.abs(X_)-w*.93,np.abs(Y_+.018)-.0062); k=np.exp(-(np.maximum(np.abs(Y_+.018),np.maximum(np.abs(X_)-w*.90,0)*2)/.0009)**2); Hq+=.0009*np.clip(-e/.0012,0,1)-.0016*k; Dq*=(1-.34*np.exp(-(np.maximum(e,0)/.0014)**2)*(e>0))*(1-.5*k)
                    if not cg: db=np.hypot(X_,Y_+.036); Hq+=.0010*np.clip((.0055-db)/.001,0,1); Dq*=1-.30*np.exp(-((db-.0060)/.0009)**2)-.25*(db<.0012)
                    if sa: Hq+=.0009*np.exp(-((x-asse)/.0030)**2)*np.clip((yc-.02-y)/.10,0,1); Dq*=1+.14*np.exp(-((x-asse)/.0011)**2)*np.clip((yc-.02-y)/.10,0,1)
                Dq*=1+jn*.20*np.exp(-((x-cx)/.075)**2)*np.exp(-((y-(yc+.05))/.09)**2)+jn*.12*np.exp(-(ax/.05)**2)*np.exp(-((y-yk)/.10)**2)
                for k in range(6):  # nido d'ape dietro il ginocchio
                    w_=y-(yk-.045+.018*k)-.012*np.abs(np.sin(ax*30+k*1.57)); e=(1 if jn else .3)*np.exp(-(ax/.055)**4); Dq*=1+e*(.055*np.exp(-(w_/.0035)**2)-.05*np.exp(-((w_+.0065)/.0035)**2)); Hq+=e*.0005*np.exp(-(w_/.0035)**2)
        if cg and nome!='wb':
            yt_=yc-.075; pw=.088; ph=.185; u_=x-xs; ins=(u_<pw)&(y<yt_)&(y>yt_-ph); e=np.minimum(np.minimum(pw-u_,yt_-y),y-yt_+ph); d=np.where(ins,e,np.maximum(np.maximum(u_-pw,y-yt_),yt_-ph-y)); bordo(np.abs(d),ins); Hq+=.0008*ins; Dq*=1-.22*np.exp(-(d/.006)**2)*(~ins); [filo(np.abs(e-h),x+y,ins) for h in(.0024,.0085)]
            pa=(u_<pw+.003)&(y<yt_+.012)&(y>yt_-.052+.012*np.clip(u_/pw,0,1)); e=np.minimum(np.minimum(pw+.003-u_,yt_+.012-y),y-(yt_-.052+.012*np.clip(u_/pw,0,1))); d=np.where(pa,e,np.maximum(np.maximum(u_-pw-.003,y-yt_-.012),yt_-.052+.012*np.clip(u_/pw,0,1)-y)); bordo(np.abs(d),pa); Hq+=.0010*pa; Dq*=1-.26*np.exp(-(d/.005)**2)*(~pa); [filo(np.abs(e-h),x+y,pa) for h in(.0024,.0085)]
            db=np.hypot(u_-pw*.72,y-(yt_-.030)); Hq+=.0012*np.clip((.0062-db)/.001,0,1); Dq*=1-.32*np.exp(-((db-.0068)/.0010)**2)
            for uu_ in(.034,): Hq+=.0008*np.exp(-((np.abs(u_-uu_)-.0)/.0016)**2)*ins*(~pa); Dq*=1-.18*np.exp(-((u_-uu_-.002)/.0014)**2)*ins*(~pa)
        H[q]+=Hq*mk; D[q]=np.where(mk,D[q]*Dq,D[q])
    # passante e bottone
    for k,(w,h) in EXTRA.items():
        ox,oy=r['ex_pos'][k]; q=(slice(int((oy-.004)/px),int((oy+h+.004)/px)),slice(int((ox-.004)/px),int((ox+w+.004)/px))); x=xx[q]-ox; y=yy[q]-oy; dent[q]=1; kk=np.zeros((R,R)); cc=np.zeros((R,R,3))
        if k=='passante':
            e=np.minimum(x,w-x); st=np.exp(-((e-.0030)/.0006)**2)*np.clip(1.6*np.cos(2*np.pi*y/.0033)+1.1,0,1); br=np.exp(-((np.minimum(y,h-y)-.004)/.0012)**4)*(e>.0015); kk[q]=np.maximum(st,br)*(not sa); jn and tinta(kk,FILO); H[q]+=.0008*np.clip(e/.0015,0,1)+.0004*kk[q]; D[q]*=1.06+.16*np.exp(-(e/.0012)**2)
        else:
            d=np.hypot(x-w/2,y-h/2)/(w/2); kk[q]=1; cc[q]=(np.array([132,116,98.] if jn else [46,42,40.])*(1-.42*np.exp(-((d-.74)/.07)**2)+.10*(y-h/2)/(h/2)-.25*np.exp(-(d/.16)**2))[...,None]); tinta(kk,cc); H[q]+=.0007*np.exp(-((d-.86)/.10)**2)+.0005*np.exp(-(d/.3)**2)
    tr_=1 if jn else .12; D*=1+.016*usura*tr_+tr_*.045*su(lisci((14,.9),2,rng))+tr_*.05*su(lisci((9,1.2),4,rng)); D=np.clip(D,.3,1.65)
    j=edt(~dent,return_distances=False,return_indices=True); H,D,C,K=(a[tuple(j)] for a in(H,D,C,K))
    gy,gx=np.gradient(gf(H,.55),px); nz=1/np.sqrt(gx**2+gy**2+1); NN=np.stack([-gx*nz,-gy*nz,nz],2); sv=lambda a,n,q:Image.fromarray(np.clip(a,0,255).astype(np.uint8)).save(f'{OUT}capo-{sex}-{capo}-{n}.webp',quality=q,method=4)
    sv(NN*127.5+127.5,'n',90); sv(np.repeat((D*(1-K)+K*1.21)[...,None]*165,3,2),'c',88); K3=np.clip(K*1.5,0,1)[...,None]; Image.fromarray(np.where(K3>.28,np.array([58,64,76.])*(1-K3)+C*K3,[255,0,0]).clip(0,255).astype(np.uint8)//8*8).save(f'{OUT}capo-{sex}-{capo}-col.webp',lossless=True,quality=80,method=4); print(sex,capo,'lato m',round(S,2))
if __name__=='__main__': cuoci(*sys.argv[1:3])
