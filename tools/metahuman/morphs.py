# trasformazioni del viso: un file con le posizioni a riposo e uno spostamento per ogni cursore dell'app.
# Genere ed etnia vengono dal modello GNM, i tratti singoli da spinte morbide attorno ai punti del viso.
# uso: python3 morphs.py <base ada|bo> <prefisso forma> <uomo|donna>
import numpy as np,json,sys,gzip
from scipy.spatial import cKDTree
from scipy.sparse import coo_matrix
W='/tmp/work/'; base,w,sex=sys.argv[1:4]; gen=1 if sex=='uomo' else 0
P0=np.fromfile(W+f'{base}-0-pos.bin',np.float32).reshape(-1,3).astype(float); P=P0+np.fromfile(w+'-0-d.bin',np.float32).reshape(-1,3); I=np.fromfile(W+f'{base}-0-idx.bin',np.uint32).reshape(-1,3)
_,first,wid=np.unique(np.round(P0,6),axis=0,return_index=True,return_inverse=True); wid=wid.ravel(); U=P[first]; U0=P0[first]; F=wid[I]; nw=len(U)
N=np.zeros((nw,3)); fn=np.cross(U[F[:,1]]-U[F[:,0]],U[F[:,2]]-U[F[:,0]])
for k in range(3): np.add.at(N,F[:,k],fn)
N/=np.maximum(np.linalg.norm(N,axis=1,keepdims=True),1e-12)
E=np.concatenate([F[:,[0,1]],F[:,[1,2]],F[:,[2,0]]]); A=coo_matrix((np.ones(len(E)*2),(np.r_[E[:,0],E[:,1]],np.r_[E[:,1],E[:,0]])),(nw,nw)).tocsr(); A.data[:]=1; deg=np.maximum(np.asarray(A.sum(1)),1)
J=json.load(open(W+base+'-meta.json'))['J']; tj=cKDTree(U0); L=lambda n:U[tj.query(J['FACIAL_'+n][:3] if 'FACIAL_'+n in J else 0)[1]].copy()
chin=J['FACIAL_C_Chin'][1]-.02; k=np.clip((U0[:,1]-chin+.07)/.07,0,1); K=(k*k*(3-2*k))[:,None]
# --- GNM
d=np.load(W+'gnm_head.npz'); IB=d['vertex_identity_basis'][:170]; G={n:d['vertex_groups'][i]>.5 for i,n in enumerate(d['vertex_group_names'])}; f=np.load(W+base+'-fit.npz'); s,R,V=float(f['s']),f['R'],f['V']
q=np.load('/tmp/dl/alt/GNM/gnm/shape/data/semantic_sampler/identity_decoder_model.npz')
def dec(g,e,Z):
  Lb=np.zeros((len(Z),int(q['condition_dim']))); Lb[:,g]=1; Lb[:,2+e]=1; X=np.concatenate([Z*.8,Lb],1).astype(np.float32)
  for i,a in enumerate(q['activations']):
    X=X@q[f'kernel_{i}']+q[f'bias_{i}']
    if (a.decode() if isinstance(a,bytes) else str(a))=='relu': X=np.maximum(X,0)
  return X[:,:170]
Z=np.random.default_rng(0).normal(size=(400,int(q['latent_dim']))); M=[[dec(g,e,Z).mean(0) for e in range(4)] for g in range(2)]
sk=np.where(G['skin'])[0]; dd,jj=cKDTree(V[sk]).query(U0,k=8); ww=1/(dd+.0008)**2; ww/=ww.sum(1,keepdims=True)
def gnm(c):
  D=s*np.tensordot(c,IB,1)@R.T; D=(D[sk][jj]*ww[...,None]).sum(1)
  for _ in range(12): D=.5*D+.5*(A@D)/deg
  return D*K
o={}
o['sesso']=gnm((M[1-gen][2]-M[gen][2])*2.0)          # verso l'altro genere
o['africa']=gnm((M[gen][3]-M[gen][2])*2.1); o['asia']=gnm((M[gen][1]-M[gen][2])*2.1); o['medio']=gnm((M[gen][0]-M[gen][2])*2.1)
for i in range(6): # persone diverse
  z=np.random.default_rng(100+i).normal(size=(1,int(q['latent_dim']))); c=dec(gen,2,z)[0]-M[gen][2]; o[f'v{i+1}']=gnm(c*1.3)
# --- tratti
def g(c,r,sym=True):
  c=np.asarray(c,float); r=np.asarray(r,float)*np.ones(3); a=np.exp(-.5*(((U-c)/r)**2).sum(1))
  if sym and abs(c[0])>.004: a=np.maximum(a,np.exp(-.5*(((U-c*[-1,1,1])/r)**2).sum(1)))
  return a[:,None]
X=np.array([1,0,0.]); Y=np.array([0,1.,0]); Zz=np.array([0,0,1.]); sx=np.tanh(U[:,:1]/.004); m=1e-3
eyeC=(L('L_EyeCornerOuter1')+L('L_EyelidUpperA1'))/2; eyeC=np.array([abs(eyeC[0]),eyeC[1],eyeC[2]]); tip=U[np.where(np.abs(U[:,0])<.004,U[:,2],-9).argmax()]; mo=(L('C_LipUpper2')+L('C_LipLower2'))/2; mo[0]=0; co=L('L_LipCorner1'); co[0]=abs(co[0]); ch=L('C_Chin2'); ch[0]=0; br=(L('C_Forehead3')); br[0]=0; ck=L('L_CheekOuter1'); ck[0]=abs(ck[0]); jw=L('L_12IPV_Jawline5'); jw[0]=abs(jw[0]); top=U[:,1].max()
print('punti: occhio',eyeC.round(3),'naso',tip.round(3),'bocca',mo.round(3),'angolo',co.round(3),'mento',ch.round(3),'mascella',jw.round(3))
brow=np.array([.034,eyeC[1]+.021,eyeC[2]+.006]); nb=(tip+br)/2; nb[2]=max(nb[2],tip[2]-.012); al=np.array([.017,tip[1]-.004,tip[2]-.016])
hd=K*1.0
o['testa']=U*[1,0,0]*.075*hd
o['guanceTesta']=N*4.5*m*g([.045,mo[1]+.012,ck[2]-.02],[.022,.026,.03])*K
o['fronte']=Y*8*m*np.clip((U[:,1:2]-brow[1])/(top-brow[1]),0,1)**1.0
o['occhi']=(U-np.c_[np.sign(U[:,0])*eyeC[0],np.full(nw,eyeC[1]),np.full(nw,eyeC[2])])*[.14,.20,0]*g(eyeC,[.014,.010,.022])*1.2
o['occhiDist']=sx*X*2.4*m*g(eyeC,[.017,.014,.03])
o['occhiAng']=Y*((np.abs(U[:,:1])-eyeC[0])/.016)*2.4*m*g(eyeC,[.018,.012,.022])
o['sopracciglia']=(Y*4.2*m)*g(brow,[.02,.008,.02])
o['sopraccigliaAng']=Y*((np.abs(U[:,:1])-brow[0])/.02)*3.6*m*g(brow,[.022,.009,.02])
o['naso']=U*[1,0,0]*.26*np.maximum(g(tip-[0,.002,.01],[.02,.011,.016],0),.8*g(nb,[.014,.018,.014],0))
o['nasoLung']=(-Y*4.2+Zz*.8)*m*g(tip-[0,.001,.006],[.017,.012,.016],0)
o['nasoPunta']=(U-tip)*[.34,.24,.10]*g(tip,[.010,.009,.012],0)
o['nasoGobba']=Zz*3.4*m*g(nb+[0,.002,0],[.0075,.011,.02],0)
o['narici']=sx*X*2.8*m*g(al,[.008,.007,.011])
o['bocca']=sx*X*4.2*m*g(co,[.011,.011,.02])
lu,ll=L('C_LipUpper1'),L('C_LipLower1')
o['labbroSup']=(Zz*1.9+Y*1.7)*m*g([0,lu[1]+.001,lu[2]],[.016,.0042,.014],0)
o['labbroInf']=(Zz*2.0-Y*1.8)*m*g([0,ll[1]-.001,ll[2]],[.016,.0048,.014],0)
o['angoliBocca']=(Y*3.2)*m*g(co,[.009,.009,.015])
o['mento']=Zz*6*m*g(ch,[.020,.016,.026],0)
o['mentoLargo']=sx*X*4.5*m*g([.018,ch[1],ch[2]-.012],[.013,.015,.024])*K
o['mascella']=(sx*X*5.2-Y*1.6)*m*g(jw,[.02,.02,.026])*K
o['fossetta']=-Zz*2.1*m*g(ch+[0,.001,0],[.0032,.0055,.012],0)
o['zigomi']=(N*3.4+Y*1.2)*m*g(ck,[.014,.011,.02])
o['guance']=N*4.6*m*g([.036,mo[1]+.018,ck[2]],[.013,.015,.022])
ear=(np.abs(U[:,:1])>np.percentile(np.abs(U[U[:,1]>eyeC[1]-.03][:,0]),99.0)*.86)*1.; xh=np.abs(U[(U[:,1]>eyeC[1]+.035)&(U[:,1]<eyeC[1]+.05)][:,0]).max()+.0015; cx=np.array([.076,eyeC[1]-.008,0]); er=np.where((np.abs(U[:,0])>xh)&(np.abs(U[:,1]-cx[1])<.045)&(U[:,2]<eyeC[2]-.045))[0]; cz=U[er][:,2].mean() if len(er) else 0; ew=np.clip((np.abs(U[:,:1])-xh)/.007,0,1)*(np.abs(U[:,1:2]-cx[1])<.05)*np.clip((eyeC[2]-.035-U[:,2:3])/.01,0,1)
for _ in range(4): ew=.5*ew+.5*(A@ew)/deg
o['orecchie']=(U-np.c_[np.sign(U[:,0])*xh,np.full(nw,cx[1]),np.full(nw,cz)])*.2*ew
o['orecchieAp']=(sx*X*7+0*Y)*m*ew*np.clip((cz+.008-U[:,2:3])/.02,0,1.4)
# uomo: il viso di partenza e segnato; da giovane le pieghe si spianano e tornano con il cursore dell'eta
fold=np.zeros((nw,3))
if sex=='uomo':
  S_=U.copy()
  for it in range(60): S_=.5*S_+.5*(A@S_)/deg; S_+=0
  mk=np.clip(g([.030,mo[1]+.012,mo[2]-.01],[.013,.020,.03])+g([0,brow[1]+.028,brow[2]],[.05,.013,.03],0)+g([.034,eyeC[1]-.018,eyeC[2]],[.018,.0065,.03])+g([.048,mo[1]-.012,mo[2]-.04],[.016,.022,.035])+g([0,brow[1]+.004,brow[2]+.004],[.009,.011,.02],0),0,1)*(1-np.clip(1.6*g(co*[0,1,1],[.02,.010,.02],0),0,1))*(1-g(al,[.007,.008,.012]))
  fold=(N*((U-S_)*N).sum(1,keepdims=True))*mk
  fold*=np.minimum(1,.0018/np.maximum(np.linalg.norm(fold,axis=1,keepdims=True),1e-9))
  for _ in range(2): fold=.5*fold+.5*(A@fold)/deg
  U_old=U.copy()
# eta: la pelle scende su guance e mandibola, palpebre e labbra si svuotano, naso e orecchie crescono
o['eta']=(-Y*3.4+sx*X*1.3)*m*g([.040,mo[1]-.012,mo[2]-.028],[.016,.018,.022])*K+(-Y*2.0-N*1.6)*m*g([.036,mo[1]+.022,ck[2]],[.013,.012,.02])-N*1.5*m*g([.038,brow[1]-.006,eyeC[2]],[.014,.006,.02])-Y*1.3*m*g([.040,eyeC[1]+.006,eyeC[2]],[.010,.006,.015])+N*1.5*m*g([.031,eyeC[1]-.013,eyeC[2]+.008],[.012,.004,.012])+.55*o['nasoLung']-.75*o['labbroSup']-.6*o['labbroInf']+.6*o['orecchie']-.35*o['angoliBocca']+N*1.4*m*g([.024,mo[1]+.016,mo[2]-.008],[.005,.012,.014])
if sex=='uomo': o['eta']=.55*o['eta']+fold*1.25; o['piega']=-fold*.85+np.c_[0,0,0]*1.
names=list(o); D=np.stack([o[n] for n in names]); 
for i,n in enumerate(names): print(n,round(np.linalg.norm(D[i],axis=1).max()*1000,1),end=' ')
lo,hi=U.min(0),U.max(0); qp=np.round((U-lo)/(hi-lo)*65535).astype('<u2'); sc=np.abs(D).reshape(len(names),-1).max(1); qd=np.round(D/sc[:,None,None]*127*256/257).astype('<i2') if 0 else np.round(D/sc[:,None,None]*32767).astype('<i2')
qd=(qd//16)*16  # 12 bit bastano (centesimi di millimetro) e il file si comprime molto meglio
H=json.dumps(dict(n=nw,lo=lo.tolist(),hi=hi.tolist(),names=names,scale=sc.tolist(),eye=eyeC.tolist(),mouth=mo.tolist())).encode(); H+=b' '*((-len(H)-4)%4)
raw=np.uint32(len(H)).tobytes()+H+qp.T.tobytes()+(b'\0'*((-qp.nbytes)%4))+np.transpose(qd,(0,2,1)).tobytes()
z=gzip.compress(raw,9); open(f'{W}out/{sex}.viso','wb').write(z); print('\nfile',len(raw)/1e6,len(z)/1e6)
np.savez(W+f'out/{sex}-morfi.npz',U=U,F=F,D=D,names=names)
