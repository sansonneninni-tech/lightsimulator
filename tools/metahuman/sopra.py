# cartamodello dei capi per il busto, disegnato sulle misure del corpo: davanti, dietro, due maniche con colmo vero.
# uso: python3 sopra.py <donna|uomo> <maglietta|aderente|canotta|felpa|camicia|camicia-corta|giacca>
import sys,pickle,numpy as np,cade
from scipy.spatial import ConvexHull,cKDTree
from jeans import maglia,ricampiona,lung,W,RES
B3=lambda a,b,c,d,n=60:(lambda t:(1-t)**3*np.array(a)+3*(1-t)**2*t*np.array(b)+3*(1-t)*t*t*np.array(c)+t**3*np.array(d))(np.linspace(0,1,n)[:,None])
# agio petto, agio orlo, lunghezza sotto il bacino, scollo davanti/dietro, larghezza scollo, discesa giro, lungo manica (frazione), agio braccio, polso, spalla in fuori
C=dict(maglietta=dict(donna=dict(pet=.07,orl=.05,lun=.055,sf=.085,sb=.018,sw=.014,giro=.012,man=.19,bic=.055,pol=.045,spa=.004),uomo=dict(pet=.09,orl=.07,lun=.075,sf=.070,sb=.015,sw=.008,giro=.015,man=.235,bic=.075,pol=.065,spa=.012)),
 aderente=dict(donna=dict(pet=.0,orl=-.01,lun=.06,sf=.075,sb=.018,sw=.010,giro=.004,man='L',bic=.012,pol=.012,spa=-.004),uomo=dict(pet=.02,orl=.01,lun=.075,sf=.065,sb=.015,sw=.006,giro=.006,man='L',bic=.02,pol=.015,spa=0.)),
 canotta=dict(donna=dict(pet=.015,orl=.0,lun=.05,sf=.135,sb=.075,sw=.030,giro=.002,man=None,spa=-.036),uomo=dict(pet=.05,orl=.03,lun=.07,sf=.140,sb=.060,sw=.032,giro=.028,man=None,spa=-.052)),
 felpa=dict(donna=dict(pet=.14,orl=.03,lun=.050,sf=.070,sb=.015,sw=.012,giro=.024,man='L',bic=.085,pol=.036,spa=.025,ela=.055),uomo=dict(pet=.14,orl=.05,lun=.070,sf=.060,sb=.012,sw=.008,giro=.024,man='L',bic=.095,pol=.052,spa=.030,ela=.060)),
 camicia=dict(donna=dict(pet=.09,orl=.07,lun=.085,sf=.060,sb=.010,sw=.004,giro=.018,man='L',bic=.075,pol=.060,spa=.004,ela=.0),uomo=dict(pet=.12,orl=.09,lun=.100,sf=.055,sb=.008,sw=.002,giro=.022,man='L',bic=.09,pol=.065,spa=.010,ela=.0)),
 giacca=dict(donna=dict(pet=.17,orl=.06,lun=.055,sf=.055,sb=.008,sw=.006,giro=.024,man='L',bic=.090,pol=.050,spa=.020,ela=.0),uomo=dict(pet=.19,orl=.08,lun=.075,sf=.050,sb=.006,sw=.004,giro=.026,man='L',bic=.100,pol=.050,spa=.024,ela=.0)))
C['blazer']=dict(donna=dict(pet=.12,orl=.075,lun=.175,sf=.335,sb=.006,sw=.006,giro=.016,man='L',bic=.085,pol=.075,spa=.012,ela=.0,chi=.095,sag=.050),uomo=dict(pet=.14,orl=.085,lun=.215,sf=.365,sb=.006,sw=.006,giro=.018,man='L',bic=.095,pol=.080,spa=.020,ela=.0,chi=.115,sag=.035))
C['camicia-corta']={s:{**C['camicia'][s],'man':.20 if s=='donna' else .25,'pol':.06} for s in C['camicia']}
C['sport']=dict(donna={**C['canotta']['donna'],'pet':.0,'orl':-.01,'sf':.125,'sb':.085})  # canotta corta: finisce sotto il seno
def corpo0(sex):
    pose,F,N,_=cade.corpo(sex); P=pose(0); nm=N['names']; w=lambda *k:(N['W']*np.isin(N['J'],[i for i,z in enumerate(nm) if z.startswith(k)])).sum(1); br=w('upperarm','lowerarm','hand','thumb','index','middle','ring','pinky')>.4
    E=np.concatenate([F[:,[0,1]],F[:,[1,2]],F[:,[2,0]]])
    def taglio(o,n,sel):  # sezione con un piano
        e=E[sel[E].all(1)]; h=(P-o)@n; a,b=h[e[:,0]],h[e[:,1]]; m=a*b<0; t=a[m]/(a[m]-b[m]); return P[e[m,0]]+t[:,None]*(P[e[m,1]]-P[e[m,0]])
    return P,F,N,br,taglio
def disegna(sex,capo):
    m=C[capo][sex]; P,F,N,br,taglio=corpo0(sex); J=lambda n:N['B'][n][:3,3]; S,Eb,H=J('upperarm_l'),J('lowerarm_l'),J('hand_l'); testa=(N['W']*np.isin(N['J'],[i for i,z in enumerate(N['names']) if z.startswith(('head','neck_02'))])).sum(1)>.5
    PN=cade.normali(P,F); circ=lambda y:ConvexHull(taglio(np.array([0,y,0]),np.array([0,1.,0]),~br)[:,[0,2]]).area
    # quota dell'ascella: il punto più basso dove braccio e busto si toccano
    k=(P[:,0]>0)&(np.abs(P[:,1]-S[1])<.25); jn=E_giunto(F,br,P); yu=np.sort(P[jn][:,1])[:6].mean() if len(jn) else S[1]-.10
    yb=max(((circ(y),y) for y in np.arange(yu-.10,yu-.035,.01)))[1]; petto=circ(yb); ye=yb-.115 if capo=='sport' else J('pelvis')[1]-m['lun']+(.085 if sex=='donna' else .125); fia=max(circ(y) for y in np.arange(ye,ye+.05,.01)); vita=min(circ(y) for y in np.arange(min(ye+.06,yb-.02),yb,.02))
    cima=lambda x:P[(np.abs(P[:,0]-x)<.008)&~testa][:,1:][P[(np.abs(P[:,0]-x)<.008)&~testa][:,1].argmax()]
    xn=(.060 if sex=='donna' else .066)+m['sw']; ns=J('neck_01'); xs=S[0]+.006+m['spa']; yn,zn=cima(xn); ys_,zs=cima(xs); yn=min(yn,ns[1]+.045); yg=yu-m['giro']; wq=(petto+m['pet'])/4; hq=(fia+max(m['orl'],-.02))/4
    if m.get('ela'): hq=(fia+m['orl'])/4
    print(sex,capo,'petto',round(petto,3),'vita',round(vita,3),'fianchi',round(fia,3),'ascella',round(yu,3),'spalla',*[round(float(z),3) for z in(xn,xs,yn,ys_)])
    def busto(dav):
        ex=.014 if dav and sex=='donna' else .006; NP=[xn,yn+ex]; SP=[xs,ys_+ex]; sco=m['sf'] if dav else m['sb']; t=np.linspace(0,np.pi/2,60); collo=np.c_[xn*np.sin(t),yn+ex-sco+sco*(1-np.cos(t))**(.95 if dav else 1.)]
        if capo=='blazer' and dav: t=np.linspace(0,1,60); yv=yn+ex-sco; collo=np.c_[xn*t**.93,yv+(yn+ex-yv)*t]  # scollo a V fino al primo bottone
        h=SP[1]-yg; giro=B3(SP,[xs-(.030 if dav else .014),SP[1]-h*.52],[xs-(.022 if dav else .006),yg],[wq,yg]); vy=J('spine_02')[1]+.03; rie=min(.016,max((petto-vita)/16,0)) if capo in('maglietta','camicia','camicia-corta') and sex=='donna' else 0
        ty=np.linspace(0,1,120); y=yg+(ye-yg)*ty; x=wq+(hq-wq)*ty**1.2-rie*np.exp(-((y-vy)/.07)**2)
        if capo in('aderente','canotta','sport') and m['pet']<.03: cc=np.array([circ(q) for q in y[::6]]); x=np.interp(ty,ty[::6],(cc+m['pet']+.004)/4); x[0]=wq
        if m.get('ela'): b=np.clip((y-ye)/m['ela'],0,1); x=np.where(b<1,hq,hq+(wq+.012-hq)*np.clip((y-ye-m['ela'])/.05,0,1)**.5); x=np.where(y>yg-.12,wq+(x-wq)*np.clip((yg-y)/.12,0,1),x)
        fia_=np.c_[x,y]; cu=.045 if capo.startswith('camicia') else 0; ox=np.linspace(hq,0,60); orlo=np.c_[ox,ye-cu*(1-(ox/hq)**2)**1.0*np.clip((hq-ox)/.03,0,1)]
        if capo=='blazer':
            fia_[:,0]-=(.018 if sex=='donna' else .010)*np.exp(-((y-vy)/.075)**2)
            if dav: t=np.linspace(0,1,50); a_=np.array([.070,ye]); orlo=np.r_[np.c_[np.linspace(hq,.071,40),np.full(40,ye)],B3([.070,ye],[.030,ye],[.018,ye+.022],[.013,ye+.075]),np.c_[.013*(1-t[1:]),ye+.075+(yv-m['chi']-ye-.075)*t[1:]]]  # davanti stondati, aperti sotto il bottone
        return dict(collo=collo,spalla=np.array([NP,SP]),giro=giro,fianco=fia_,orlo=orlo)
    D=dict(f=busto(True),b=busto(False)); con=m['man'] is not None
    # manica
    if con:
        a1=cade.unit(Eb-S); ax=[S,Eb,H]; L1,L2=np.linalg.norm(Eb-S),np.linalg.norm(H-Eb); rag=lambda d:(lambda q:ConvexHull(np.c_[(q-q.mean(0))@bas(aa(d))[0],(q-q.mean(0))@bas(aa(d))[1]]).area if len(q)>8 else 0.)(taglio(pt(d),aa(d),br&(P[:,0]>0)))
        pt=lambda d:S+a1*d if d<L1 else Eb+cade.unit(H-Eb)*(d-L1); aa=lambda d:cade.unit(a1+(cade.unit(H-Eb)-a1)*np.clip((d-L1+.07)/.14,0,1))
        def bas(a): up=cade.unit(np.array([.6,1,0])-a*(np.array([.6,1,0])@a)); return up,np.cross(a,up)*-1
        cb=max(rag(d) for d in(.12,.14,.16)); bw=(cb+m['bic'])/2; Lg=lung(D['f']['giro'])+lung(D['b']['giro'])+.006
        colmo=lambda hc:np.concatenate([B3([-bw,0],[-bw*.52,.0],[-bw*.55,hc],[0,hc]),B3([0,hc],[bw*.50,hc],[bw*.46,.0],[bw,0])[1:]])
        lo,hi=.02,.26
        for _ in range(40): hc=(lo+hi)/2; lo,hi=(hc,hi) if lung(colmo(hc))<Lg else (lo,hc)
        st=-.012; lun=(L1+L2-((.018 if sex=='donna' else .030) if capo=='blazer' else .004) if m['man']=='L' else m['man']); fondo=-(lun-hc-st); cp=rag(min(lun,L1+L2-.03)) if m['man']!='L' else rag(L1+L2-.02); pw=(cp+m['pol'])/2; eb=(rag(L1-.02)+m['bic']*.8)/2
        cc=colmo(hc); ic=len(cc)//2; yy=np.linspace(0,fondo,100); el=.055 if m.get('ela') or capo in('camicia','giacca') else 0
        if m['man']=='L':
            z=-(L1-hc-st); hw=np.interp(-yy,[0,-z,-fondo],[bw,min(eb,bw),pw])
            if el: q=np.interp(-yy,[0,-z,-(fondo+el+.03)],[bw,min(eb,bw),max(pw+.018,min(eb,bw)*.86)]); hw=np.where(yy<fondo+el,pw,q)
        else: hw=np.interp(-yy,[0,-fondo],[bw,pw])
        man=dict(sotto=np.c_[hw,yy],colmo=cc,ic=ic); print('  manica: braccio',round(cb,3),'largo',round(2*bw,3),'colmo',round(hc,3),'giro',round(Lg,3),'polso',round(2*pw,3),'lunga',round(lun,3))
    tz={s:cKDTree(P[k_:=np.where((PN[:,2]*s>-.05)&~testa)[0]][:,:2]) for s in(1,-1)}; kz={s:np.where((PN[:,2]*s>-.05)&~testa)[0] for s in(1,-1)}; Hq={}
    def strada(y,s):
        k=(round(y/.006),s)
        if k not in Hq:
            q=taglio(np.array([0,k[0]*.006,0]),np.array([0,1.,0]),~br)[:,[0,2]]; p=q[ConvexHull(q).vertices]; o=np.array([0,p[:,1].mean()]); t=np.linspace(0,np.pi/2,40); r=[]
            for a in t: d=np.array([np.sin(a),np.cos(a)*s]); n_=np.roll(p,-1,0)-p; de=n_[:,0]*d[1]-n_[:,1]*d[0]; u=((o-p)[:,0]*d[1]-(o-p)[:,1]*d[0])/np.where(np.abs(de)<1e-9,1e-9,de); hit=p+n_*np.clip(u,0,1)[:,None]; ok=(u>=0)&(u<=1)&((hit-o)@d>0); r.append((hit[ok]-o)@d if ok.any() else [0]); 
            r=np.array([max(z) for z in r])+.022; w=o+np.c_[np.sin(t),np.cos(t)*s]*r[:,None]; Hq[k]=(w,np.r_[0,np.cumsum(np.linalg.norm(np.diff(w,axis=0),axis=1))])
        return Hq[k]
    def posa(p,xy):
        d=D[p]; s=1 if p=='f' else -1; o=np.zeros((len(xy),3)); fy=d['fianco'][::-1]
        dd,j=tz[s].query(xy*[1,1],k=5); zz=P[kz[s]][j][...,2]; zp=(zz.max(1) if s>0 else zz.min(1))+s*.016
        for i,(x,y) in enumerate(xy):
            a=np.array([x,min(y,1e9),zp[i]]); q=np.clip((yg+.02-y)/.05,0,1)
            if q>0: w,L=strada(min(y,yg),s); xr=np.interp(y,fy[:,1],fy[:,0]); u=np.clip(x/xr,0,1)*L[-1]; a=a*(1-q)+q*np.array([np.interp(u,L,w[:,0]),y,np.interp(u,L,w[:,1])])
            o[i]=a
        return o
    n1=lambda c:max(int(round(lung(c)/RES)),2)+1; ng={p:n1(D[p]['giro']) for p in'fb'}; nf=n1(D['f']['fianco']); nsp=n1(D['f']['spalla']); V=[];U=[];FF=[];lab=[];nomi=[];lati={};off=0
    for p in'fb':
        d=D[p]; sp=lambda a:a*[-1,1]; co=ricampiona(d['collo'],n1(d['collo'])); e=[('collo_l',co),('spalla_l',ricampiona(d['spalla'],nsp)),('giro_l',ricampiona(d['giro'],ng[p])),('fianco_l',ricampiona(d['fianco'],nf)),('orlo_l',ricampiona(d['orlo'],n1(d['orlo'])))]
        e+= [(k[:-1]+'r',sp(c)[::-1]) for k,c in e[::-1]]; b=np.concatenate([c[:-1] for _,c in e]); st_=np.r_[0,np.cumsum([len(c)-1 for _,c in e])]; b=b[::-1]; nb=len(b); v,t=maglia(b); nome='torso_'+p
        for i,(k,c) in enumerate(e): q=off+(nb-1-(np.arange(st_[i],st_[i+1]+1)%nb)); lati[nome,k]=q[::-1] if k.endswith('r') else q
        f=1. if p=='f' else -1.; q=posa(p,np.abs(v*[1,0])+v*[0,1]); q[:,0]*=np.where(v[:,0]<0,-1,1); V.append(q); U.append(v*[f,1]); FF.append((t if f>0 else t[:,::-1])+off); lab+=[len(nomi)]*len(v); nomi.append(nome); off+=len(v)
    if con:
        nst=n1(man['sotto'])
        for sg in(1,-1):
            cb_=ricampiona(cc[:ic+1],ng['b']); cf_=ricampiona(cc[ic:],ng['f']); so=ricampiona(man['sotto'],nst); fo=ricampiona(np.array([so[-1],so[-1]*[-1,1]]),n1(np.array([so[-1],so[-1]*[-1,1]]))); e=[cb_,cf_,so,fo,(so*[-1,1])[::-1]]; b=np.concatenate([c[:-1] for c in e]); st_=np.r_[0,np.cumsum([len(c)-1 for c in e])]; nb=len(b); v,t=maglia(b[::-1]); nome='sleeve_'+('l' if sg>0 else 'r')
            ix=lambda i:off+(nb-1-(np.arange(st_[i],st_[i+1]+1)%nb)); lati[nome,'giro_b']=ix(0)[::-1]; lati[nome,'giro_f']=ix(1); lati[nome,'sf']=ix(2); lati[nome,'sb']=ix(4)[::-1]
            S_,E_,H_=[J(z+('_l' if sg>0 else '_r'))*[sg,1,1] for z in('upperarm','lowerarm','hand')]; b1,b2=cade.unit(E_-S_),cade.unit(H_-E_); l1=np.linalg.norm(E_-S_); aa_=lambda d:cade.unit(b1+(b2-b1)*np.clip((d-l1+.07)/.14,0,1)); pt_=lambda d:S_+b1*d if d<l1 else E_+b2*(d-l1); q=np.zeros((len(v),3)); hh=np.interp(-v[:,1],-man['sotto'][:,1],man['sotto'][:,0])
            for i,(u_,w_) in enumerate(v):
                d=max(hc+st-w_,-.02); a=aa_(d); up,fr=bas(a); th=np.clip(u_/hh[i],-1,1)*np.pi*.97; fr=fr if fr[2]>0 else -fr; r=max(hh[i]/np.pi,.03)+.012; q[i]=pt_(d)+(up*np.cos(th)+fr*np.sin(th))*r
            q[:,0]*=sg; f=-1. if sg>0 else 1.  # visto da fuori: il davanti della manica sinistra sta a sinistra di chi guarda
            V.append(q); U.append(v*[f,1]); T=t+off; a_=v[t]*[f,1]; ar=(a_[:,1,0]-a_[:,0,0])*(a_[:,2,1]-a_[:,0,1])-(a_[:,1,1]-a_[:,0,1])*(a_[:,2,0]-a_[:,0,0]); T[ar<0]=T[ar<0][:,::-1]; FF.append(T); lab+=[len(nomi)]*len(v); nomi.append(nome); off+=len(v)
    V=np.concatenate(V); U=np.concatenate(U); FF=np.concatenate(FF); lab=np.array(lab); n=len(V); pa=np.arange(n)
    def r(a):
        while pa[a]!=a: pa[a]=pa[pa[a]]; a=pa[a]
        return a
    def cuci(A,B):
        assert len(A)==len(B),(len(A),len(B))
        for a,b in zip(A,B): pa[r(a)]=r(b)
    for x in'lr':
        for k in('spalla_','fianco_'): cuci(lati['torso_f',k+x],lati['torso_b',k+x])
        if con: s_='sleeve_'+x; cuci(lati[s_,'sf'],lati[s_,'sb']); cuci(lati[s_,'giro_f'],lati['torso_f','giro_'+x]); cuci(lati[s_,'giro_b'],lati['torso_b','giro_'+x][::-1][::-1])
    rt=np.array([r(i) for i in range(n)]); _,glob=np.unique(rt,return_inverse=True); o=np.argsort(glob,kind='stable'); g=glob[o]; k=np.where(g[1:]==g[:-1])[0]; Sx=np.c_[o[k],o[k+1]]; print('  vertici',n,'cuciture',len(Sx),'max gap',np.linalg.norm(V[Sx[:,0]]-V[Sx[:,1]],axis=1).max().round(3))
    sag=m.get('sag',0)*(np.array([z.startswith('torso') for z in nomi])[lab]); sag=sag if np.any(sag) else None; vy_=J('spine_02')[1]+.03
    return dict(V=V*100,U=U*100,Us=(U*np.c_[1-sag*np.exp(-((U[:,1]-vy_)/.08)**2),np.ones(n)] if sag is not None else U)*100,F=FF,S=Sx,glob=glob,lab=lab,nomi=nomi,vl={},mio=dict(tipo='sopra',capo=capo,collo=np.concatenate([lati['torso_f','collo_l'],lati['torso_b','collo_l'][::-1],lati['torso_b','collo_r'],lati['torso_f','collo_r'][::-1]]),yn=yn,giro=np.unique(np.concatenate([lati[k][len(lati[k])//3:] for k in lati if k[1].startswith('giro_') and k[0].startswith('sleeve')])) if con else np.zeros(0,int),ye=ye,yc=0,linee=D,man=man if con else None,ela=m.get('ela',0) or 0,xn=xn,chi=m.get('chi')))
def E_giunto(F,br,P):
    e=np.concatenate([F[:,[0,1]],F[:,[1,2]],F[:,[2,0]]]); k=br[e[:,0]]!=br[e[:,1]]; j=np.unique(e[k]); return j[P[j,0]>0]
if __name__=='__main__': pickle.dump(disegna(*sys.argv[1:3]),open(W+f'{sys.argv[1]}_{sys.argv[2]}.pkl','wb'))
