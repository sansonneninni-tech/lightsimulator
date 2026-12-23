# porta un capo cucito nell'app: rifinisce orli e colletto, prende le ossa dalla pelle vicina, torna alla posa di riposo.
# uso: python3 vesti.py <donna|uomo> <capo> [nome nell'app]
import numpy as np,pickle,sys,json
import garments as G,cade
from scipy.spatial import cKDTree
W='/tmp/work/sarto/'
ST=None
def bordo(F,n):
    E=np.concatenate([F[:,[0,1]],F[:,[1,2]],F[:,[2,0]]]); k=np.sort(E,1); u,i,c=np.unique(k,axis=0,return_index=True,return_counts=True); return E[i[c==1]]
def colletto(capo,V,NV,Z,m,glob,P1,BN,posa,gr,mis):  # si costruisce seguendo la linea del collo cucito
    c=m['collo']; g_=glob[c]; k=np.r_[True,g_[1:]!=g_[:-1]]; c=c[k]; Q=V[c]; z=Z[c]; s=np.r_[0,np.cumsum(np.linalg.norm(np.diff(Q,axis=0),axis=1))]; L=s[-1]; ns=97; t=np.linspace(0,1,ns); chiuso=capo=='felpa'; ap=0. if chiuso else .0025 if capo=='giacca' else .006; ss=ap+(L-2*ap)*t; ri=lambda a:np.stack([np.interp(ss,s,a[:,i]) for i in range(a.shape[1])],1); q=ri(Q); z=ri(z)
    for _ in range(12): p=(np.roll(q,1,0)+2*q+np.roll(q,-1,0))/4; p[[0,-1]]=(p[0]+p[-1])/2 if chiuso else q[[0,-1]]; q=p
    ce=q.mean(0); out=G.unit((q-ce)*[1,0,1]); out[:, 1]=0; tg=G.unit(np.gradient(q,axis=0)); up=np.array([0,1.,0]); up=G.unit(up-tg*(tg@up)[:,None]*.8); tp=cKDTree(P1); dcf=np.minimum(ss,L-ss)
    if capo=='felpa': pr=[(.0046,-.014),(.0048,.003),(.0035,.014),(.0010,.0215),(-.0015,.0225),(-.0030,.019),(-.0030,.008)]
    elif capo=='giacca': pr=[(.0062,-.018),(.0058,.006),(.0040,.030),(.0030,.046),(.0008,.0485),(-.0012,.046),(-.0020,.025),(-.0020,.004)]
    else: pr=[(.0015,-.002),(.0015,.012),(.0010,.026),(.0022,.0315),(.0050,.0325),(.0080,.029),(.0115,.018),(.0150,.005),(.0185,-.008)]
    pr=np.array(pr); nr=len(pr); X=[]; vv=np.r_[0,np.cumsum(np.linalg.norm(np.diff(pr,axis=0),axis=1))]; vv=vv/vv[-1]*mis[1]
    # salendo il colletto segue il collo vero, non resta largo come lo scollo
    pc=P1[(np.abs(P1[:,0]-ce[0])<.12)&(P1[:,1]>ce[1]-.08)&(P1[:,1]<ce[1]+.12)&(np.abs(P1[:,2]-ce[2])<.14)]
    def raggio(p):  # raggio del collo attorno al suo asse nella direzione di ogni punto
        rr=np.zeros(len(p)); cc=np.zeros((len(p),3))
        for i_,x in enumerate(p):
            l=pc[np.abs(pc[:,1]-x[1])<.007]; l=l[np.hypot(l[:,0]-ce[0],l[:,2]-ce[2])<.13] if len(l) else l
            if len(l)<6: l=pc[np.argsort(np.abs(pc[:,1]-x[1]))[:40]]
            c_=np.array([(l[:,0].min()+l[:,0].max())/2,x[1],(l[:,2].min()+l[:,2].max())/2]); v=x-c_; v[1]=0; v/=max(np.linalg.norm(v),1e-6); w=l-c_; w[:,1]=0; c_=np.array([ce[0],x[1],ce[2]-.004]); v=(x-c_)*[1,0,1]; v/=max(np.linalg.norm(v),1e-6); w=(l-c_)*[1,0,1]; d_=np.linalg.norm(w,axis=1); k_=(w@v)>.9*d_; rr[i_]=np.quantile(d_[k_],.9) if k_.sum()>2 else 1.; cc[i_]=c_
        return rr,cc
    alt=(max(b for _,b in pr)); wt=lambda b:np.clip(b/.030,0,1)**.8*.88; gio=.006 if capo.startswith('camicia') else .007 if capo=='felpa' else .010
    def verso(x,b):
        r_,c_=raggio(x); 
        for _ in range(6): r_=(np.roll(r_,1)+2*r_+np.roll(r_,-1))/4
        v=(x-c_)*[1,0,1]; l=np.linalg.norm(v,axis=1); ln=l+(np.minimum(r_+gio,l)-l)*wt(b); return x+v/l[:,None]*(ln-l)[:,None]
    ist=[verso(q+up*(b if capo in("felpa","giacca") else max(b,0)),max(b,0)) for _,b in pr]; itop=int(np.argmax(pr[:,1]))
    for i,(a,b) in enumerate(pr):
        x=(ist[i] if i<=itop or not capo.startswith('camicia') else ist[itop]*[1,0,1]+(q+up*b)*[0,1,0]+(ist[0]-ist[itop])*[1,0,1]*((i-itop)/(nr-1-itop))**1.3*.95)+out*a
        if capo.startswith('camicia') and i>=5:  # le punte: più lunghe e aperte verso le spalle
            f=(i-4)/4; pt=np.exp(-dcf/.030)*f; x=x-up*(.022*pt)[:,None]+tg*(np.sign(L/2-ss)*.010*pt)[:,None]+out*(.004*pt)[:,None]
        X.append(x)
    X=np.array(X); 
    def fuori(x,h): d,j=tp.query(x); e=((x-P1[j])*BN[j]).sum(1); return x+BN[j]*np.maximum(h-e,0)[:,None]*(d<.03)[:,None]
    base=[fuori(X[i],.0022+.0004*i) for i in range(nr)]; X=np.array(base)
    if capo.startswith('camicia'):  # la vela appoggia sulla camicia
        tv=cKDTree(V[:len(NV)])
        for i in range(6,nr):
            for _ in range(3): d,j=tv.query(X[i]); e=((X[i]-V[j])*NV[j]).sum(1); X[i]+=NV[j]*np.maximum(.0035-e,0)[:,None]*(d<.02)[:,None]
    for _ in range(2): X[:,1:-1]=(X[:,:-2]+2*X[:,1:-1]+X[:,2:])/4
    nn=np.repeat(out[None],nr,0).copy(); uv=np.stack([np.repeat((t*mis[0])[None],nr,0),np.repeat(vv[:,None],ns,1)],2); T_=gr(nr,ns); i=T_[:,0]//ns; me=(nr//2+1) if not capo.startswith('camicia') else 3
    P=X.reshape(-1,3); a_=P[T_]; fn=np.cross(a_[:,1]-a_[:,0],a_[:,2]-a_[:,0]); est=T_[i<1]; seg=np.sign((np.cross(P[est[:,1]]-P[est[:,0]],P[est[:,2]]-P[est[:,0]])*out[est[:,0]%ns]).sum()); posa(P,seg*np.repeat(np.array([[0,0,0.]]),len(P),0)+nn.reshape(-1,3),np.tile(z,(nr,1)),uv.reshape(-1,2),'collo',T_)
def revers(V,NV,Z,m,glob,F,posa,gr,mis,inn):  # rever e collo della giacca elegante: una striscia sola che si ribalta sul davanti e gira dietro il collo
    c=m['collo']; g_=glob[c]; k=np.r_[True,g_[1:]!=g_[:-1]]; c=c[k]; Q=V[c]; s=np.r_[0,np.cumsum(np.linalg.norm(np.diff(Q,axis=0),axis=1))]; L=s[-1]; ns=241; u=np.linspace(0,1,ns); ss=L*u; ri=lambda a:np.stack([np.interp(ss,s,a[:,i]) for i in range(a.shape[1])],1); q,n_,z,d=ri(Q),ri(NV[c]),ri(Z[c]),ri(inn[c])
    for _ in range(10):
        for a in(q,n_,d): a[1:-1]=(a[:-2]+2*a[1:-1]+a[2:])/4
    for _ in range(60): n_[1:-1]=(n_[:-2]+2*n_[1:-1]+n_[2:])/4
    n_=G.unit(n_); tg=G.unit(np.gradient(q,axis=0)); e=np.cross(n_,tg); e*=np.sign((e*d).sum(1).sum()); e=G.unit(e); sb=float(np.sum(np.linalg.norm(np.diff(m['linee']['f']['collo'],axis=0),axis=1))); sf=np.minimum(ss,L-ss); don=m['xn']<.069; sn=sb-.080; wm=.078 if don else .088
    st=lambda a:np.clip(a,0,1)**2*(3-2*np.clip(a,0,1)); alza=.026*st((sf-sn+.01)/.11)  # quanto il collo sale prima di ribaltarsi
    rev=wm*np.clip(sf/sn,0,1)**.62*(1-.10*np.clip(sf/sn,0,1)**6); punta=st((sf-sn+.030)/.030)*.006; col=.040+(.020-.040)*st((sf-sn-.03)/.10)+.0; W_=np.where(sf<sn,rev+punta,np.where(sf<sn+.0085,.030,col+.016*np.clip(1-(sf-sn-.0085)/.03,0,1)))
    tv=cKDTree(V[:len(NV)]); prof=[(-.55,0),(-.3,0),(0,0),(.06,0),(.16,0),(.30,0),(.46,0),(.62,0),(.80,0),(1,0),(.985,1)]; X=[];vv=[]; up=n_*0+[0,1.,0]
    for t,sotto in prof:
        if t<=0: x=q+up*(alza*(1+t/.55))[:,None]-n_*(.0010+.0015*(-t))[:,None] if np.ndim(t) else q+up*(alza*(1+t/.55))[:,None]-n_*(.0010-.0020*t)+e*(-.0015*t)
        else:
            x=q+e*(W_*t)[:,None]+up*(alza*(1-t)**1.4)[:,None]+G.unit(n_*[1,0,1])*(.004*np.clip(alza/.02,0,1)*(1-t))[:,None]+n_*(.0045*np.clip(t/.16,0,1))
            for _ in range(4):
                dd,j=tv.query(x,k=4); w=1/(dd+.003)**2; w/=w.sum(1,keepdims=True); p=(V[j]*w[...,None]).sum(1); nn=G.unit((NV[j]*w[...,None]).sum(1)); h=((x-p)*nn).sum(1); al=(.0042+.0050*np.exp(-t/.10))*(1-.45*sotto*1)-.0012*sotto; lib=np.clip(alza/.02,0,1)*np.clip(1-t/.75,0,1); tgt=np.where(lib>.02,np.maximum(h,al),al); x=x+nn*(tgt-h)[:,None]
            for _ in range(2): y=x.copy(); y[1:-1]=(x[:-2]+2*x[1:-1]+x[2:])/4; k=np.abs(sf-sn-.002)<.012; x=np.where(k[:,None],x,y)
        X.append(x); vv.append(abs(t))
    X=np.array(X); nr=len(X); y0=max(p for p,_ in prof); v_=np.array([(t+.55)/(1.55) if not so else 1. for t,so in prof]); uv=np.stack([np.repeat((u*mis[0])[None],nr,0),np.repeat((v_*mis[1])[:,None],ns,1)],2); T_=gr(nr,ns); nn=np.repeat(n_[None],nr,0)
    # il verso della stoffa: fuori guarda lontano dal corpo
    posa(X.reshape(-1,3),nn.reshape(-1,3),np.tile(z,(nr,1)),uv.reshape(-1,2),'collo',T_)
def leggi(f):  # posizioni di un capo già scritto
    import gzip
    b=gzip.decompress(open(f,'rb').read()); hl=int.from_bytes(b[:4],'little'); h=json.loads(b[4:4+hl]); n=h['n']; q=np.frombuffer(b,'<u2',n*3,4+hl).reshape(3,n).T/65535; return np.array(h['lo'])+q*(np.array(h['hi'])-h['lo'])
def fuori_camicia(sex,P):  # dietro e ai lati il collo della giacca sta fuori da quello della camicia
    c=leggi(f'/tmp/work/out/{sex}-camicia.capo'); su=c[:,1].max(); z0=c[c[:,1]>su-.03][:,2]; zc=(z0.min()+z0.max())/2; nb=72; A=lambda p:(np.arctan2(p[:,0],p[:,2]-zc)/(2*np.pi)%1)*nb; R_=lambda p:np.hypot(p[:,0],p[:,2]-zc); ny=int(.12/.008); Yk=lambda p:np.floor((p[:,1]-su+.11)/.008).astype(int)
    def griglia(p,f,v0):
        g=np.full((ny,nb),v0); k=(Yk(p)>=0)&(Yk(p)<ny)&(np.abs(p[:,0])<.12); f.at(g,(Yk(p)[k],A(p)[k].astype(int)%nb),R_(p)[k]); return g
    S=griglia(c,np.maximum,0.); g=griglia(P,np.minimum,9.); S=np.maximum.reduce([np.roll(S,i,1) for i in(-1,0,1)]); d=np.where((g<9)&(S>0),S+.003-g,-9); d=np.where(np.arange(ny)[:,None]*.008-.11>-.062,d,-9); s=np.clip(d.max(0),0,.035)
    s=np.maximum.reduce([np.roll(s,i) for i in(-2,-1,0,1,2)])
    for _ in range(10): s=(np.roll(s,1)+2*s+np.roll(s,-1))/4
    a=A(P); i=np.floor(a-.5).astype(int); f=a-.5-i; sh=s[i%nb]*(1-f)+s[(i+1)%nb]*f; st=lambda x:np.clip(x,0,1)**2*(3-2*np.clip(x,0,1)); back=st((np.minimum(a,nb-a)/nb*360-55)/35); w=st((P[:,1]-(su-.115))/.05)*st((.16-np.abs(P[:,0]))/.05)*back; r=np.maximum(R_(P),1e-3); print(sex,'collo in fuori mm',(s*1000).round()[::6]); k=1+sh*w/r; return np.c_[P[:,0]*k,P[:,1],zc+(P[:,2]-zc)*k]
def scrivi(sex,capo,nome=None):
    global ST
    nome=nome or capo; r=pickle.load(open(W+f'{sex}_{capo}_fatto.pkl','rb')); X=r['X1'].copy(); F=r['F']; Fu=r['Fu']; n=len(X); glob=r['glob']; M,dg=G.adj(F,n)
    b0=bordo(F,n); isb=np.zeros(n,bool); isb[b0.ravel()]=1; Mb,db=G.adj(np.c_[b0,b0[:,:1]],n)
    # superficie più fine, senza il rumore del triangolo
    for _ in range(3):
        for l in(.5,-.53): X=X+l*(np.where(isb[:,None],Mb@X/db,M@X/dg)-X)
    for _ in range(8): X=np.where(isb[:,None],.5*X+.5*(Mb@X/db),X)
    pn=np.array(r['nomi'])[r['lab']]; a_=np.zeros(n,bool); a_[glob[np.char.find(pn,'sleeve')>=0]]=1; b_=np.zeros(n,bool); b_[glob[np.char.find(pn,'torso')>=0]]=1; giro=a_&b_
    if giro.any():  # sotto il braccio la stoffa si schiaccia: lì si distende
        d,_=cKDTree(X[giro]).query(X); ys=X[giro][:,1].max(); q=(np.clip(1-d/.06,0,1)*np.clip((ys-.035-X[:,1])/.03,0,1))[:,None]
        for _ in range(25): X=X+q*.6*(np.where(isb[:,None],X,M@X/dg)-X)
    # cresta della manica: i due pezzi si incontrano in cima al braccio, la stoffa vera lì è tonda
    fs=np.zeros(n,bool); bs=np.zeros(n,bool); fs[glob[np.char.find(pn,'sleeve_f')>=0]]=1; bs[glob[np.char.find(pn,'sleeve_b')>=0]]=1; cre=fs&bs
    if cre.any():
        X0=r['X0']; sl_=fs|bs; su=np.zeros(n,bool)
        for sg in(1,-1): k=sl_&(X0[:,0]*sg>0); c_=np.polyfit(X0[k,0],X0[k,1],1); su|=cre&(X0[:,0]*sg>0)&(X0[:,1]>np.polyval(c_,X0[:,0]))
        dd_,_=cKDTree(X[su]).query(X); q=np.clip(1.25-dd_/.028,0,1)[:,None]; P1=r['P1']; t1=cKDTree(P1); BN=cade.normali(P1,r['BF'])
        for it in range(40):
            Y=np.where(isb[:,None],Mb@X/db,M@X/dg); X=X+q*.6*(Y-X)
            if it%5==4: _,j=t1.query(X); h=((X-P1[j])*BN[j]).sum(1); X=X+BN[j]*(np.maximum(.0045-h,0)*(q[:,0]>0))[:,None]
    # la pelle non buca mai la stoffa (le caviglie stanno già dentro la gamba larga)
    P1=r['P1']; t1=cKDTree(P1); BN=cade.normali(P1,r['BF'])
    for _ in range(4): dd_,j=t1.query(X); h=((X-P1[j])*BN[j]).sum(1); X=X+BN[j]*(np.clip((.0075 if capo in('canotta','sport') else .0042)-h,0,.008)*(dd_<.02))[:,None]
    # pesi delle ossa dalla pelle nella stessa posa; maniche dal braccio, busto dal resto
    pose,BF,N,(rot,J0,J1)=cade.corpo(sex); BP=r['P1']; nm=N['names']; D=np.zeros((len(BP),len(nm))); np.add.at(D,(np.arange(len(BP))[:,None],N['J']),N['W']); arm=D[:,[i for i,k in enumerate(nm) if k.startswith(('upperarm','lowerarm','hand'))]].sum(1); pan=np.array(r['nomi'])[r['lab']]; sl=np.zeros(n); np.add.at(sl,glob,np.char.find(pan,'sleeve')>=0); sl=(sl/np.maximum(np.bincount(glob,minlength=n),1))[:,None]
    def vic(m): k=np.where(m)[0]; d,j=cKDTree(BP[k]).query(X,k=8); w=1/(d+.004)**2; w/=w.sum(1,keepdims=True); return (D[k[j]]*w[...,None]).sum(1)
    Z=vic(arm>.15)*sl+vic(arm<.6)*(1-sl)
    if capo in('canotta','sport'):  # aderente: segue esattamente la pelle che ha sotto, mai il braccio che le sta accanto
        nx_=G.normals(X,F,np.arange(n)); d,j=cKDTree(BP).query(X,k=48); w=np.clip((nx_[:,None]*BN[j]).sum(2)-.25,0,1)/(d+.003)**3*(arm[j]<.5); ok=w.sum(1)>1; w/=np.maximum(w.sum(1,keepdims=True),1e-9); Z=np.where(ok[:,None],(D[j]*w[...,None]).sum(1),Z)
    for _ in range(3 if capo in('canotta','sport') else 18): Z=.5*Z+.5*(M@Z)/dg
    top='maglietta' in capo or 'camicia' in capo or 'felpa' in capo or capo in('giacca','blazer','canotta','sport')
    if top: leg=np.array([k.startswith(('thigh','calf')) for k in nm]); pz=N['B']['pelvis'][2,3]; bk=np.clip((pz+.05-X[:,2])/.07,0,1); mv=Z[:,leg].sum(1)*bk; Z[:,leg]*=(1-bk)[:,None]; Z[:,nm.index('pelvis')]+=mv
    if r.get('mio') is not None and r['mio'].get('tipo')=='gonna':  # la gonna passa da una gamba all'altra senza strapparsi, dal ginocchio in giù segue il polpaccio
        ix=nm.index; hp=N['B']['thigh_l'][1,3]; kn=J1[ix('calf_l'),1]; s_=lambda a:np.clip(a,0,1)**2*(3-2*np.clip(a,0,1)); giu=s_((hp-.02-X[:,1])/.12); cx=abs(J1[ix('calf_l'),0]); l=s_((X[:,0]/np.maximum(cx,.06)+1)/2); g_=s_((kn+.05-X[:,1])/.10); Zn=np.zeros_like(Z)
        for x,q in(('l',l),('r',1-l)): Zn[:,ix('thigh_'+x)]=q*(1-g_); Zn[:,ix('calf_'+x)]=q*g_
        Z=Z*(1-giu)[:,None]+Zn*giu[:,None]
    # spessore: l'orlo gira all'interno
    Nn=G.normals(X,F,np.arange(n)); nx=n; 
    # maglia con le cuciture del cartamodello (coordinate della stoffa in metri)
    import tessuto; V=X[glob]; U,lato=tessuto.disponi(r); Z=Z[glob]; NV=Nn[glob]; I=Fu; e=bordo(I,len(V)); real=isb[glob[e]].all(1)&True
    be={tuple(sorted(q)) for q in b0.tolist()}; e=np.array([q for q in e.tolist() if tuple(sorted((glob[q[0]],glob[q[1]]))) in be]); ids=np.unique(e); mp=-np.ones(len(V),int); 
    # direzione verso l'interno del capo
    g=np.zeros((n,3)); c=np.zeros(n)
    for a,b in b0: g[a]+=0
    inn=G.unit((M@X)/dg-X); inn=inn[glob]; P2=[];U2=[];Z2=[];I2=[]; off=len(V)
    for lv,(d,s) in enumerate(((.0016,.0004),(.0024,.010))): P2.append(V[ids]-NV[ids]*d+inn[ids]*s); U2.append(U[ids]+.0); Z2.append(Z[ids])
    mp[ids]=np.arange(len(ids)); m=len(ids); a,b=e[:,0],e[:,1]; A0,B0=off+mp[a],off+mp[b]; A1,B1=A0+m,B0+m; I=np.concatenate([I,np.c_[b,a,A0],np.c_[b,A0,B0],np.c_[B0,A0,A1],np.c_[B0,A1,B1]]); V=np.concatenate([V]+P2); U=np.concatenate([U]+U2); Z=np.concatenate([Z]+Z2)
    if r.get('mio') is not None and r['mio'].get('tipo')=='sopra':
        import tela; m_=r['mio']; giunte=tela.pezzi(capo)
        def posa(q,nn,z,uvp,ex,T):
            nonlocal V,U,Z,I
            a_=q[T]; fn=np.cross(a_[:,1]-a_[:,0],a_[:,2]-a_[:,0]); T=T if (fn*nn[T[:,0]]).sum()>0 else T[:,::-1]; I=np.concatenate([I,T+len(V)]); V=np.concatenate([V,q]); U=np.concatenate([U,(np.array(r['ex_pos'][ex])+uvp)/lato]); Z=np.concatenate([Z,z])
        gr=lambda a,b:np.array([t for i in range(a-1) for j in range(b-1) for t in((i*b+j,i*b+j+1,i*b+j+b),(i*b+j+1,i*b+j+b+1,i*b+j+b))])
        if 'collo' in giunte:  # la pelle vera del collo (viso compreso) nella posa del capo
            if ST is None: ST=pickle.load(open(G.W+'stato.pkl','rb'))
            c_=ST[sex]; A0=np.r_[c_['BP'],c_['VP']]; An=np.r_[c_['BN'],c_['VN']]; ny=N['B']['neck_01'][1,3]; k=(np.abs(A0[:,1]-ny)<.16)&(np.abs(A0[:,0])<.14); A0,An=A0[k],An[k]; _,j=cKDTree(N['P']).query(A0); Dk=D[j]; Rk=np.stack([q(1).as_matrix() for q in rot]); Tk=J1-np.einsum('nij,nj->ni',Rk,J0); Mk=np.einsum('nk,kij->nij',Dk,Rk); A1=np.einsum('nij,nj->ni',Mk,A0)+Dk@Tk; An=G.unit(np.einsum('nij,nj->ni',Mk,An)); ta=cKDTree(A1); vi=np.where(np.abs(V[:,1]-V[m_['collo']][:,1].mean())<.10)[0]
            for _ in range(5): d_,j=ta.query(V[vi]); e_=((V[vi]-A1[j])*An[j]).sum(1); V[vi]+=An[j]*(np.clip(.0040-e_,0,.012)*(d_<.035))[:,None]
            if capo=='blazer': revers(V[:len(glob)],NV,Z,m_,glob,F,posa,gr,giunte['collo'],inn)
            else: colletto(capo,V,NV,Z,m_,glob,A1,An,posa,gr,giunte['collo'])
        if 'bottone' in giunte:
            wk=np.where(np.array(r['nomi'])[r['lab']]=='torso_f')[0]; tu=cKDTree(r['U'][wk]); nr_=16; rag=[(a_*(1.9 if capo=='blazer' else 1),b_*(1.3 if capo=='blazer' else 1)) for a_,b_ in((0,.0030),(.0026,.0030),(.0044,.0034),(.0054,.0028),(.0056,.0004))]
            for by in tela.bottoni(m_):
                t=np.arange(nr_+1)/nr_*2*np.pi; c_=np.c_[np.cos(t),np.sin(t)]; pp=np.concatenate([c_*q_+[0,by] for q_,_ in rag]); al=np.repeat([h_ for _,h_ in rag],nr_+1); uu_=np.concatenate([c_*q_/.0056*.0078/(1.9 if capo=='blazer' else 1)+.008 for q_,_ in rag]); d,j=tu.query(np.array([[0,by]]),k=4); k=wk[j[0]]; w_=1/(d[0]+.002)**2; w_/=w_.sum(); c0=(V[k]*w_[:,None]).sum(0); nn=G.unit((NV[k]*w_[:,None]).sum(0)); e2=G.unit(np.array([0,1,0])-nn*nn[1]); e1=np.cross(e2,nn); q=c0+np.outer(pp[:,0],e1)+np.outer(pp[:,1]-by,e2)+np.outer(al,nn); posa(q,np.repeat(nn[None],len(q),0),np.repeat((Z[k]*w_[:,None]).sum(0)[None],len(q),0),uu_,'bottone',gr(len(rag),nr_+1))
    elif r.get('mio') is not None and r['mio'].get('tipo')!='gonna':  # passanti e bottone veri, con il loro spessore
        import denim; m_=r['mio']; wk=np.where((np.array(r['nomi'])[r['lab']]=='wb'))[0]; uv=r['U'][wk]; Wb=m_['Wb']; h=uv[:,1].max(); tu=cKDTree(uv)
        def su_(p):  # dal piano della cintura al corpo: posizione, normale, ossa
            d,j=tu.query(p,k=6); d=1/(d+.0015)**2; d/=d.sum(1,keepdims=True); k=wk[j]; return (V[k]*d[...,None]).sum(1),G.unit((NV[k]*d[...,None]).sum(1)),(Z[k]*d[...,None]).sum(1)
        def pezzo(p,alt,uvp,ex,T):
            nonlocal V,U,Z,I
            q,nn,z=su_(p); ox,oy=r['ex_pos'][ex]; a_=q[T]; fn=np.cross(a_[:,1]-a_[:,0],a_[:,2]-a_[:,0]); T=T if (fn*nn[T[:,0]]).sum()>0 else T[:,::-1]; I=np.concatenate([I,T+len(V)]); V=np.concatenate([V,q+nn*alt[:,None]]); U=np.concatenate([U,(np.array([ox,oy])+uvp)/lato]); Z=np.concatenate([Z,z])
        gr=lambda a,b:np.array([t for i in range(a-1) for j in range(b-1) for t in((i*b+j,i*b+j+1,i*b+j+b),(i*b+j+1,i*b+j+b+1,i*b+j+b))])
        w,l=denim.EXTRA['passante']; tx=np.array([0,.04,.2,.5,.8,.96,1]); ty=np.linspace(0,1,12)
        for f_ in(.105/Wb,.30,.5,.70,1-.105/Wb):
            A_,B_=np.meshgrid(ty,tx,indexing='ij'); A_,B_=A_.ravel(),B_.ravel(); p=np.c_[f_*Wb+(B_-.5)*w*.82,A_*h]; e=np.where((B_<.02)|(B_>.98),-.0004,.0010); arc=.0022*np.sin(np.pi*A_)**.5*((B_>.02)&(B_<.98)); pezzo(p,e+arc+.0008*((B_>.02)&(B_<.98)),np.c_[B_*w,A_*l],'passante',gr(12,7))
        nr_=20; rag=[(0,.0042),(.0030,.0041),(.0060,.0036),(.0078,.0040),(.0086,.0032),(.0088,.0005)]; w=denim.EXTRA['bottone'][0]; pp=[];al=[];uu_=[]
        for q_,h_ in rag:
            t=np.arange(nr_+1)/nr_*2*np.pi; c_=np.c_[np.cos(t),np.sin(t)]; pp.append(c_*q_+[.0125,h/2]); al.append(np.full(nr_+1,h_)); uu_.append(c_*q_/.0088*w/2*.96+w/2)
        pezzo(np.concatenate(pp),np.concatenate(al),np.concatenate(uu_),'bottone',gr(len(rag),nr_+1))
    J=np.argsort(-Z,1)[:,:4]; w=np.take_along_axis(Z,J,1); w=np.where(w<.01,0,w); w/=w.sum(1,keepdims=True)
    R1=np.stack([q(1).as_matrix() for q in rot]); T=J1-np.einsum('nij,nj->ni',R1,J0); A=(R1[J]*w[...,None,None]).sum(1); t=(T[J]*w[...,None]).sum(1); P=np.linalg.solve(A,(V-t)[...,None])[...,0]
    if capo=='blazer': P=fuori_camicia(sex,P)
    if ST is None: ST=pickle.load(open(G.W+'stato.pkl','rb'))
    g1=dict(P=P,U=U,I=I,J=J,W=w,names=nm,S=np.zeros((len(P),1)),rig='x'); G.LATO=lato; print(sex,nome,'vertici',len(P),'KB',G.finish(nome,sex,ST[sex],g1,P)//1024); return P,I
if __name__=='__main__': scrivi(*sys.argv[1:])
