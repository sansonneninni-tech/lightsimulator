# acconciature a carte: strisce curve con sopra la foto delle ciocche, come nei videogiochi. Qui le pettinature
# professionali MetaHuman si spostano sulla testa nuova. uso: python3 carte.py <donna|uomo> <bo|bruce|ada> <maglia> <stile>
import numpy as np,json,sys,gzip
from scipy.spatial import cKDTree
W='/tmp/work/'; rd=lambda f,k=3:np.fromfile(W+f,np.float32).reshape(-1,k).astype(float); unit=lambda v:v/np.maximum(np.linalg.norm(v,axis=-1,keepdims=True),1e-9)
BASE=dict(donna='ada',uomo='bruce')
def campo(src,sex,K=80,e=.010):  # dalla testa di origine a quella nuova: stesse coordinate di texture, spostamento morbido
    b=BASE[sex]; A=rd(f'{src}-0-pos.bin'); B=rd(b+'-fin-pos.bin'); d,j=cKDTree(rd(b+'-0-uv.bin',2)).query(rd(src+'-0-uv.bin',2)); ok=(d<.002)&(A[:,1]>A[:,1].max()-.27); A,D=A[ok],(B[j]-A)[ok]; t=cKDTree(A)
    def f(P): dd,k=t.query(P,k=K); q=1/(dd+e)**3; q/=q.sum(1,keepdims=True); return P+(D[k]*q[...,None]).sum(1)
    return f
def isole(I,n):
    from scipy.sparse import coo_matrix; from scipy.sparse.csgraph import connected_components
    return connected_components(coo_matrix((np.ones(len(I)*2),(np.r_[I[:,0],I[:,1]],np.r_[I[:,1],I[:,2]])),(n,n)),directed=False)[1]
def testa(sex):
    b=BASE[sex]; P=rd(b+'-fin-pos.bin'); F=np.fromfile(W+b+'-0-idx.bin',np.uint32).reshape(-1,3).astype(int); _,f,w=np.unique(np.round(P,6),axis=0,return_index=True,return_inverse=True); w=w.ravel(); U=P[f]; F=w[F]; n=np.zeros_like(U); c=np.cross(U[F[:,1]]-U[F[:,0]],U[F[:,2]]-U[F[:,0]])
    for k in range(3): np.add.at(n,F[:,k],c)
    return U,unit(n)
def salva(sex,nome,P,N,U,I,C,atlante):
    lo,hi=P.min(0),P.max(0); H=json.dumps(dict(n=len(P),t=len(I),lo=lo.tolist(),hi=hi.tolist(),tex=atlante)).encode(); H+=b' '*((-len(H)-4)%4)
    raw=np.uint32(len(H)).tobytes()+H+np.asarray(I,np.uint32).tobytes()+np.round((P-lo)/(hi-lo)*65535).astype(np.uint16).T.tobytes()+np.round(np.clip(U,0,1)*65535).astype(np.uint16).T.tobytes()+np.round(unit(N)*127).astype(np.int8).T.tobytes()+np.clip(C*160,0,255).astype(np.uint8).tobytes()
    z=gzip.compress(raw,7,mtime=0); open(f'{W}out/{sex}-{nome}.carte','wb').write(z); print(sex,nome,'vertici',len(P),'triangoli',len(I),'KB',len(z)//1024)
def pro(sex,src,maglia,nome,atlante):
    r=lambda e,k,t=np.float32:np.fromfile(f'{W}carte/{src}-{maglia}.{e}',t).reshape(-1,k); P=r('p',3).astype(float); N=r('n',3).astype(float); U=r('u',2).astype(float); I=r('i',3,np.uint32).astype(int); P=campo(src,sex)(P)
    T,TN=testa(sex); d,j=cKDTree(T).query(P); h=((P-T[j])*TN[j]).sum(1); P+=TN[j]*np.maximum(.0012-h,0)[:,None]*(d<.03)[:,None]
    c=isole(I,len(P)); rng=np.random.default_rng(3); s=rng.uniform(.82,1.15,c.max()+1)[c]; prof=np.clip(h/.018,0,1); cen=T[T[:,1]>T[:,1].max()-.10].mean(0); O=unit(unit(P-cen)*.75+TN[j]*.4); salva(sex,nome,P,O,U,I,s*(.5+.5*prof),atlante)
def ciglia(sex,src,atlante):  # ciglia professionali, appoggiate al bordo delle palpebre nuove
    P=rd(f'{src}-6-pos.bin'); U=rd(f'{src}-6-uv.bin',2); I=np.fromfile(f'{W}{src}-6-idx.bin',np.uint32).reshape(-1,3).astype(int); A=rd(f'{src}-0-pos.bin'); d,_=cKDTree(A).query(P); c=isole(I,len(P)); f=campo(src,sex,10,.0012)
    # ogni striscia si sposta rigida, con lo spostamento della sua radice
    R=P.copy(); n=c.max()+1; far=cKDTree(P[d<.0012]); dd,j=far.query(P); base=P[d<.0012][j]; Q=(P-base)*(1. if sex=='donna' else .55)+f(base); T,TN=testa(sex)
    if sex=='uomo':  # nell'uomo le ciglia di sotto quasi non si vedono
        lat=(P[:,0]>0).astype(int); my=np.array([P[lat==k][:,1].mean() for k in(0,1)]); ry=np.zeros(n); np.add.at(ry,c,base[:,1]-my[lat]); q=ry[c][I[:,0]]>0; I=I[q]
    salva(sex,'ciglia',Q,np.tile([0,.6,.8],(len(P),1)),U,I,np.full(len(P),.8),atlante)
def sopracciglia(sex,src,maglia,nome,atlante):
    r=lambda e,k,t=np.float32:np.fromfile(f'{W}carte/{src}-{maglia}.{e}',t).reshape(-1,k); P=r('p',3).astype(float); U=r('u',2).astype(float); I=r('i',3,np.uint32).astype(int); P=campo(src,sex,24,.003)(P); T,TN=testa(sex); d,j=cKDTree(T).query(P,k=4); w=1/(d+.001)**2; w/=w.sum(1,keepdims=True); m=unit((TN[j]*w[...,None]).sum(1)); q=(T[j]*w[...,None]).sum(1); h=((P-q)*m).sum(1); P[:,1]+=.0035*(src!='ada')*(sex=='donna'); P+=m*(np.clip(h,.0003,.0022)-h)[:,None]
    c=isole(I,len(P)); s=np.random.default_rng(2).uniform(.75,1.2,c.max()+1)[c]; salva(sex,nome,P,m,U,I,s,atlante)
def atlante(src,nome,lato,k):  # foto delle ciocche: grigio per ciocca e opacità
    from PIL import Image
    im=Image.open('/home/user/lightsimulator/public/_mh/'+src).convert('RGB'); r,g,_=im.split(); f=lambda c:np.asarray(c.resize((lato,lato),Image.BOX) if c.width>lato else c.resize((lato,lato),Image.BICUBIC)).astype(float)
    o=np.clip(150+(f(g)-128)*.45,0,255).astype(np.uint8); Image.merge('RGBA',[Image.fromarray(o)]*3+[Image.fromarray(np.clip(f(r)*k,0,255).astype(np.uint8))]).save(f'{W}out/capelli-{nome}.webp',quality=82,exact=True,method=4)
if __name__=='__main__':
    if sys.argv[1]!='occhi': pro(*sys.argv[1:6])
    else:
        atlante('tex-ada/Eyelashes_L_SlightCurl_Coverage.png','ciglia-d',1024,1.3); atlante('tex-bo/T_Eyelashes_S_Sparse_Coverage.png','ciglia-u',1024,1.5); atlante('tex-ada/Eyebrows_M_Thin_CardsAtlas_Attribute.png','sop-sottili',512,1.2); atlante('tex-bo/Eyebrows_M_Wide_CardsAtlas_Attribute.png','sop-larghe',2048,1.8); atlante('tex-bruce/Eyebrows_M_FlatThick_CardsAtlas_Attribute.png','sop-folte',2048,1.8)
        ciglia('donna','ada','ciglia-d'); ciglia('uomo','bruce','ciglia-u')
        for sex in('donna','uomo'):
            sopracciglia(sex,'ada','eyebrows_m_thin','sop-sottili','sop-sottili'); sopracciglia(sex,'bo','eyebrows_m_wide','sop-larghe','sop-larghe'); sopracciglia(sex,'bruce','eyebrows_m_flatthick','sop-folte','sop-folte')
