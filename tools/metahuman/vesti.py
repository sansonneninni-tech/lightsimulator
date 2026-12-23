# porta un capo cucito nell'app: rifinisce orli e colletto, prende le ossa dalla pelle vicina, torna alla posa di riposo.
# uso: python3 vesti.py <donna|uomo> <capo> [nome nell'app]
import numpy as np,pickle,sys,json
import garments as G,cade
from scipy.spatial import cKDTree
W='/tmp/work/sarto/'
ST=None
def bordo(F,n):
    E=np.concatenate([F[:,[0,1]],F[:,[1,2]],F[:,[2,0]]]); k=np.sort(E,1); u,i,c=np.unique(k,axis=0,return_index=True,return_counts=True); return E[i[c==1]]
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
    # la pelle non buca mai la stoffa
    P1=r['P1']; t1=cKDTree(P1); BN=cade.normali(P1,r['BF'])
    for _ in range(4): dd_,j=t1.query(X); h=((X-P1[j])*BN[j]).sum(1); X=X+BN[j]*(np.clip(.0042-h,0,.006)*(dd_<.02))[:,None]
    # pesi delle ossa dalla pelle nella stessa posa; maniche dal braccio, busto dal resto
    pose,BF,N,(rot,J0,J1)=cade.corpo(sex); BP=r['P1']; nm=N['names']; D=np.zeros((len(BP),len(nm))); np.add.at(D,(np.arange(len(BP))[:,None],N['J']),N['W']); arm=D[:,[i for i,k in enumerate(nm) if k.startswith(('upperarm','lowerarm','hand'))]].sum(1); pan=np.array(r['nomi'])[r['lab']]; sl=np.zeros(n); np.add.at(sl,glob,np.char.find(pan,'sleeve')>=0); sl=(sl/np.maximum(np.bincount(glob,minlength=n),1))[:,None]
    def vic(m): k=np.where(m)[0]; d,j=cKDTree(BP[k]).query(X,k=8); w=1/(d+.004)**2; w/=w.sum(1,keepdims=True); return (D[k[j]]*w[...,None]).sum(1)
    Z=vic(arm>.15)*sl+vic(arm<.6)*(1-sl)
    for _ in range(18): Z=.5*Z+.5*(M@Z)/dg
    top='maglietta' in capo or 'camicia' in capo or 'felpa' in capo
    if top: leg=np.array([k.startswith(('thigh','calf')) for k in nm]); pz=N['B']['pelvis'][2,3]; bk=np.clip((pz+.05-X[:,2])/.07,0,1); mv=Z[:,leg].sum(1)*bk; Z[:,leg]*=(1-bk)[:,None]; Z[:,nm.index('pelvis')]+=mv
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
    if capo=='pantaloni':  # il fondo gamba si muove con la caviglia vera e le sta fuori
        if ST is None: ST=pickle.load(open(G.W+'stato.pkl','rb'))
        fg=ST[sex]['fg']; FB=ST[sex]['FB']; Df=np.zeros((len(FB),len(nm))); ix=np.array([nm.index(z) if z in nm else -1 for z in fg['names']])
        for q in range(fg['J'].shape[1]): jj=ix[fg['J'][:,q]]; ok=jj>=0; np.add.at(Df,(np.where(ok)[0],jj[ok]),fg['W'][ok,q])
        Df/=np.maximum(Df.sum(1,keepdims=True),1e-9); R1=np.stack([q(1).as_matrix() for q in rot]); T=J1-np.einsum('nij,nj->ni',R1,J0); FP=np.einsum('nk,kij,nj->ni',Df,R1,FB)+Df@T; FN=G.normals(FP,fg['I'],G.weld(FB)); k=FP[:,1]>FP[:,1].min()+.055; tf=cKDTree(FP[k]); hy=V[:,1].min()
        print('caviglia',FP[k][:,1].min().round(3),FP[k][:,1].max().round(3),'orlo',hy.round(3))
        g=ST[sex]['g']; Dg=np.zeros((len(g['P']),len(nm))); ix=np.array([nm.index(z) if z in nm else -1 for z in g['names']])
        for q in range(g['J'].shape[1]): jj=ix[g['J'][:,q]]; ok=jj>=0; np.add.at(Dg,(np.where(ok)[0],jj[ok]),g['W'][ok,q])
        Dg/=np.maximum(Dg.sum(1,keepdims=True),1e-9); GP=np.einsum('nk,kij,nj->ni',Dg,R1,ST[sex]['BP'])+Dg@T; A_=np.r_[GP,FP[k]]; Dz=np.r_[Dg,Df[k]]
        for sg in(1,-1):  # attorno alla caviglia vera, a raggiera: dove la gamba sporge la stoffa si allarga tutta insieme
            va=np.where((V[:,0]*sg>0)&(V[:,1]<hy+.16))[0]; ba=np.where((A_[:,0]*sg>0)&(A_[:,1]<hy+.20)&(A_[:,1]>hy-.03)&(np.abs(A_[:,0])<.28))[0]; ys=np.linspace(hy-.01,hy+.17,19); na=48; cx=[];R_=[]
            for y in ys:
                q=A_[ba][np.abs(A_[ba][:,1]-y)<.011]; c=(q.min(0)+q.max(0))/2 if len(q)>8 else cx[-1]; cx.append(c); aq=np.arctan2(q[:,0]-c[0],q[:,2]-c[2]); rq=np.hypot(q[:,0]-c[0],q[:,2]-c[2]); gr=(np.arange(na)+.5)/na*2*np.pi-np.pi; da=np.abs((gr[:,None]-aq[None]+np.pi)%(2*np.pi)-np.pi); R_.append(np.where(da<.16,rq[None],0).max(1) if len(q)>8 else R_[-1])
            cx=np.array(cx); R_=np.array(R_); R_=np.maximum(R_,(np.roll(R_,1,1)+np.roll(R_,-1,1))/2)
            for _ in range(2): R_=(np.roll(R_,1,1)+2*R_+np.roll(R_,-1,1))/4
            fy=np.clip((V[va,1]-ys[0])/(ys[1]-ys[0]),0,len(ys)-1.001); i0=fy.astype(int); t=fy-i0; c=cx[i0]*(1-t)[:,None]+cx[i0+1]*t[:,None]; dx,dz=V[va,0]-c[:,0],V[va,2]-c[:,2]; an=np.arctan2(dx,dz); fa=((an+np.pi)/(2*np.pi)*na-.5)%na; a0=fa.astype(int)%na; ta_=fa-np.floor(fa); a1=(a0+1)%na
            gt=lambda i:R_[i,a0]*(1-ta_)+R_[i,a1]*ta_; rb=gt(i0)*(1-t)+gt(i0+1)*t+.0045; rc=np.hypot(dx,dz); m_=np.clip((hy+.16-V[va,1])/.05,0,1); rn=rc+(np.maximum(rc,rb)-rc)*m_; V[va,0]=c[:,0]+dx/np.maximum(rc,1e-6)*rn; V[va,2]=c[:,2]+dz/np.maximum(rc,1e-6)*rn; print(sex,sg,'allargato max mm',(rn-rc).max()*1000//1)
        dd_,j=cKDTree(A_).query(V,k=6); ww=1/(dd_+.004)**2; ww/=ww.sum(1,keepdims=True); t=np.clip(1-(V[:,1]-hy)/.12,0,1)[:,None]; Z=Z*(1-t)+t*(Dz[j]*ww[...,None]).sum(1)
    J=np.argsort(-Z,1)[:,:4]; w=np.take_along_axis(Z,J,1); w=np.where(w<.01,0,w); w/=w.sum(1,keepdims=True)
    R1=np.stack([q(1).as_matrix() for q in rot]); T=J1-np.einsum('nij,nj->ni',R1,J0); A=(R1[J]*w[...,None,None]).sum(1); t=(T[J]*w[...,None]).sum(1); P=np.linalg.solve(A,(V-t)[...,None])[...,0]
    if ST is None: ST=pickle.load(open(G.W+'stato.pkl','rb'))
    g1=dict(P=P,U=U,I=I,J=J,W=w,names=nm,S=np.zeros((len(P),1)),rig='x'); G.LATO=lato; print(sex,nome,'vertici',len(P),'KB',G.finish(nome,sex,ST[sex],g1,P)//1024); return P,I
if __name__=='__main__': scrivi(*sys.argv[1:])
