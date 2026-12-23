# nuova identita: spostamenti GNM (campionati per genere ed etnia) portati sulla maglia MetaHuman
import numpy as np, json, sys
from scipy.spatial import cKDTree
W='/tmp/work/'; name,gen,eth,seed,out=sys.argv[1],int(sys.argv[2]),int(sys.argv[3]),int(sys.argv[4]),sys.argv[5]
amt=float(sys.argv[6]) if len(sys.argv)>6 else 1.
d=np.load(W+'gnm_head.npz'); IB=d['vertex_identity_basis']; G={n:d['vertex_groups'][i]>.5 for i,n in enumerate(d['vertex_group_names'])}
f=np.load(W+name+'-fit.npz'); m=json.load(open(W+name+'-meta.json')); s,R=float(f['s']),f['R']; V=f['V']
q=np.load('/tmp/dl/alt/GNM/gnm/shape/data/semantic_sampler/identity_decoder_model.npz')
z=np.random.default_rng(seed).normal(size=int(q['latent_dim'])); lab=np.zeros(int(q['condition_dim'])); lab[gen]=1; lab[2+eth]=1
x=np.r_[z*.8,lab].astype(np.float32)
for i,a in enumerate(q['activations']):
  x=x@q[f'kernel_{i}']+q[f'bias_{i}']
  if (a.decode() if isinstance(a,bytes) else str(a))=='relu': x=np.maximum(x,0)
def dec(G_,E_,Z):
  L=np.zeros((len(Z),int(q['condition_dim']))); L[:,G_]=1; L[:,2+E_]=1; X=np.concatenate([Z*.8,L],1).astype(np.float32)
  for i,a in enumerate(q['activations']):
    X=X@q[f'kernel_{i}']+q[f'bias_{i}']
    if (a.decode() if isinstance(a,bytes) else str(a))=='relu': X=np.maximum(X,0)
  return X[:,:170]
Z=np.random.default_rng(0).normal(size=(400,int(q['latent_dim']))); me=dec(gen,eth,Z).mean(0); mo=dec(1-gen,eth,Z).mean(0); allm=np.mean([dec(gen,e,Z).mean(0) for e in range(4)],0)
fem=float(sys.argv[7]) if len(sys.argv)>7 else 0; et=float(sys.argv[8]) if len(sys.argv)>8 else 0
c=np.zeros(170); c[:]=f['c']; tgt=me+.75*(x[:170]-me)+fem*(me-mo)+et*(me-allm)
D=s*np.tensordot((tgt-c)*amt,IB[:170],1)@R.T   # spostamento di ogni vertice GNM
sk=np.where(G['skin'])[0]; tr=cKDTree(V[sk])
le=D[G['left_eye']].mean(0); re=D[G['right_eye']].mean(0); mid=D[np.linalg.norm(V-V[G['teeth']].mean(0),axis=1)<.03].mean(0)
P0=np.fromfile(W+name+'-0-pos.bin',np.float32).reshape(-1,3).astype(float); I=np.fromfile(W+name+'-0-idx.bin',np.uint32).reshape(-1,3)
_,wid=np.unique(np.round(P0,6),axis=0,return_inverse=True); wid=wid.ravel(); nw=wid.max()+1
def nrm(P):
  n=np.zeros((nw,3)); fn=np.cross(P[I[:,1]]-P[I[:,0]],P[I[:,2]]-P[I[:,0]])
  for k in range(3): np.add.at(n,wid[I[:,k]],fn)
  n/=np.maximum(np.linalg.norm(n,axis=1,keepdims=True),1e-12); return n[wid]
dd,j=tr.query(P0,k=8); w=1/(dd+.0008)**2; w/=w.sum(1,keepdims=True); D0=(D[sk][j]*w[...,None]).sum(1)
from scipy.sparse import coo_matrix
E=np.concatenate([I[:,[0,1]],I[:,[1,2]],I[:,[2,0]]]); E=wid[E]; A=coo_matrix((np.ones(len(E)*2),(np.r_[E[:,0],E[:,1]],np.r_[E[:,1],E[:,0]])),(nw,nw)).tocsr(); A.data[:]=1; deg=np.asarray(A.sum(1)); 
DW=np.zeros((nw,3)); cnt=np.bincount(wid,minlength=nw)[:,None]; np.add.at(DW,wid,D0); DW/=cnt
for _ in range(12): DW=.5*DW+.5*(A@DW)/np.maximum(deg,1)
D0=DW[wid]
# collo: verso il busto lo spostamento si spegne, cosi il bordo combacia col corpo
chin=m['J']['FACIAL_C_Chin'][1]-.02; y=P0[:,1]; lo=chin-.07; k=np.clip((y-lo)/(chin-.0-lo),0,1); k=k*k*(3-2*k); D0*=k[:,None]
P1=P0+D0; dn=nrm(P1)-nrm(P0); o={'0':(D0,dn)}; ts=cKDTree(P0)
np.savez(W+'deb.npz',P1=P1,I=I)
for k,n in enumerate(m['prims']):
  if k==0: continue
  P=np.fromfile(W+f'{name}-{k}-pos.bin',np.float32).reshape(-1,3).astype(float); nl=n.lower()
  if 'eyeleft' in nl or 'eyel_' in nl: q2=np.tile(le,(len(P),1))
  elif 'eyeright' in nl or 'eyer_' in nl: q2=np.tile(re,(len(P),1))
  elif 'teeth' in nl: q2=np.tile(mid,(len(P),1))
  else:
    a,b=ts.query(P,k=6); w=1/(a+1e-4)**2; w/=w.sum(1,keepdims=True); q2=(D0[b]*w[...,None]).sum(1)
  o[str(k)]=(q2,np.zeros_like(P))
for k,(a,b) in o.items(): a.astype(np.float32).tofile(f'{out}-{k}-d.bin'); b.astype(np.float32).tofile(f'{out}-{k}-n.bin')
# capelli e sopracciglia: campo degli spostamenti sul cuoio capelluto
np.c_[P0,D0].astype(np.float32).tofile(out+'-field.bin'); f1=(P0[:,2]>.05)&(P0[:,1]>1.38); print(out,'chin',chin,'lo',lo,'viso mm medio',np.linalg.norm(D0[f1],axis=1).mean()*1000,'max',np.linalg.norm(D0[f1],axis=1).max()*1000)
