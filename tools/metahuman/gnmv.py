import numpy as np,ras
W='/tmp/work/'; d=np.load(W+'gnm_head.npz'); IB=d['vertex_identity_basis'][:170]; T=d['template_vertex_positions'].astype(float); F=d['triangles'].astype(int); G={n:d['vertex_groups'][i]>.5 for i,n in enumerate(d['vertex_group_names'])}
q=np.load('/tmp/dl/alt/GNM/gnm/shape/data/semantic_sampler/identity_decoder_model.npz')
def dec(g,e,Z):
  L=np.zeros((len(Z),int(q['condition_dim']))); L[:,g]=1; L[:,2+e]=1; X=np.concatenate([Z,L],1).astype(np.float32)
  for i,a in enumerate(q['activations']):
    X=X@q[f'kernel_{i}']+q[f'bias_{i}']
    if (a.decode() if isinstance(a,bytes) else str(a))=='relu': X=np.maximum(X,0)
  return X[:,:170]
if __name__=='__main__':
  Z=np.random.default_rng(3).normal(size=(6,int(q['latent_dim']))); rows=[]; k=dict(H=400,W=300,h=.34)
  for g in (0,1):
    for ang in (0,1.2):
      row=[]
      for c in [dec(g,2,Z*0).mean(0)]+list(dec(g,2,Z*.8)): V=T+np.tensordot(c,IB,1); V=V-V[G['skin_exterior']].mean(0)*[1,0,1]; row.append(ras.view(V,F,ang,cy=V[:,1].max()-.14,**k))
      rows.append(row)
  ras.save(rows,'/tmp/s/v.png')
