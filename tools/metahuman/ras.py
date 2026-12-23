import numpy as np
from numba import njit
@njit(cache=True)
def _r(P,F,N,H,W,img,zb):
    for f in range(len(F)):
        a,b,c=F[f]; x0=min(P[a,0],P[b,0],P[c,0]); x1=max(P[a,0],P[b,0],P[c,0]); y0=min(P[a,1],P[b,1],P[c,1]); y1=max(P[a,1],P[b,1],P[c,1]); d=(P[b,0]-P[a,0])*(P[c,1]-P[a,1])-(P[c,0]-P[a,0])*(P[b,1]-P[a,1])
        if abs(d)<1e-9: continue
        for y in range(max(0,int(y0)),min(H,int(y1)+2)):
            for x in range(max(0,int(x0)),min(W,int(x1)+2)):
                u=((x-P[a,0])*(P[c,1]-P[a,1])-(P[c,0]-P[a,0])*(y-P[a,1]))/d; v=((P[b,0]-P[a,0])*(y-P[a,1])-(x-P[a,0])*(P[b,1]-P[a,1]))/d
                if u<0 or v<0 or u+v>1: continue
                z=P[a,2]+u*(P[b,2]-P[a,2])+v*(P[c,2]-P[a,2])
                if z>zb[y,x]:
                    zb[y,x]=z; n=N[a]*(1-u-v)+N[b]*u+N[c]*v; l=np.sqrt((n**2).sum())+1e-9; n=n/l; k=max(0.,.45*n[0]+.6*n[1]+.66*n[2]); r=max(0.,-.8*n[0]+.2*n[1]+.3*n[2]); img[y,x]=40+170*k+45*r
def view(V,F,ang=0.,H=700,W=330,cy=None,h=2.0):
    n=np.zeros_like(V); fn=np.cross(V[F[:,1]]-V[F[:,0]],V[F[:,2]]-V[F[:,0]])
    for k in range(3): np.add.at(n,F[:,k],fn)
    n/=np.linalg.norm(n,axis=1,keepdims=True)+1e-12; c,s=np.cos(ang),np.sin(ang); M=np.array([[c,0,-s],[0,1,0],[s,0,c]]); X=V@M.T; N=n@M.T; cy=(V[:,1].max()+V[:,1].min())/2 if cy is None else cy; k=H/h; P=np.c_[W/2+X[:,0]*k,H/2-(X[:,1]-cy)*k,X[:,2]*k]; im=np.full((H,W),52.); zb=np.full((H,W),-1e9); _r(P,F.astype(np.int64),N,H,W,im,zb); return im.clip(0,255).astype(np.uint8)
def save(rows,p):
    from PIL import Image
    Image.fromarray(np.concatenate([np.concatenate(r,1) for r in rows],0)).save(p)
