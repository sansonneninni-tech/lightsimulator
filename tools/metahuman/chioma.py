# acconciature lunghe: ogni strato di ciocche parte pettinato dalla riga, poi cade davvero col suo peso su testa, collo,
# spalle e vestiti (catene con gravità e contatto). Dopo la caduta: ciocche che si raccolgono, onda, taglio scalato.
# uso: python3 chioma.py <donna|uomo> <stile...>
import numpy as np,sys,time
from scipy.spatial import cKDTree
from carte import *
from stendi import radici,PIENE,RADE
# lun: fronte, lato, nuca (m); onda: ampiezza e passo; rad: quanto si solleva la radice; dav: quota di capelli davanti alla spalla
STILI=dict(
 lunghi=dict(distese=16,lun=(.29,.345,.36),onda=(.0045,.17),part=.020,rad=.55,ciocche=95,racc=.30,dav=.30,stretta=.80,ind=.7),
 mossi=dict(distese=3,lun=(.285,.345,.36),onda=(.0150,.105),part=.024,rad=.8,ciocche=80,racc=.42,dav=.34,stretta=.84,ind=.65),
 medi=dict(taglio=(-.165,-.126),lun=(.34,.36,.36),onda=(.0070,.13),part=-.024,rad=.7,ciocche=85,racc=.45,dav=1.,stretta=.78,ind=.6),
 frangia=dict(frangetta=1,distese=18,taglio=(-.150,-.120),lun=(.32,.34,.34),onda=(.0045,.15),part=.0,rad=.55,ciocche=95,racc=.4,dav=1.,stretta=.80,ind=.6),
 caschetto=dict(distese=18,taglio=(-.122,-.094),lun=(.30,.30,.28),onda=(.0034,.16),part=.026,rad=.55,ciocche=100,racc=.35,dav=1.,punta=.7,stretta=.74,ind=.55),
)
def fai(sex,nome):
    t0=time.time(); o=STILI[nome]; rng=np.random.default_rng(7); T,TN=testa(sex); cr=dict(donna='d7',uomo='u7')[sex]; CP=rd(cr+'-cp.bin'); CN=rd(cr+'-cn.bin'); R=radici(sex); d,j=cKDTree(T).query(R); R=T[j[d<.02]]
    top=T[:,1].max(); eye=top-.118; cz=T[T[:,1]>top-.09][:,2].mean(); cen=np.array([0,top-.095,cz]); front=T[:,2].max(); part=o['part']
    # attaccatura regolare e uguale ai due lati: la tempia rientra morbida, senza punte verso il sopracciglio
    yy=T[:,1]-eye; zl=cz+np.interp(yy,[-.01,.02,.04,.055,.07,.082,.092],[-.012,-.010,-.007,-.002,.007,.020,.060] if sex=='donna' else [-.010,-.003,.004,.008,.014,.026,.062]); vic=cKDTree(R).query(T)[0]<.007
    sc=np.where((vic&((T[:,2]<zl)|(yy<-.01)))|((yy>.035)&(T[:,2]<zl)))[0]; F=T[sc]; FN=TN[sc]
    def sparse(n):
        a=rng.permutation(len(F)); q=F[a[0]]; dist=np.linalg.norm(F-q,axis=1); out=[a[0]]
        for _ in range(n-1): k=int(np.argmax(dist*rng.uniform(.9,1.1,len(F)))); out.append(k); dist=np.minimum(dist,np.linalg.norm(F-F[k],axis=1))
        return np.array(out)
    allP=np.r_[T,CP]; allN=np.r_[TN,CN]; tr=cKDTree(allP)
    STR=((420,.0030,PIENE,.024,.60),(420,.0062,PIENE,.022,.80),(400,.0095,PIENE,.019,1.),(240,.0120,RADE,.017,1.08),(100,.0145,RADE,.014,1.12)); K=[];A=[];LV=[]
    for lv,(n,alt,*_) in enumerate(STR):
        k=sparse(n); lin=np.where((np.abs(F[:,0]-part)<(.004 if lv<3 else .007))&(F[:,2]>cz-.045)&(F[:,1]>eye+.05))[0]; k=np.r_[k,rng.choice(lin,(70,70,60,40,0)[lv])]; K.append(k); A.append(alt*rng.uniform(.85,1.15,len(k))); LV.append(np.full(len(k),lv))
    k=np.concatenate(K); A=np.concatenate(A); LV=np.concatenate(LV); n=len(k); X=F[k]+np.c_[rng.uniform(-.002,.002,n),np.zeros(n),rng.uniform(-.002,.002,n)]; N0=FN[k]; dx=X[:,0]-part*np.clip((X[:,2]-cz)/.04+1,0,1); dietro=np.clip((cz-.035-X[:,2])/.03,0,1); lato=np.where(dx>0,1.,-1.)*(1-dietro)+np.clip(X[:,0]/.05,-1,1)*dietro; fr=(X[:,2]-cz)/(front-cz); riga=np.exp(-(dx/.010)**2)*(1-dietro)
    A=A*(1-.38*np.exp(-((X[:,1]-eye-.02)/.05)**2)*np.clip(np.abs(X[:,0])/.07,0,1)); L=np.interp(fr+rng.normal(size=n)*.05,[-1,0,.75],o['lun'][::-1])*rng.uniform(.90,1.04,n)*np.array([1,1,.98,.93,.86])[LV]; L+=np.clip((X[:,1]-eye-.02)/.10,0,1)*.055; ST=30; ds=L/ST; M=ST+1
    # ciocche: gruppi di radici vicine, uguali per tutti gli strati
    G=sparse(o['ciocche']); g=cKDTree(F[G]*[1,1,1]).query(X+rng.normal(size=(n,3))*.004)[1]; gdav=(F[G][:,2]-cz)/(front-cz)+rng.normal(size=len(G))*.10; q=np.quantile(gdav[g],1-o['dav']) if o['dav']<1 else -9; davanti=np.where(gdav[g]>q,1.,-1.) if not o.get('taglio') else np.zeros(n)
    def campo_(P):  # verso del pettine sulla testa
        su=np.clip((P[...,1]-eye-.01)/.05,0,1); f=np.clip(fr,0,1)[:,None]; return np.stack([lato[:,None]*(1.05-.25*f)*np.ones_like(su),-.25-.75*(1-su),-(.35+.95*f*o.get('ind',1))*np.ones_like(su)],-1)*np.ones(P.shape[:-1]+(1,))
    # crescita iniziale lungo la testa, poi giù
    d=unit(N0*(.9*o['rad']+.15-.35*riga)[:,None]+unit(campo_(X[:,None])[:,0])); cur=X-N0*.001-np.c_[lato*.0055*riga,np.zeros(n),np.zeros(n)]; Q=[cur.copy()]
    def urto(P,alt):
        s=P.shape; q=P.reshape(-1,3); dd,j=tr.query(q,k=5,workers=4); w=1/(dd+.004)**2; w/=w.sum(1,keepdims=True); m=unit((allN[j]*w[...,None]).sum(1)); h=((q-(allP[j]*w[...,None]).sum(1))*m).sum(1); u=np.maximum(alt.reshape(-1)-h,0)*(dd[:,0]<.05); return (m*u[:,None]).reshape(s),(u>0).reshape(s[:-1]),m.reshape(s)
    lift=lambda s:np.minimum(A,.0018+s*.0030)
    mm=N0; hh=np.zeros(n)
    for s in range(ST):
        su=np.clip((cur[:,1]-eye-.005)/.03,0,1)[:,None]; cc=campo_(cur[:,None])[:,0]; cc-=mm*(cc*mm).sum(1,keepdims=True); want=unit(cc)*su+np.array([0,-1.,0])*(1-su*.75)
        x,y,z=cur.T; giu=np.clip((eye-.07-y)/.05,0,1); spalla=np.clip((eye-.13-y)/.04,0,1)*np.clip((y-eye+.30)/.06,0,1)
        want[:,2]+=np.where(davanti>0,giu*np.clip(1-(z-(cz-.02))/.10,0,1)*.42,-np.clip((eye-.005-y)/.06,0,1)*np.clip((z-(cz-.105))/.05,0,1)*.62)*(davanti!=0)                       # davanti o dietro la spalla
        want[:,0]-=np.sign(x)*giu*np.where(davanti==0,.4,1)*np.clip((np.abs(x)-np.where(davanti>0,.080,.056))/.05,0,1)*np.where(davanti>0,.30,.55)*np.clip((y-eye+.225)/.05,.0,1)        # sotto la mascella si raccolgono verso il collo
        vis=(z>cz+.045)&(y<eye+.06)&(y>eye-.13)&(np.abs(x)<.068); want+=np.c_[lato*1.4,np.zeros(n),-.8*np.ones(n)]*vis[:,None]
        # a contatto la ciocca scivola: niente spinta dentro, e sulla spalla scende dal lato scelto
        k_=np.clip(1-hh/.012,0,1)[:,None]*(1-su); want-=mm*np.minimum((want*mm).sum(1,keepdims=True),0)*k_; pi=np.clip((mm[:,1]-.45)/.35,0,1)*k_[:,0]; want[:,2]+=davanti*pi*1.6
        d=unit(d*.54+unit(want)*.46); cur=cur+d*ds[:,None]; al=lift(s+1)
        for _ in range(2):
            c,_t,mm=urto(cur,al); cur=cur+c
        dd,j=tr.query(cur,k=1,workers=4); hh=np.maximum(((cur-allP[j])*mm).sum(1)-al,0); Q.append(cur.copy())
    Q=np.stack(Q,1); alt=np.minimum(A[:,None],.0018+np.arange(M)[None]*.0030); u=np.arange(M)[None]*ds[:,None]
    for _ in range(3): Q[:,2:-1]=.5*Q[:,2:-1]+.25*(Q[:,1:-2]+Q[:,3:])
    if o.get('taglio'):  # taglio netto all'altezza voluta, appena scalato
        yc=eye+np.interp(fr,[-.6,.5],o['taglio'][::-1])+rng.normal(size=n)*.004+np.array([0,.001,.002,.006,.012])[LV]
        corte=X[:,1]<yc+.022
        for i in range(n):
            j=np.argmax(Q[i,:,1]<yc[i])
            if j<=3 and Q[i,:,1].min()<yc[i]-.004: corte[i]=True
            if j>3: a_=(Q[i,j-1,1]-yc[i])/max(Q[i,j-1,1]-Q[i,j,1],1e-6); z=np.linspace(0,j-1+a_,M); q0=np.floor(z).astype(int); q1=np.minimum(q0+1,ST); w=(z-q0)[:,None]; Q[i]=Q[i,q0]*(1-w)+Q[i,q1]*w; L[i]*=(j-1+a_)/ST
        ds=L/ST; u=np.arange(M)[None]*ds[:,None]
    # dove la ciocca tocca la schiena non fa gradino: si distende e resta appoggiata
    bz=np.clip((eye-.04-Q[...,1])/.05,0,1)[...,None]
    for it in range(36):
        S_=Q.copy(); S_[:,2:-1]=.5*Q[:,2:-1]+.25*(Q[:,1:-2]+Q[:,3:]); Q=Q+(S_-Q)*bz
        if it%4==3: Q[:,1:]+=urto(Q[:,1:],alt[:,1:])[0]*np.array([.6,.25,1.])
    if o.get('stretta'):
        y_=Q[...,1]-eye; e=np.interp(y_,[-.24,-.175,-.125,-.085,-.04,.0,.035],[1,.93,o['stretta'],o['stretta']+.045,o['stretta']+.13,.965,1.]) if not (o.get('taglio') and o['taglio'][0]>-.15) else np.interp(y_,[-.16,-.125,-.085,-.045,.0,.035],[o['stretta']-.05,o['stretta'],o['stretta']+.07,o['stretta']+.16,.97,1.])
        ax=np.array([0,0,cz-.012]); Q=(Q-ax)*np.stack([e,np.ones_like(e),e*.45+.55 if o.get('taglio') and o['taglio'][0]>-.15 else np.ones_like(e)],-1)+ax
        for _ in range(3): Q[:,1:]+=urto(Q[:,1:],alt[:,1:])[0]*np.array([.35,.2,1.2])
        for _ in range(4): Q[:,2:-1]=.5*Q[:,2:-1]+.25*(Q[:,1:-2]+Q[:,3:])
    # raccolta delle punte e onda
    C=np.zeros((len(G),M,3)); np.add.at(C,g,Q); C/=np.maximum(np.bincount(g,minlength=len(G)),1)[:,None,None]; r=o['racc']*np.clip((u-.07)/(L[:,None]-.07),0,1)**1.3*rng.uniform(.5,1.2,n)[:,None]; Q+=(C[g]-Q)*r[...,None]*[1,.15,1]
    Tn=unit(np.gradient(Q,axis=1)); out=unit((Q-cen)*[1,.0,1]); O=unit(out-Tn*(out*Tn).sum(2,keepdims=True)); S=np.cross(Tn,O); am,pa=o['onda']; ph=rng.random(len(G))*1.6+ (F[G][:,0]>0)*3.1; f=2*np.pi*u/pa+ph[g][:,None]+rng.normal(size=n)[:,None]*.18; w=am*np.clip((u-.06)/.12,0,1)*rng.uniform(.75,1.25,len(G))[g][:,None]; Q=Q+S*(np.sin(f)*w)[...,None]+O*((np.cos(f)*.55+.25)*w)[...,None]
    if o.get('punta'): z=np.clip((u-L[:,None]*.62)/(L[:,None]*.38),0,1); Q-=out*(z**2*.022*o['punta']*np.interp(fr,[-.5,.1],[.35,1])[:,None])[...,None]
    for _ in range(2): Q[:,1:]+=urto(Q[:,1:],alt[:,1:])[0]
    for _ in range(2): Q[:,2:-1]=.5*Q[:,2:-1]+.25*(Q[:,1:-2]+Q[:,3:])
    # le punte che toccano collo e spalle restano dritte: niente pieghe a gomito
    pz=np.clip((u/L[:,None]-.45)/.3,0,1)[...,None]
    for it in range(o.get('distese',40)):
        S_=Q.copy(); S_[:,2:-1]=.5*Q[:,2:-1]+.25*(Q[:,1:-2]+Q[:,3:]); S_[:,-1]=Q[:,-1]*.6+.4*(2*Q[:,-3]-Q[:,-5]); Q=Q+(S_-Q)*pz
        if it%12==11: Q[:,1:]+=urto(Q[:,1:],alt[:,1:]*.7)[0]*np.array([.4,.1,1.])
    # strisce
    Tn=unit(np.gradient(Q,axis=1)); N1=urto(Q,alt)[2]; O=unit(unit((Q-cen)*[1,.35,1])*.7+N1*.5)
    for _ in range(4): O[:,1:-1]=(O[:,:-2]+O[:,1:-1]+O[:,2:])/3
    O=unit(O-Tn*(O*Tn).sum(2,keepdims=True)); a=rng.normal(size=(n,1,1))*.22; S=np.cross(Tn,O); S,O=S*np.cos(a)+O*np.sin(a),O*np.cos(a)-S*np.sin(a)
    wid=np.array([s[3] for s in STR])[LV]; dens=np.array([s[4] for s in STR])[LV]; wd=wid[:,None]*rng.uniform(.8,1.2,n)[:,None]*np.interp(np.arange(M)/ST,[0,.12,.6,1],[.55,1,1,.55])[None]; br=dens*rng.uniform(.86,1.12,n)
    via=((np.abs(Q[...,0])<.040)&(Q[...,2]>cz+.03)&(Q[...,1]<eye+.03)&(Q[...,1]>eye-.16)).any(1)|(corte if o.get('taglio') else False); T_=unit(np.diff(Q,axis=1)); via|=((T_[:,1:]*T_[:,:-1]).sum(2)<.45).any(1)|((T_[...,1]>-.22)&(Q[:,1:,1]<eye-.05)).any(1)  # ciocche piegate a gomito o sdraiate sulla spalla
    Ps=[];Ns=[];Us=[];Is=[];Cs=[];off=0; t=np.arange(M)/ST; print('tolte',via.sum(),'su',n)
    for i in np.where(~via)[0]:
        strip=STR[LV[i]][2]; a,b=strip[rng.integers(len(strip))]; a+=.004; b-=.004; a,b=(b,a) if rng.random()<.5 else (a,b)
        for e,q in enumerate((-1,0,1)): Ps.append(Q[i]+S[i]*(wd[i]*.5*q)[:,None]-O[i]*(abs(q)*wd[i]*.12)[:,None]); Ns.append(unit(O[i]+S[i]*.45*q)); Us.append(np.c_[np.full(M,a+(b-a)*e/2),.008+.338*t]); Cs.append(br[i]*np.interp(t,[0,.1,.5,1],[.6,.85,1,1.08]))
        r=np.arange(ST)
        for e in(0,1): a_=off+e*M+r; b_=a_+M; Is.append(np.c_[a_,a_+1,b_]); Is.append(np.c_[b_,a_+1,b_+1])
        off+=3*M
    P,N,U,C,I=map(np.concatenate,(Ps,Ns,Us,Cs,Is))
    if o.get('frangetta'): from corte import frangetta; p,n_,u_,c_,i_=frangetta(sex); I=np.r_[I,i_+len(P)]; P,N,U,C=np.r_[P,p],np.r_[N,n_],np.r_[U,u_],np.r_[C,c_]
    salva(sex,nome,P,N,U,I,C*.95,'lisci'); print(round(time.time()-t0,1),'s')
if __name__=='__main__':
    for s in sys.argv[2:]: fai(sys.argv[1],s)
