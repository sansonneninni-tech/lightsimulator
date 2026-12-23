import numpy as np,sys
from scipy.spatial import cKDTree
W='/tmp/work/'; w=sys.argv[1]; r=lambda f,n=3:np.fromfile(f,np.float32).reshape(-1,n).astype(float)
A=r(W+'ada-0-pos.bin'); D=r(w+'-0-d.bin'); B=r(W+'bo-0-pos.bin'); ua,ub=r(W+'ada-0-uv.bin',2),r(W+'bo-0-uv.bin',2)
def warp(H,S,E,k=24):
  d,j=cKDTree(S).query(H,k=k); q=1/(d+.006)**2; q/=q.sum(1,keepdims=True); return H+(E[j]*q[...,None]).sum(1)
d,j=cKDTree(ua).query(ub); ok=d<.004; print('uv uguali',ok.mean(),'med',np.median(d))
hb=r(w+'-hb.bin'); print('capelli',hb.min(0),hb.max(0),'testa bo',B.max(0))
S=B[ok]; E=((A+D)[j]-B)[ok]
# prima una similitudine, poi il resto come campo morbido
t=S[:,1]>1.66; ca,cb=S[t].mean(0),(S+E)[t].mean(0); sc=np.linalg.norm((S+E)[t]-cb)/np.linalg.norm(S[t]-ca); g=lambda X:(X-ca)*sc+cb
warp(g(hb),g(S),S+E-g(S)).astype(np.float32).tofile(w+'-hb2.bin'); print('scala',sc)
warp(r(w+'-eb.bin'),A,D,8).astype(np.float32).tofile(w+'-eb2.bin')
