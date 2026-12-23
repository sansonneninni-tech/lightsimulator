# adatta il modello GNM al viso MetaHuman e ne salva le corrispondenze
import numpy as np, json, sys, time
from scipy.spatial import cKDTree
W='/tmp/work/'; d=np.load(W+'gnm_head.npz')
T=d['template_vertex_positions'].astype(np.float64); IB=d['vertex_identity_basis'].astype(np.float64); EB=d['expression_basis'].astype(np.float64)
G={n:d['vertex_groups'][i]>.5 for i,n in enumerate(d['vertex_group_names'])}; F=d['triangles']
ext=G['skin_exterior']
lm=[l.split() for l in open('/tmp/dl/alt/GNM/gnm/shape/data/landmarks/head_sparse_68.txt') if l.strip()]
L=[(np.array(l[::2],int),np.array(l[1::2],float)) for l in lm]
lmk=lambda V:np.array([w@V[i] for i,w in L])
name=sys.argv[1]; m=json.load(open(W+name+'-meta.json')); J=m['J']
pr=lambda k:np.fromfile(W+f'{name}-{k}-pos.bin',np.float32).reshape(-1,3).astype(np.float64)
P=pr(0); I=np.fromfile(W+name+'-0-idx.bin',np.uint32).reshape(-1,3)
def normals(V,F):
  n=np.zeros_like(V); f=np.cross(V[F[:,1]]-V[F[:,0]],V[F[:,2]]-V[F[:,0]])
  for k in range(3): np.add.at(n,F[:,k],f)
  return n/np.maximum(np.linalg.norm(n,axis=1,keepdims=True),1e-12)
ek=[i for i,n in enumerate(m['prims']) if 'eyeleft' in n.lower() or 'EyeL_' in n][0], [i for i,n in enumerate(m['prims']) if 'eyeright' in n.lower() or 'EyeR_' in n][0]
eL,eR=[(pr(k).min(0)+pr(k).max(0))/2 for k in ek]
g0=lmk(T); nose=P[P[:,2].argmax()]
src=np.array([T[G['left_eye']].mean(0),T[G['right_eye']].mean(0),T[ext][T[ext][:,2].argmax()]]); dst=np.array([eL,eR,nose])
def sim(a,b):
  ca,cb=a.mean(0),b.mean(0); U,S,Vt=np.linalg.svd((b-cb).T@(a-ca)); D=np.diag([1,1,np.sign(np.linalg.det(U@Vt))]); R=U@D@Vt; s=(S*np.diag(D)).sum()/((a-ca)**2).sum(); return s,R,cb-s*R@ca
s,R,t=sim(src,dst); print('scala',s)
nI=170; keepE=np.r_[0:20,100:120,200:240]
c=np.zeros(nI); e=np.zeros(len(keepE)); PN=normals(P,I); tree=cKDTree(np.c_[P,PN*.01])
idx=np.where(ext&(T[:,1]>.17))[0]; rng=np.random.default_rng(0); idx=rng.choice(idx,5000,replace=False)
for it in range(40):
  V=T+np.tensordot(c,IB[:nI],1)+np.tensordot(e,EB[keepE],1); N=normals(V,F)
  X=s*V[idx]@R.T+t; XN=N[idx]@R.T
  dd,j=tree.query(np.c_[X,XN*.01]); ok=(PN[j]*XN).sum(1)>.5; dist=np.linalg.norm(P[j]-X,axis=1); ok&=dist<max(.006,.03*.9**it)
  s2,R2,t2=sim(V[idx][ok],P[j][ok]); s,R,t=s2,R2,t2
  Y=((P[j][ok]-t)@R)/s; ii=idx[ok]; n=N[ii]
  w=np.r_[np.ones(len(ii))]
  # punto-piano piu un poco di punto-punto, con priore gaussiano
  B=np.concatenate([IB[:nI][:,ii],EB[keepE][:,ii]],0); r=Y-T[ii]
  A1=np.einsum('kvi,vi->vk',B,n); b1=(r*n).sum(1); A2=B.reshape(len(B),-1).T*.25; b2=r.reshape(-1)*.25
  eb=np.array([eL,eR]); eB=np.stack([np.concatenate([IB[:nI][:,G[g]].mean(1),EB[keepE][:,G[g]].mean(1)]) for g in('left_eye','right_eye')]); er=((eb-t)@R)/s-np.stack([T[G[g]].mean(0) for g in('left_eye','right_eye')])
  A3=np.transpose(eB,(0,2,1)).reshape(6,-1)*30; b3=er.reshape(-1)*30
  lam=np.r_[np.full(nI,.004**2*1.),np.full(len(keepE),.012**2)]*len(ii)/60*max(1,20*.8**it)
  AA=A1.T@A1+A2.T@A2+A3.T@A3+np.diag(lam); q=np.linalg.solve(AA,A1.T@b1+A2.T@b2+A3.T@b3); c,e=q[:nI],q[nI:]
  if it%8==7: print(it,ok.sum(),'mm',round(np.abs(A1@q-b1).mean()*s*1000,3),'|c|',round(np.abs(c).max(),2),'|e|',round(np.abs(e).max(),2))
V=T+np.tensordot(c,IB[:nI],1)+np.tensordot(e,EB[keepE],1)
np.savez(W+name+'-fit.npz',c=c,e=e,keepE=keepE,s=s,R=R,t=t,V=s*V@R.T+t)
