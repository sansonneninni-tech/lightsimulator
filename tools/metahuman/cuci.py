# dal cartamodello ai pannelli 3D con le cuciture. uso: python cuci.py <sex> <capo> [lato cm]
import sys,types,pickle; sys.path.insert(0,'/tmp/dl/gc/g')
import numpy as np
_c=np.cross
def _x(a,b,**k):
    a,b=np.asarray(a),np.asarray(b); return a[...,0]*b[...,1]-a[...,1]*b[...,0] if a.shape[-1]==2 else _c(a,b,**k)
np.cross=_x
from pygarment.meshgen.boxmeshgen import BoxMesh
sex,capo=sys.argv[1:3]; res=float(sys.argv[3]) if len(sys.argv)>3 else 1.; W='/tmp/work/sarto/'
m=BoxMesh(W+f'{sex}_{capo}_specification.json',res); m.load(); V=[];F=[];U=[];lab=[];glob=[];off=0
for i,n in enumerate(m.panelNames):
    p=m.panels[n]; v2=np.asarray(p.panel_vertices,float)[:,:2]; f=np.asarray(p.panel_faces,int); v=np.asarray(p.rot_trans_panel(v2),float); V.append(v);U.append(v2);F.append(f+off);lab+= [i]*len(v)
    ns=p.n_stitches; glob+= [m.verts_loc_glob[(n,k)] if k<ns else p.glob_offset+k-ns for k in range(len(v))]; off+=len(v); print(n,len(v),v.min(0).round(1),v.max(0).round(1))
V,U,F,glob,lab=np.concatenate(V),np.concatenate(U),np.concatenate(F),np.array(glob),np.array(lab)
o=np.argsort(glob,kind='stable'); g=glob[o]; k=np.where(g[1:]==g[:-1])[0]; S=np.c_[o[k],o[k+1]]; print('vertici',len(V),'cuciture',len(S))
vl={k:np.isin(glob,np.asarray(v,int)) for k,v in (m.vertex_labels or {}).items()}
# verso delle facce: quello del modello finito
MF=np.sort(np.asarray(m.faces,int),1); key={tuple(a):tuple(b) for a,b in zip(MF.tolist(),np.asarray(m.faces,int).tolist())}; G=glob[F]; flip=0
for i,t in enumerate(G.tolist()):
    r=key.get(tuple(sorted(t)))
    if r and r not in ((t[0],t[1],t[2]),(t[1],t[2],t[0]),(t[2],t[0],t[1])): F[i]=F[i][::-1]; flip+=1
print('girate',flip); pickle.dump(dict(V=V,U=U,F=F,S=S,glob=glob,lab=lab,nomi=list(m.panelNames),vl=vl),open(W+f'{sex}_{capo}.pkl','wb'))
