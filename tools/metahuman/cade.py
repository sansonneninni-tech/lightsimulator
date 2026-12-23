# sartoria: i pannelli del cartamodello si cuciono piano attorno al corpo a braccia aperte, poi il corpo abbassa le
# braccia e la stoffa cade col suo peso. uso: python3 cade.py <donna|uomo> <capo> [capi già indossati, dal più interno]
import numpy as np,pickle,json,sys,time
from numba import njit,prange
from scipy.spatial import cKDTree
from scipy.spatial.transform import Rotation as Ro, Slerp
W='/tmp/work/sarto/'; unit=lambda v:v/np.maximum(np.linalg.norm(v,axis=-1,keepdims=True),1e-12)
# vestibilità: si cuce comodo e poi la stoffa si stringe fino alla misura voluta. Quota nel pannello (0 fondo, 1 cima) e fattore di larghezza
FIT={('donna','pantaloni'):([0,.42,.70,.85,1],[.78,.80,.93,1,1]),('uomo','pantaloni'):([0,.42,.70,.85,1],[.80,.87,.96,1,1]),('donna','maglietta'):([0,.3,.55,.75,1],[.92,.86,.93,1,1]),('uomo','maglietta'):([0,.4,.7,1],[.93,.93,.97,1])}
STOFFA=dict(maglietta=dict(ben=3e-5,off=.0035,alza=.07),jeans=dict(ben=2e-6,off=.005,alza=0.),pantaloni=dict(ben=5e-6,off=.005,alza=0.),cargo=dict(ben=3e-6,off=.005,alza=0.),bermuda=dict(ben=2.5e-6,off=.005,alza=0.),pantaloncini=dict(ben=2.5e-6,off=.005,alza=0.),camicia=dict(ben=1.2e-5,off=.0045,alza=.07),felpa=dict(ben=2.5e-6,off=.007,alza=.07),giacca=dict(ben=1.5e-6,off=.009,alza=0.),aderente=dict(ben=3e-5,off=.003,alza=0.),canotta=dict(ben=2e-5,off=.003,alza=0.),gonna=dict(ben=1e-5,off=.004,alza=0.))
STOFFA['camicia-corta']=STOFFA['camicia']; STOFFA['sport']=STOFFA['canotta']; STOFFA['blazer']=dict(ben=1.2e-6,off=.0075,alza=0.); STOFFA['minigonna']=dict(ben=2.5e-6,off=.005,alza=0.); STOFFA['gonna-lunga']=STOFFA['gonna']=dict(ben=6e-5,off=.005,alza=0.)
def corpo(sex):
    b={'donna':'ada','uomo':'bruce'}[sex]; N=pickle.load(open('/tmp/work/ossa.pkl','rb'))[b]; R=json.load(open('/tmp/work/pose.json'))[sex+'-piedi']['r']; J0=np.array([N['B'][n][:3,3] for n in N['names']])
    M=np.array([np.array(R[n]).reshape(4,4).T for n in N['names']]); s=np.linalg.norm(M[0][:3,0]); M[:,:3]/=s; M[:,:3,3]-=(M[0]@np.r_[J0[0],1])[:3]-J0[0]  # bacino fermo
    P0=N['P']; ix=N['J']; wt=N['W']; rot=[Slerp([0,1],Ro.from_matrix(np.stack([np.eye(3),m[:3,:3]]))) for m in M]; J1=np.array([(m@np.r_[j,1])[:3] for m,j in zip(M,J0)]); F=N['I']; J1=J1-(J1-J0)[N['names'].index('pelvis')]  # il corpo resta dov'è: uno spostamento laterale farebbe scivolare i capi su una spalla
    def pose(t):
        Rt=np.stack([r(t).as_matrix() for r in rot]); T=(1-t)*J0+t*J1-np.einsum('nij,nj->ni',Rt,J0); X=np.zeros_like(P0)
        for k in range(4): X+=wt[:,k:k+1]*(np.einsum('nij,nj->ni',Rt[ix[:,k]],P0)+T[ix[:,k]])
        return X
    return pose,F,N,(rot,J0,J1)
def scarpa(sex,N,pose_=None):  # la scarpa bassa, per far cadere il fondo gamba fuori dal tallone
    import gzip
    b=gzip.decompress(open(f'/tmp/work/out/{sex}-sneakers.capo','rb').read()); hl=int.from_bytes(b[:4],'little'); h=json.loads(b[4:4+hl]); n=h['n']; q=np.frombuffer(b,'<u2',n*3,4+hl).reshape(3,n).T/65535; P=np.array(h['lo'])+q*(np.array(h['hi'])-h['lo']); at=4+hl+-(-n*6//4)*4+n*4; I=np.cumsum(np.frombuffer(b,'<i4',h['t']*3,at)).reshape(-1,3); return P,I
def normali(P,F):
    n=np.zeros_like(P); f=np.cross(P[F[:,1]]-P[F[:,0]],P[F[:,2]]-P[F[:,0]])
    for k in range(3): np.add.at(n,F[:,k],f)
    return unit(n)
def colora(E,n):  # gruppi di vincoli senza punti in comune: si risolvono in parallelo e senza ordine
    col=np.zeros(len(E),int); used=[set() for _ in range(n)]
    for i,(a,b) in enumerate(E.tolist()):
        c=0
        while c in used[a] or c in used[b]: c+=1
        col[i]=c; used[a].add(c); used[b].add(c)
    o=np.argsort(col,kind='stable'); return o,np.r_[0,np.cumsum(np.bincount(col))]
@njit(cache=True,fastmath=True)
def passo(X,V,w,E,L,c,Q,N,H,fr,g,dt,sub,damp,vmax,qt):  # qt: quota tenuta ferma (cintura), -99 se libera
    n=len(X); P=X.copy()
    for _ in range(sub):
        for i in range(n):
            V[i,1]-=g*dt; s=np.sqrt(V[i,0]**2+V[i,1]**2+V[i,2]**2); k=damp*(vmax/s if s>vmax else 1.)
            for d in range(3): V[i,d]*=k; P[i,d]=X[i,d]; X[i,d]+=V[i,d]*dt
        for e in range(len(E)):
            a,b=E[e,0],E[e,1]; dx,dy,dz=X[a,0]-X[b,0],X[a,1]-X[b,1],X[a,2]-X[b,2]; l=np.sqrt(dx*dx+dy*dy+dz*dz)+1e-12; C=l-L[e]
            if c[e]<0 and C>0: continue   # solo distanza minima
            q=C/((w[a]+w[b])+abs(c[e])/(dt*dt))/l; X[a,0]-=dx*q*w[a];X[a,1]-=dy*q*w[a];X[a,2]-=dz*q*w[a];X[b,0]+=dx*q*w[b];X[b,1]+=dy*q*w[b];X[b,2]+=dz*q*w[b]
        for i in range(n):
            h=(X[i,0]-Q[i,0])*N[i,0]+(X[i,1]-Q[i,1])*N[i,1]+(X[i,2]-Q[i,2])*N[i,2]-H[i]
            if h<0:
                h=max(h,-.004)
                for d in range(3): X[i,d]-=h*N[i,d]
                mx,my,mz=X[i,0]-P[i,0],X[i,1]-P[i,1],X[i,2]-P[i,2]; mn=mx*N[i,0]+my*N[i,1]+mz*N[i,2]; tx,ty,tz=mx-mn*N[i,0],my-mn*N[i,1],mz-mn*N[i,2]; tl=np.sqrt(tx*tx+ty*ty+tz*tz)+1e-12; k=min(1.,fr*(-h+1e-5)/tl); X[i,0]-=tx*k;X[i,1]-=ty*k;X[i,2]-=tz*k
        for i in range(n):
            if qt[i]>-90: X[i,1]+=.25*(qt[i]-X[i,1])
            for d in range(3): V[i,d]=(X[i,d]-P[i,d])/dt
def indossa(sex,capo,sotto=(),log=True,T=(90,40,60,90)):
    t0=time.time(); D=pickle.load(open(W+f'{sex}_{capo}.pkl','rb')); S=STOFFA[capo]; pose,BF,N,(rot,J0_,J1_)=corpo(sex); zc=np.mean([N['B'][k][2,3] for k in('pelvis','neck_01')])+.012
    mio=D.get('mio'); V0=D['V']/100+([0,0,0] if mio else [0,S['alza'],zc]); F=D['F']; glob=D['glob']; U=D['U']/100; Ut=U; U=D['Us']/100 if mio else U; n=len(V0); nomi=np.array(D['nomi'])[D['lab']]; side=np.where(V0[:,2]>zc,1.,-1.)
    pg=np.char.startswith(nomi,'pant')
    if pg.any() and not mio:  # le gambe dei pannelli seguono l'asse della gamba vera
        q=lambda k,x:N['B'][k+x][:3,3]
        for x,sg in(('_l',1),('_r',-1)):
            k=np.where(pg&(np.char.endswith(nomi,x)))[0]; y=V0[k,1]; J=np.array([q('foot',x),q('calf',x),q('thigh',x)]); J=J[np.argsort(J[:,1])]; ax=np.interp(y,J[:,1],J[:,0]); ce=np.zeros(len(k)); ys=np.arange(y.min(),y.max()+.02,.02); m=[]
            for t in ys: r=V0[k][np.abs(y-t)<.02][:,0]; m.append((r.min()+r.max())/2 if len(r) else m[-1])
            cr=q('thigh',x)[1]-.08; b=np.clip((cr-y)/.12,0,1); V0[k,0]+=(ax-np.interp(y,ys,m))*b
    ed=lambda F:np.unique(np.sort(np.concatenate([F[:,[0,1]],F[:,[1,2]],F[:,[2,0]]]),1),axis=0); E=ed(F); L=np.linalg.norm(U[E[:,0]]-U[E[:,1]],axis=1)
    f_=np.ones(n); man=np.char.find(nomi,'sleeve')>=0
    if (sex,capo) in FIT and not mio:
        for q in np.unique(D['lab']): k=D['lab']==q; f_[k]=.78 if man[k][0] else 1. if nomi[k][0].startswith('wb') else np.interp((U[k,1]-U[k,1].min())/np.ptp(U[k,1]),*FIT[sex,capo])
    def corte(a,b): d_=U[a]-U[b]; g=(f_[a]+f_[b])/2; m=man[a]; return np.hypot(d_[:,0]*g,d_[:,1]*np.where(m,.93,1)) if not mio else np.hypot(d_[:,0],d_[:,1])
    # piega: vertici opposti di due facce vicine
    d={}
    for f in F.tolist():
        for a,b,c in((0,1,2),(1,2,0),(2,0,1)): d.setdefault((min(f[a],f[b]),max(f[a],f[b])),[]).append(f[c])
    B=np.array([v for v in d.values() if len(v)==2]); LB=np.linalg.norm(U[B[:,0]]-U[B[:,1]],axis=1)
    se=D['S']; L0=np.linalg.norm(V0[se[:,0]]-V0[se[:,1]],axis=1); C=np.concatenate([E,B,se]); R=np.concatenate([L,LB,L0]); co=np.concatenate([np.full(len(E),1e-8),np.full(len(B),S['ben']),np.full(len(se),1e-9)])
    o,_=colora(C,n); inv=np.argsort(o); C=C[o].astype(np.int64); R=R[o]; co=co[o]; si=inv[len(E)+len(B):]
    X=V0.copy(); Ve=np.zeros_like(X); w=np.ones(n); wb=np.char.startswith(nomi,'wb')
    if wb.any() and not mio:  # la cintura stringe poco sulla vita
        k=inv[:len(E)][wb[E].all(1)]; R[k]*=.985 if sex=='donna' else .96
    R0=R[inv[:len(E)+len(B)]].copy(); R2=R0*np.r_[corte(E[:,0],E[:,1])/L,corte(B[:,0],B[:,1])/LB]
    kz=np.where(side>0,1.,0.); kk=np.c_[V0,kz]; sp=cKDTree(kk).query(kk*[-1,1,1,1])[1]
    tot=sum(T); dt=1/600; sotto_=[pickle.load(open(W+f'{sex}_{c}_fatto.pkl','rb')) for c in sotto]
    ft=(N['W']*np.isin(N['J'],[k for k,z in enumerate(N['names']) if z.startswith(('foot','ball','upperarm','lowerarm','hand','thumb','index','middle','ring','pinky'))])).sum(1)>.5; ok=np.r_[~ft if pg.any() or (mio and mio.get('tipo')=='gonna') else np.ones(len(ft),bool),*[np.isin(np.arange(len(c['X1'])),c['glob'][np.char.startswith(np.array(c['nomi'])[c['lab']],'torso')]) if mio and mio.get('tipo')=='sopra' else np.ones(len(c['X1']),bool) for c in sotto_]]
    sc=scarpa(sex,N) if mio and mio['ye']<.2 else None  # il fondo gamba si posa sulla scarpa
    arti=(N['W']*np.isin(N['J'],[k for k,z in enumerate(N['names']) if z.startswith(('calf','thigh','upperarm','lowerarm'))])).sum(1)[:,None]
    if mio:
        su_=mio.get('tipo')=='sopra'; gam=np.where(np.char.endswith(nomi,'_l'),0,1); sot=pg&(V0[:,1]<mio['yc']-.015); tl=None; al=[(N['W']*np.isin(N['J'],[k for k,z in enumerate(N['names']) if z in(f'thigh_{x}',f'calf_{x}',f'foot_{x}',f'ball_{x}')])).sum(1)[ok[:len(N['W'])]]>.5 for x in('r','l')]
        if su_:  # la manica sente solo il suo braccio e la spalla, il busto non sente gli avambracci
            sot=np.ones(n,bool); gam=np.where(man,np.where(np.char.endswith(nomi,'_l'),0,1),2); pes=lambda *z:(N['W']*np.isin(N['J'],[k for k,q in enumerate(N['names']) if q in z or q[:-2] in z])).sum(1)[ok[:len(N['W'])]]; bx=N['P'][ok[:len(N['W'])],0]; dita=lambda:pes('hand','lowerarm')
            tut=pes(*[f'{d}_0{i}' for d in('thumb','index','middle','ring','pinky') for i in(1,2,3)],'hand','lowerarm','upperarm'); cl=pes('clavicle'); al=[~((tut+cl>.35)&(bx>0)),~((tut+cl>.35)&(bx<0)),tut>.93]; pes_=pes
    asc=np.zeros(n); libera=np.full(n,-99.); quota=np.where(wb&bool(mio and mio.get('tipo')=='gonna'),V0[:,1],-99.)
    for i in range(tot):
        a=min(1,(i+1)/(T[0]*.8)); a=a*a*(3-2*a); R[si]=L0*(1-a); z_=np.clip((i-T[0])/60,0,1); R[inv[:len(E)+len(B)]]=R0*(1-z_)+R2*z_; u=np.clip((i-T[0]-T[1])/T[2],0,1); u=u*u*(3-2*u)
        mag=0.*(1-np.clip((i-T[0])/(T[1]*.8),0,1))  # mentre si cuce gli arti sono più magri, poi riempiono il capo
        if i in(0,T[0]) or 0<u<1 or i==T[0]+T[1]+T[2]:
            P=pose(u); Bn=normali(P,BF); P=P-Bn*arti*mag; Ps=[P]+[c['X1'] if u>=1 else c['X0']*(1-u)+c['X1']*u for c in sotto_]; Ns=[Bn]+[normali(q,c['F']) for q,c in zip(Ps[1:],sotto_)]; BP=np.concatenate(Ps); BN=np.concatenate(Ns); BP,BN=BP[ok],BN[ok]
            if sc and i>=T[0]:
                SP=sc[0].copy(); SN=normali(SP,sc[1])
                for x,sg in(('_l',1),('_r',-1)): k=N['names'].index('foot'+x); m=sg*sc[0][:,0]>0; Rk=rot[k](u).as_matrix(); SP[m]=(sc[0][m]-J0_[k])@Rk.T+(1-u)*J0_[k]+u*J1_[k]; SN[m]=SN[m]@Rk.T
                ax_=np.where((SP[:,0]>0)[:,None],J0_[N['names'].index('foot_l')]*(1-u)+u*J1_[N['names'].index('foot_l')],J0_[N['names'].index('foot_r')]*(1-u)+u*J1_[N['names'].index('foot_r')]); k=(((SP-ax_-[0,-.045,.03])*SN).sum(1)>.004)&(SP[:,1]>.0); SP,SN=SP[k],SN[k]
                BP=np.concatenate([BP,SP]); BN=np.concatenate([BN,SN])
            tr=cKDTree(BP)
        if mio:  # sotto il cavallo ogni gamba di stoffa sente solo la sua gamba: tra le cosce non si arriccia
            if i in(0,T[0]) or 0<u<1 or i==T[0]+T[1]+T[2] or tl is None: tl=[(k:=np.where(~al[z][:len(BP)] if len(al[z])>=len(BP) else np.r_[~al[z],np.full(len(BP)-len(al[z]),z==2) if su_ else np.sign(BP[len(al[z]):,0])==(1 if z==0 else -1)])[0],cKDTree(BP[k])) for z in range(len(al))]
            dd=np.zeros((n,4)); j=np.zeros((n,4),int); q_=~sot; 
            if q_.any(): dd[q_],j[q_]=tr.query(X[q_],k=4,workers=4)
            for z in range(len(al)): q_=sot&(gam==z); dd[q_],j_=tl[z][1].query(X[q_],k=4,workers=4); j[q_]=tl[z][0][j_]
        else: dd,j=tr.query(X,k=4,workers=4)
        ww=1/(dd+.002)**2; ww/=ww.sum(1,keepdims=True); Q=(BP[j]*ww[...,None]).sum(1); Nn=unit((BN[j]*ww[...,None]).sum(1)); H=np.full(n,S['off'])-asc
        if mio and su_ and man.any() and i%3==0:  # sotto l'ascella chiusa braccio e busto si toccano: lì la stoffa può schiacciarsi
            nb_=len(al[0]); Bp=BP[:nb_]; bra=al[2]|((pes('upperarm')>.75)); asc[:]=0; q=np.where(man)[0]; asc[q]=.016*np.clip(1.6-cKDTree(Bp[~(tut+cl>.35)]).query(X[q],workers=4)[0]/.014,0,1); q=np.where(~man)[0]; asc[q]=.016*np.clip(1.6-cKDTree(Bp[bra]).query(X[q],workers=4)[0]/.014,0,1); H=np.full(n,S['off'])-asc
        if capo=='blazer':  # spalline
            for x in'lr': k=N['names'].index('upperarm_'+x); H=H+(.013 if sex=='donna' else .011)*np.exp(-(((X-(J0_[k]*(1-u)+J1_[k]*u)-[0,.03,0])/[.05,.05,.07])**2).sum(1))
        gr=0. if i<T[0]*.85 else 9.8; passo(X,Ve,w,C,R,co,Q,Nn,H,.35 if i<T[0] else .55,gr*(.35 if mio and mio.get('tipo')=='gonna' else 1),dt,24 if capo=='gonna-lunga' else 14,.90 if i<T[0] else (.985 if i<tot-45 else .90 if mio and mio.get('tipo')=='gonna' else .95),2.5 if i<T[0] else 4.,quota if i>T[0]*.8 else libera)
        if i<(T[0]+T[1]+T[2] if not (mio and mio.get('tipo')=='gonna') else T[0]):  # sinistra e destra si muovono insieme: il capo non scivola su una spalla
            D_=X-V0; X=X+(.12*(D_[sp]*[-1,1,1]-D_)*(1-man[:,None]*bool(mio)))
        if mio and mio.get('tipo')=='gonna': pass
        elif mio and wb.any(): dy_=(V0[wb,1]-X[wb,1]).mean(); X[:,1]+=dy_*np.clip((V0[:,1]-mio['yc']+.35)/.35,0,1); Ve[wb,1]*=.5
        elif wb.any() and sex=='uomo': dy_=(V0[wb,1]-X[wb,1]-.03).mean(); X[wb,1]+=max(dy_,0); Ve[wb,1]=np.maximum(Ve[wb,1],0)  # la cintura tiene su i pantaloni
        if i==T[0]+T[1]-1: X0=X.copy()
        if (capo=='blazer' or su_) and i>=T[0]+T[1]-1:  # il collo della giacca resta sul collo: segue il corpo, non scivola di lato
            if i==T[0]+T[1]-1: P_=pose(0); cn=np.unique(mio['collo']); cn=cn[X[cn,1]>X[cn,1].max()-(.055 if capo=='blazer' else 1.)]; Xc=X[cn].copy(); Xc=(Xc+((lambda M:M[cKDTree(M).query(Xc)[1]])(Xc*[-1,1,1]) if capo=='blazer' else X[sp[cn]]*[-1,1,1]))/2; jc=cKDTree(P_[:len(P)]).query(Xc,k=16)[1]
            X[cn]+=.35*(Xc+(P[jc]-P_[jc]).mean(1)-X[cn])
        if log and (i%40==39 or i==tot-1): g=np.linalg.norm(X[se[:,0]]-X[se[:,1]],axis=1); l=np.linalg.norm(X[E[:,0]]-X[E[:,1]],axis=1)/L; print(i,'s',round(time.time()-t0,1),'cucitura mm',(g.max()*1000).round(1),'stiramento',np.percentile(l,[1,50,99]).round(2),'mm/s',(np.linalg.norm(Ve,axis=1).mean()*1000).round(1),'y',X[:,1].min().round(3),X[:,1].max().round(3),flush=True)
    if log: g=np.linalg.norm(X[se[:,0]]-X[se[:,1]],axis=1)*1000; print({(a,b):round(float(g[(nomi[se[:,0]]==a)&(nomi[se[:,1]]==b)].max()),1) for a,b in set(zip(nomi[se[:,0]].tolist(),nomi[se[:,1]].tolist()))}); l=np.linalg.norm(X[E[:,0]]-X[E[:,1]],axis=1)/L; print('stiramento cinta',np.percentile(l[wb[E].all(1)],[5,50,95]).round(2) if wb.any() else '')
    def salda(X): Y=np.zeros((glob.max()+1,3)); np.add.at(Y,glob,X); return Y/np.maximum(np.bincount(glob),1)[:,None]
    G=glob[F]; k=(G[:,0]!=G[:,1])&(G[:,1]!=G[:,2])&(G[:,2]!=G[:,0]); r=dict(X0=salda(X0),X1=salda(X),F=G[k],Fu=F[k],U=Ut,mio=mio,glob=glob,lab=D['lab'],nomi=D['nomi'],P0=pose(0),P1=pose(1),BF=BF)
    c=r['X1'][r['F']]; fn=np.cross(c[:,1]-c[:,0],c[:,2]-c[:,0]); m=c.mean(1); _,j=cKDTree(r['P1']).query(m); 
    if ((m-r['P1'][j])*fn).sum(1).mean()<0: r['F']=r['F'][:,::-1]; r['Fu']=r['Fu'][:,::-1]
    pickle.dump(r,open(W+f'{sex}_{capo}_fatto.pkl','wb')); return r
if __name__=='__main__': indossa(sys.argv[1],sys.argv[2],sys.argv[3:])
