# il tessuto dei capi per il busto, disegnato in misure vere sul cartamodello di sopra.py, e i pezzi con spessore:
# colletti, bottoni, bordi a coste. uso: python3 tela.py <donna|uomo> <capo>
import numpy as np,pickle,sys
from PIL import Image,ImageDraw
from scipy.ndimage import distance_transform_edt as edt,gaussian_filter as gf
from scipy.interpolate import LinearNDInterpolator
from scipy.sparse import coo_matrix
from scipy.spatial import cKDTree
import tessuto as T
from denim import fitta,lisci,su,R,OUT
def pezzi(capo): return {**({'collo':(1.05 if capo=='blazer' else .52,.150 if capo=='blazer' else .120 if capo.startswith('camicia') else .110 if capo=='giacca' else .034)} if capo not in('maglietta','canotta','sport') else {}),**({'bottone':(.016,.016)} if capo.startswith('camicia') or capo=='blazer' else {})}
def bottoni(m): return [m['linee']['f']['collo'][0,1]-.014-.096*k for k in range(2 if m['chi']>.08 else 1)] if m.get('chi') else [m['linee']['f']['collo'][0,1]-.055-.082*k for k in range(6) if m['linee']['f']['collo'][0,1]-.055-.082*k>m['ye']+.05]
def cuoci(sex,capo):
    r=pickle.load(open(T.W+f'{sex}_{capo}_fatto.pkl','rb')); m=r['mio']; U,S=T.disponi(r); lab=r['lab']; px=S/R; rng=np.random.default_rng(11); L=m['linee']; ca=capo.startswith('camicia'); fe=capo=='felpa'; gi=capo=='giacca'; mg=capo=='maglietta'; bl=capo=='blazer'; cn=capo in('canotta','sport')
    tmp=Image.new('L',(R,R),255); dr=ImageDraw.Draw(tmp)
    for t in r['Fu']: dr.polygon([tuple(v) for v in (U[t]*R-.5).tolist()],fill=int(lab[t[0]]))
    lb=np.asarray(tmp).astype(int); dent=lb<255; yy,xx=(np.mgrid[:R,:R]+.5)*px; H=np.zeros((R,R)); D=np.ones((R,R)); C=np.zeros((R,R,3)); K=np.zeros((R,R))
    F=r['F']; Y=r['X1']; n=len(Y); A=coo_matrix((np.ones(len(F)*6),(F[:,[0,1,1,2,2,0]].ravel(),F[:,[1,0,2,1,0,2]].ravel())),(n,n)).tocsr(); A.data[:]=1; dg=np.maximum(np.asarray(A.sum(1)),1); f=np.cross(Y[F[:,1]]-Y[F[:,0]],Y[F[:,2]]-Y[F[:,0]]); N=np.zeros((n,3)); [np.add.at(N,F[:,k],f) for k in range(3)]; N/=np.maximum(np.linalg.norm(N,axis=1,keepdims=True),1e-12); Z=Y
    for _ in range(24): Z=.5*Z+.5*(A@Z)/dg
    lo=R//4; g=np.mgrid[:lo,:lo][::-1].reshape(2,-1).T/lo; D*=1+np.clip(su(np.nan_to_num(LinearNDInterpolator(U,((Y-Z)*N).sum(1)[r['glob']])(g).reshape(lo,lo)))/.004,-1,1)*.10
    # trama
    gr=lisci(.8,1,rng)
    if fe: H+=gr*.00010+su(lisci(2.,2,rng))*.00010; D*=1+gr*.018+su(lisci(3,2,rng))*.012
    elif bl: H+=np.sin((xx+yy)/.0011*2*np.pi)*.000012+gr*.00003; D*=1+gr*.012+su(lisci((2,2),2,rng))*.010
    elif gi: H+=(np.sin(xx/.0021*2*np.pi)*np.sin(yy/.0021*2*np.pi))*.00004+gr*.00003; D*=1+gr*.010
    elif ca: H+=gr*.00003; D*=1+gr*.010+su(lisci((7,.7),2,rng))*.012
    else: H+=lisci((2.2,.7),1,rng)*.00005; D*=1+lisci((2.6,.7),1,rng)*.016
    for i,nome in enumerate(r['nomi']):
        sel=lb==i; jj,ii=np.where(sel); a0,a1,b0,b1=max(jj.min()-6,0),jj.max()+7,max(ii.min()-6,0),ii.max()+7; q=(slice(a0,a1),slice(b0,b1)); v0=np.where(lab==i)[0][0]; du=U[v0]*S-r['U'][v0]; ux=xx[q]-du[0]; y=yy[q]-du[1]; mk=sel[q]; sh=y.shape; Hq=np.zeros(sh); Dq=np.ones(sh)
        man=nome[0]=='s'; f_=(-1. if nome[-1]=='l' else 1.) if man else (1. if nome[-1]=='f' else -1.); x=ux*f_; P=np.c_[(x if man else np.abs(x)).ravel(),y.ravel()]
        def dist(p,mx=.05): pp,t=fitta(p); d,j=cKDTree(pp).query(P,distance_upper_bound=mx); ok=j<len(pp); s=np.zeros(len(P)); s[ok]=t[j[ok]]; return np.where(ok,d,mx).reshape(sh),s.reshape(sh)
        def filo(d,s,dove=True,p=.0028):
            nonlocal Hq,Dq
            k=np.exp(-(d/.00060)**2)*np.clip(1.6*np.cos(2*np.pi*s/p)+1.1,0,1)*dove; Hq+=.00030*k-.00030*np.exp(-(d/.0016)**2)*dove; Dq*=(1+.07*k)*(1-.13*np.exp(-(d/.0016)**2)*dove)
        def cucita(d,lato=None,forte=1.):
            nonlocal Hq,Dq
            Hq+=forte*(.0008*np.exp(-((d-.0035)/.0030)**2)-.0013*np.exp(-(d/.0011)**2)); Dq*=1-.30*forte*np.exp(-(d/.0013)**2)
        def coste(s,dove,passo=.0040):
            nonlocal Hq,Dq
            c=np.cos(2*np.pi*s/passo); Hq+=dove*(.0008*c+.0007); Dq*=1+dove*(.085*c-.03)
        def bordo(d,lato): 
            nonlocal Hq,Dq
            Hq+=np.where(lato,np.minimum(d,.0014)/.0014*.0009,0); Dq*=np.where(lato,1+.05*np.exp(-(d/.0014)**2),1-.32*np.exp(-(d/.0018)**2))
        if man:
            M=m['man']; so=M['sotto']; cc=M['colmo']; fo=so[-1,1]; do=y-fo; d1,_=dist(so); d2,_=dist(so*[-1,1]); dc,sc=dist(cc); cucita(np.minimum(d1,d2),forte=.7); cucita(dc,forte=.6)
            if mg or capo=='camicia-corta': [filo(np.abs(do-z),x) for z in((.0185,.0225) if mg else (.022,))]; Hq+=.0004*(do<.0235)
            if bl:  # bottoncini al polso e spacchetto
                xb=so[-1,0]*.55; k=do<.105; cucita(np.where(k,np.abs(x+xb+.016),.05),forte=.8)
                for b_ in range(4): d=np.hypot(x+xb,y-fo-.030-.017*b_); Hq+=.0012*np.clip((.0068-d)/.001,0,1); Dq*=1-.45*np.exp(-((d-.0072)/.0012)**2); kq=np.zeros((R,R)); kq[q]=(d<.0068)*mk*1.; cc_=np.zeros((R,R,3)); cc_[q]=np.array([52,43,37.])*(1-.35*np.exp(-((d-.0045)/.0008)**2)-.4*(d<.0014))[...,None]; C=np.where(kq[...,None]>0,cc_,C); K=np.maximum(K,kq)
            if fe: el=m['ela']; coste(x,do<el); cucita(np.abs(do-el),forte=.9); filo(np.abs(do-el-.0055),x); [filo(np.abs(dc-z),sc) for z in(.0030,.0080)]
            if gi: el=.045; cucita(np.abs(do-el)); filo(np.abs(do-el+.004),x); [filo(np.abs(dc-z),sc) for z in(.0025,)]; Dq*=1+(do<el)*.07*np.cos(2*np.pi*do/.0085)*(do>.004); Hq+=(do<el)*.0007*np.cos(2*np.pi*do/.0085)
            if capo=='camicia':
                el=.062; e=np.abs(do-el); bordo(e,do<el); [filo(np.abs(do-z),x) for z in(.0045,el-.005)]; ap=np.abs(x+so[-1,0]*.45); k=do>el; [filo(np.abs(ap-.010),y,k&(do<el+.13)) for _ in(0,)]; Hq+=.0007*((ap<.012)&k&(do<el+.135)); Dq*=1-.30*np.exp(-(ap/.0009)**2)*k*(do<el+.12); Hq-=.0008*np.exp(-(np.abs(np.abs(x-.02)-.012)/.0016)**2)*np.clip((el+.10-do)/.10,0,1)*k; Dq*=1-.20*np.exp(-(np.abs(np.abs(x-.02)-.012)/.0014)**2)*np.clip((el+.10-do)/.10,0,1)*k
            if ca: filo(np.abs(dc-.0075),sc,dc<9)
        else:
            dav=nome[-1]=='f'; l=L[nome[-1]]; dn,sn=dist(l['collo']); dsp,ssp=dist(l['spalla']); dg,sg=dist(l['giro']); dfi,_=dist(l['fianco']); do,so=dist(l['orlo']); cucita(dfi,forte=.7); cucita(dsp,forte=.8); cucita(dg,forte=0. if cn else .7); ax=np.abs(x); lnt=lung=0
            if cn:
                for d_,s_ in((dn,sn),(dg,sg)): coste(s_,d_<.0110,.0029); cucita(np.abs(d_-.0115),forte=.7); filo(np.abs(d_-.0095),s_); Hq+=.0004*(d_<.0110)
                [filo(np.abs(do-z),so) for z in(.0170,.0205)]; Hq+=.0004*(do<.021)
            if mg: coste(sn,dn<.0175,.0031); cucita(np.abs(dn-.0180),forte=.8); filo(np.abs(dn-.0225),sn); [filo(np.abs(do-z),so) for z in(.0190,.0235)]; Hq+=.0004*(do<.0245); filo(np.abs(dsp-.004),ssp,not dav)
            if bl:
                Hq+=.0004*(do<.004); dc=np.where(True,ax,0)
                if dav:
                    yb=bottoni(m)[0]; xp=.088 if sex=='donna' else .100; yp=m['ye']+(.150 if sex=='donna' else .185); k=np.clip((y-yp)/.03,0,1)*np.clip((yb+.10-y)/.05,0,1); e=np.abs(ax-xp); Hq-=.0009*np.exp(-(e/.0013)**2)*k; Dq*=1-.24*np.exp(-(e/.0012)**2)*k
                    inc=(ax-xp)*.10; w=.072 if sex=='donna' else .080; hp=.045 if sex=='donna' else .052; u_=ax-xp-.022; v_=yp+inc-y; ro=.012; dx=np.abs(u_)-w+ro; dy=v_-hp+ro; ins=(np.where((dx>0)&(dy>0),np.hypot(dx,dy)-ro,np.maximum(dx,dy)-ro)); d_=np.maximum(ins,-v_); pt=d_<0; bordo(np.abs(d_),pt); Hq+=.0009*pt; Dq*=1-.30*np.exp(-(np.maximum(d_,0)/.0030)**2)*(~pt)*(v_>0); e=np.abs(v_+.0035); k=np.abs(u_)<w; Hq-=.0010*np.exp(-(np.abs(v_)/.0012)**2)*k; Dq*=1-.35*np.exp(-(np.abs(v_)/.0011)**2)*k
                    if True:  # taschino a sinistra
                        yt=l['giro'][-1,1]+.005; w=.048 if sex=='donna' else .054; u_=x-(.112 if sex=='donna' else .128); v_=y-yt-u_*.16; d_=np.maximum(np.abs(u_)-w,np.abs(v_)-.012); pt=d_<0; bordo(np.abs(d_),pt); Hq+=.0008*pt; Dq*=1-.28*np.exp(-(np.maximum(d_,0)/.0020)**2)*(~pt)
                    k=(y<l['collo'][0,1])&(y>l['collo'][0,1]-m['chi']-.002); e=np.where(sex=='donna',np.abs(x+.0),np.abs(x)); Hq-=.0014*np.exp(-(e/.0014)**2)*k; Dq*=1-.55*np.exp(-(e/.0014)**2)*k
                else: cucita(ax,forte=1.); k=np.clip((m['ye']+.22-y)/.03,0,1); Dq*=1-.45*np.exp(-(ax/.0014)**2)*k; Hq+=.0010*k*np.clip(x/.002,-0.,1)*(ax<.03); xp=.085; k=np.clip((y-m['ye']-.17)/.03,0,1)*np.clip((l['giro'][-1,1]-.02-y)/.05,0,1); 
            if fe:
                el=m['ela']; dy=y-m['ye']; coste(x,dy<el); cucita(np.abs(dy-el),forte=.9); filo(np.abs(dy-el-.0055),x); [filo(np.abs(dg-z),sg) for z in(.0030,.0080)]; cucita(dn,forte=.8); filo(np.abs(dn-.0055),sn); [filo(np.abs(dsp-z),ssp) for z in(.0055,)]
                if dav: y0=l['collo'][0,1]; t=(y0-y)/.045; e=np.abs(ax-.032*(1-t)); k=(t>-.2)&(t<1); filo(e*.8,y,k); Hq+=.0005*((ax<.032*(1-t))&k)
            if ca:
                filo(np.abs(do-.0065),so); [filo(np.abs(dn-z),sn) for z in(.0045,)]; Hq+=.0005*(do<.0065)
                if dav:
                    e=np.abs(np.abs(x-.001)-.0165); bordo(np.where(x>0,np.abs(x-.0175),np.abs(x+.0155)),ax<.0165) if False else None; Hq+=.0008*(ax<.0165); Dq*=1-.30*np.exp(-((x+.0175 if sex=='donna' else x-.0175)/.0013)**2)-.10*np.exp(-((x-.0175 if sex=='donna' else x+.0175)/.0013)**2); [filo(np.abs(ax-z),y) for z in(.0125,)]
                    for by in bottoni(m): d=np.hypot(x,y-by); Dq*=1-.28*np.exp(-((d-.0066)/.0016)**2)*(d>.0050); k=np.exp(-(x/.0007)**2)*(np.abs(y-by)<.0085); Dq*=1-.25*k
                    a=l['spalla'][0]; b=l['spalla'][1]; dj=dsp; [filo(np.abs(dj-z),ssp,ssp>-1) for z in(.030,)]; cucita(np.abs(dj-.034),forte=.6)
                    if sex=='uomo':
                        x0,x1,yt=.052,.160,l['giro'][-1,1]+.045; hp=.125; e=np.minimum(np.minimum(x-x0,x1-x),np.minimum(yt-y,y-(yt-hp-.016*(1-np.abs(x-(x0+x1)/2)/((x1-x0)/2))))); ins=e>0; bordo(np.abs(e),ins); filo(np.abs(e-.0025),x+y,ins&(yt-y>.004)); [filo(np.abs(yt-y-z),x,ins) for z in(.024,)]
                else: yk_=l['spalla'][1,1]-.055; cucita(np.abs(y-yk_)); filo(np.abs(y-yk_-.004),x); pp_=np.abs(ax-.017); k=np.clip((yk_-y)/.004,0,1)*np.clip((y-yk_+.30)/.25,0,1); Hq-=.0010*np.exp(-(pp_/.0018)**2)*k; Dq*=1-.24*np.exp(-(pp_/.0014)**2)*k
            if gi:
                [filo(np.abs(do-z),so) for z in(.0040,.0270)]; Hq+=.0005*(do<.027); cucita(np.abs(do-.029),forte=.6); [filo(np.abs(dg-z),sg) for z in(.0025,)]; ys=l['giro'][-1,1]+.050; cucita(np.abs(y-ys-ax*.18*(1 if dav else 0)),forte=.9); filo(np.abs(y-ys-ax*.18*(1 if dav else 0)-.004),x); cucita(dn,forte=.8)
                if dav:
                    nas=ax<.0045; z_=np.cos(2*np.pi*y/.0040+np.pi*(x>0)); Hq+=.0010*nas*(.6+.4*z_)-.0009*np.exp(-((ax-.0062)/.0014)**2); Dq*=1-.45*np.exp(-((ax-.0068)/.0022)**2); kk=nas*(z_>-.45)*1.; filo(np.abs(ax-.0165),y); Hq+=.0006*((ax>.0085)&(ax<.018))
                    kq=np.zeros((R,R)); kq[q]=kk*mk; cc_=np.zeros((R,R,3)); cc_[q]=np.array([112,113,116.])*(.85+.25*z_[...,None]); n_=np.maximum(K,kq); al=(kq/np.maximum(n_,1e-6))[...,None]; C=C*(1-al)+cc_*al; K=n_
                    p0,p1=np.array([.118,m['ye']+.170]),np.array([.158,m['ye']+.040]); d_,s_=dist(np.array([p0,p1])); Hq+=.0008*np.exp(-((d_-.006)/.0022)**2)-.0012*np.exp(-(d_/.0018)**2); Dq*=1-.42*np.exp(-(d_/.0016)**2); filo(np.abs(d_-.0095),s_,d_<.04)
        H[q]+=Hq*mk; D[q]=np.where(mk,D[q]*Dq,D[q])
    for k,(w,h) in pezzi(capo).items():
        ox,oy=r['ex_pos'][k]; q=(slice(int((oy-.004)/px),int((oy+h+.004)/px)),slice(int((ox-.004)/px),int((ox+w+.004)/px))); x=xx[q]-ox; y=yy[q]-oy; dent[q]=1
        if k=='collo':
            if fe: c=np.cos(2*np.pi*x/.0036); H[q]+=.0008*c; D[q]*=1+.085*c-.03
            elif bl: e=h-y; Dq_=np.exp(-((e-.004)/.0008)**2); H[q]-=.0003*Dq_; D[q]*=(1-.10*Dq_)*(1+.05*np.exp(-(e/.0015)**2))
            elif ca: e=np.minimum(np.minimum(x,w-x),h-y); s1=np.exp(-((e-.0055)/.0006)**2)*(y>.066); s1=np.maximum(s1,np.exp(-((y-.0035)/.0006)**2)); H[q]-=.0004*s1; D[q]*=1-.10*s1
            else: s1=np.exp(-((y-.043)/.0007)**2); H[q]-=.0004*s1; D[q]*=1-.12*s1
        else:
            d=np.hypot(x-w/2,y-h/2)/(w/2); fori=np.minimum.reduce([np.hypot(x-w/2-a*.0014,y-h/2-b*.0014) for a in(-1,1) for b in(-1,1)]); cc_=np.zeros((R,R,3)); cc_[q]=np.array([52,43,37.] if bl else [226,222,212.])*(1-.30*np.exp(-((d-.72)/.10)**2)-.55*np.exp(-(fori/.0006)**2))[...,None]; kq=np.zeros((R,R)); kq[q]=1; C=np.where(kq[...,None]>0,cc_,C); K=np.maximum(K,kq); H[q]+=.0006*np.exp(-((d-.85)/.12)**2)
    D=np.clip(D,.3,1.5); j=edt(~dent,return_distances=False,return_indices=True); H,D,C,K=(a[tuple(j)] for a in(H,D,C,K))
    gy,gx=np.gradient(gf(H,.55),px); nz=1/np.sqrt(gx**2+gy**2+1); NN=np.stack([-gx*nz,-gy*nz,nz],2); sv=lambda a,n,q:Image.fromarray(np.clip(a,0,255).astype(np.uint8)).save(f'{OUT}capo-{sex}-{capo}-{n}.webp',quality=q,method=4)
    sv(NN*127.5+127.5,'n',88); K3=np.clip(K,0,1)[...,None]; sv(np.repeat((D[...,None]*(1-K3)+K3)*184,3,2),'c',86)
    if capo not in('maglietta','felpa','canotta','sport'): Image.fromarray(np.where(K3>.28,C,[255,0,0]).clip(0,255).astype(np.uint8)//8*8).save(f'{OUT}capo-{sex}-{capo}-col.webp',lossless=True,quality=80,method=4)
    print(sex,capo,'lato m',round(S,2))
if __name__=='__main__': cuoci(*sys.argv[1:3])
