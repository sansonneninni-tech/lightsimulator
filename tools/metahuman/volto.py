# volto di partenza: la maglia MetaHuman prende per intero la forma di un volto GNM (niente resti della persona
# originale, solo la grana fine di palpebre, labbra e orecchie) e in basso si appoggia al busto della scansione.
# uso: python3 volto.py <donna|uomo>  scrive <base>-fin-pos.bin e <w>-k-d/n.bin per figura.mjs
import numpy as np,json,sys
from scipy.spatial import cKDTree
from scipy.sparse import coo_matrix
import gnmv
W='/tmp/work/'; CFG=dict(donna=dict(b='ada',w='d7',g=0,seed=None,amt=0,fem=.9,det=1.),uomo=dict(b='bruce',w='u7',g=1,seed=None,amt=0,fem=.35,det=.45))
rd=lambda f:np.fromfile(W+f,np.float32).reshape(-1,3).astype(float)
def vn(P,F):
    n=np.zeros_like(P); f=np.cross(P[F[:,1]]-P[F[:,0]],P[F[:,2]]-P[F[:,0]])
    for k in range(3): np.add.at(n,F[:,k],f)
    return n/np.maximum(np.linalg.norm(n,axis=1,keepdims=True),1e-12)
class Volto:
    def __init__(s,sex):
        c=s.c=CFG[sex]; b=c['b']; s.sex=sex; P=s.P0=rd(b+'-0-pos.bin'); s.I=np.fromfile(W+b+'-0-idx.bin',np.uint32).reshape(-1,3).astype(int)
        _,f,w=np.unique(np.round(P,6),axis=0,return_index=True,return_inverse=True); s.wid=w.ravel(); s.U=P[f]; s.F=s.wid[s.I]; n=len(s.U)
        E=np.concatenate([s.F[:,[0,1]],s.F[:,[1,2]],s.F[:,[2,0]]]); A=coo_matrix((np.ones(len(E)*2),(np.r_[E[:,0],E[:,1]],np.r_[E[:,1],E[:,0]])),(n,n)).tocsr(); A.data[:]=1; s.A=A; s.deg=np.maximum(np.asarray(A.sum(1)),1)
        s.meta=json.load(open(W+b+'-meta.json')); s.f=np.load(W+b+'-fit.npz'); s.sk=np.where(gnmv.G['skin'])[0]
        # scarto fra la maglia e il GNM adattato: la parte larga si toglie, resta la grana
        V=s.f['V']; N=vn(V,gnmv.F); UN=vn(s.U,s.F); ex=np.where(gnmv.G['skin_exterior'])[0]; d,j=cKDTree(np.c_[V[ex],N[ex]*.012]).query(np.c_[s.U,UN*.012]); j=ex[j]; h=((V[j]-s.U)*N[j]).sum(1); ok=(np.linalg.norm(V[j]-s.U,axis=1)<.02)
        D=N[j]*np.where(ok,h,0)[:,None]; s.off=s.sm(D,14); s.detail=-(D-s.off)
        dd,s.j=cKDTree(V[s.sk]).query(s.U,k=8); w=1/(dd+.0008)**2; s.w=w/w.sum(1,keepdims=True)
    def sm(s,D,k):
        for _ in range(k): D=.5*D+.5*(s.A@D)/s.deg
        return D
    def gnm(s,c):  # vertici GNM nello spazio del personaggio
        return float(s.f['s'])*(gnmv.T+np.tensordot(c,gnmv.IB,1))@s.f['R'].T+s.f['t']
    def target(s,seed=None,amt=None,fem=None,e=2):
        g=s.c['g']; Z0=np.random.default_rng(0).normal(size=(300,int(gnmv.q['latent_dim'])))*.8; M=[gnmv.dec(k,e,Z0).mean(0) for k in(0,1)]; seed=s.c['seed'] if seed is None else seed; amt=s.c['amt'] if amt is None else amt; fem=s.c['fem'] if fem is None else fem
        c=M[g]+fem*(M[g]-M[1-g]); return c+(amt*(gnmv.dec(g,e,np.random.default_rng(seed).normal(size=(1,Z0.shape[1])))[0]-M[g]) if seed is not None else 0)
    def shape(s,c):
        V=s.gnm(c); s.VT=V; D=V-s.f['V']; G=gnmv.G; mv=(D[s.sk][s.j]*s.w[...,None]).sum(1); mv=s.sm(mv,8)
        X=s.U+s.off+mv+(s.c['det']-1)*s.sm(s.detail,1)*s.face(); s.eyes={k:(s.f['V'][G[k]].mean(0),V[G[k]].mean(0)) for k in('left_eye','right_eye')}; s.mid=D[G['teeth']].mean(0); return X
    def face(s):  # dove si può spianare la grana: non su palpebre, labbra, orecchie, narici
        J=s.meta['J']; L=lambda n:np.array(J['FACIAL_'+n][:3]); o=np.ones(len(s.U)); U=s.U
        for n,r in (('L_EyelidUpperA1',.017),('R_EyelidUpperA1',.017),('C_LipUpper2',.018),('L_LipCorner1',.012),('R_LipCorner1',.012)): o*=1-np.exp(-(np.linalg.norm(U-L(n),axis=1)/r)**4)
        y=L('L_EyelidUpperA1')[1]; ear=(np.abs(U[:,0])>np.abs(U[(U[:,1]>y+.03)&(U[:,1]<y+.05)][:,0]).max()-.004)&(np.abs(U[:,1]-y+.01)<.055); return s.sm((o*(1-ear*1.))[:,None],3)
FORMA=dict(donna=(2.,1.15),uomo=(3.,.6))   # quanto asciutto, quanto marcato il genere
def scrivi(sex):
    # la forma nasce sempre sulla maglia di Ada (la più pulita); le teste MetaHuman hanno le stesse coordinate di texture
    import snello,corpo,mhr
    A=Volto('donna'); A.c['g']=g=0 if sex=='donna' else 1; ln,fe=FORMA[sex]; X=A.shape(A.target(None,0,fe)+ln*snello.lean(g))
    if sex=='uomo':  # palpebre un filo meno aperte e ciglia piatte non servono: solo la bocca più sottile
        pass
    b=CFG[sex]['b']; P0=rd(b+'-0-pos.bin'); I=np.fromfile(W+b+'-0-idx.bin',np.uint32).reshape(-1,3).astype(int); fa=A.f; fb=np.load(W+b+'-fit.npz'); sa,sb=float(fa['s']),float(fb['s'])
    T=(lambda Q:Q) if b=='ada' else (lambda Q:((Q-fa['t'])@fa['R']/sa)@fb['R'].T*sb+fb['t'])
    uv=lambda n:np.fromfile(W+n+'-0-uv.bin',np.float32).reshape(-1,2); P=T(X[A.wid]) if b=='ada' else T(X[A.wid])[cKDTree(uv('ada')).query(uv(b))[1]]
    _,f,w=np.unique(np.round(P0,6),axis=0,return_index=True,return_inverse=True); w=w.ravel(); F=w[I]; n=len(f); Y=np.zeros((n,3)); np.add.at(Y,w,P); Y/=np.bincount(w)[:,None]
    E=np.concatenate([F[:,[0,1]],F[:,[1,2]],F[:,[2,0]]]); M=coo_matrix((np.ones(len(E)*2),(np.r_[E[:,0],E[:,1]],np.r_[E[:,1],E[:,0]])),(n,n)).tocsr(); M.data[:]=1; dg=np.maximum(np.asarray(M.sum(1)),1)
    # busto e base del collo sul corpo della scansione, con la suola a terra
    dy=np.array([0,-corpo.build(sex,b,H=Y)[0][:,1].min(),0]); json.dump(float(dy[1]),open(W+f'alza-{sex}.json','w')); Y=Y+dy; T0=T; T=lambda Q:T0(Q)+dy
    BV,BJ,_=corpo.build(sex,b,H=Y); BN=vn(BV,mhr.F); J=json.load(open(W+b+'-meta.json'))['J']; mid=np.abs(Y[:,0])<.012; front=Y[mid&(Y[:,2]>Y[:,2].max()-.06)]; chin=T(X[np.argmin(np.linalg.norm(A.U-np.array(A.meta['J']['FACIAL_C_Chin'][:3]),axis=1))][None])[0]
    top=chin[1]-.03; k=np.clip((top-Y[:,1])/.075,0,1); k=(k*k*(3-2*k))[:,None]
    for r in range(4):
        d,j=cKDTree(BV).query(Y,k=6); ww=1/(d+.002)**2; ww/=ww.sum(1,keepdims=True); h=(((BV[j]-Y[:,None])*BN[j]).sum(2)*ww).sum(1); nn=(BN[j]*ww[...,None]).sum(1); D=nn*h[:,None]*k
        for _ in range(3): D=.5*D+.5*(M@D)/dg
        Y=Y+D
    N0,N1=vn(P0[f],F),vn(Y,F); d0=Y[w]-P0; out=CFG[sex]['w']; d0.astype(np.float32).tofile(f'{W}{out}-0-d.bin'); (N1-N0)[w].astype(np.float32).tofile(f'{W}{out}-0-n.bin'); Y[w].astype(np.float32).tofile(W+b+'-fin-pos.bin')
    m=json.load(open(W+b+'-meta.json')); am=A.meta
    ball=lambda q:(q.min(0)+q.max(0))/2
    for i,nm in enumerate(m['prims']):
        if i==0: continue
        q=rd(f'{b}-{i}-pos.bin'); nl=nm.lower(); D=np.zeros_like(q)+dy
        for tag,gk in (('eyeleft','left_eye'),('eyel_','left_eye'),('eyeright','right_eye'),('eyer_','right_eye')):
            if tag in nl:
                ia=[x for x,z in enumerate(am['prims']) if ('eyeleft' if 'left' in gk else 'eyeright') in z.lower()][0]; qa=rd(f'ada-{ia}-pos.bin'); ca=ball(qa); ra=np.ptp(qa,axis=0).max(); c1=T((ca+A.eyes[gk][1]-A.eyes[gk][0])[None])[0]; rr=ra*(1 if b=='ada' else sb/sa)/np.ptp(q,axis=0).max(); D=(q-ball(q))*rr+c1-q; print(sex,nm,'occhio',c1.round(4),'scala',round(rr,3)); break
        else:
            if 'teeth' in nl:
                qa=rd('ada-1-pos.bin'); c1=T((ball(qa)+A.mid)[None])[0]; rr=np.ptp(qa,axis=0)[0]*(1 if b=='ada' else sb/sa)/np.ptp(q,axis=0)[0]; D=(q-ball(q))*rr+c1-q
        D.astype(np.float32).tofile(f'{W}{out}-{i}-d.bin'); np.zeros_like(q).astype(np.float32).tofile(f'{W}{out}-{i}-n.bin')
    return Y,F,BV,BJ
if __name__=='__main__':
    import ras,mhr; rows=[]
    for sex in sys.argv[1:] or CFG:
        Y,F,BV,BJ=scrivi(sex); a=np.concatenate([BV[:0],Y]); t=Y[:,1].max(); k=dict(H=460,W=400)
        body=BV.copy(); hi=mhr.F[(BV[mhr.F][...,1].max(1)<t-.27)]
        VV=np.concatenate([BV,Y]); FF=np.concatenate([hi,F+len(BV)]); rows.append([ras.view(VV,FF,x,h=.5,cy=t-.22,**k) for x in(0,.75,1.57,3.14)]+[ras.view(VV,FF,x,h=2.05,cy=t-.97,**k) for x in(0,1.57)])
    ras.save(rows,'/tmp/s/v.png')
