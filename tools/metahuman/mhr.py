# MHR (Meta, Apache 2.0): corpo umano parametrico ricavato da scansioni, valutato con numpy
import numpy as np
D='/tmp/dl/mhr/a/'; R=dict(np.load(D+'rig.npz')); _l=np.load(D+'lod1.npz'); L={k:_l[k] for k in('base_shape','shape_vectors','faces','skin_indices','skin_weights','texcoords','texcoord_faces')}
JN=[str(x) for x in R['joint_names']]; PN=[str(x) for x in R['parameter_names']]; PT=R['parameter_transform'].astype(float); F=L['faces'].astype(int)
def qm(a,b):
    x1,y1,z1,w1=np.moveaxis(a,-1,0); x2,y2,z2,w2=np.moveaxis(b,-1,0); return np.stack((w1*x2+x1*w2+y1*z2-z1*y2,w1*y2-x1*z2+y1*w2+z1*x2,w1*z2+x1*y2-y1*x2+z1*w2,w1*w2-x1*x2-y1*y2-z1*z2),-1)
def rv(q,v): a=q[...,:3]; c=np.cross(a,v); return v+2*(q[...,3:]*c+np.cross(a,c))
def eq(e):
    r,p,y=np.moveaxis(e,-1,0); cy,sy,cp,sp,cr,sr=np.cos(y/2),np.sin(y/2),np.cos(p/2),np.sin(p/2),np.cos(r/2),np.sin(r/2); return np.stack((sr*cp*cy-cr*sp*sy,cr*sp*cy+sr*cp*sy,cr*cp*sy-sr*sp*cy,cr*cp*cy+sr*sp*sy),-1)
def fk(par):
    v=np.zeros(PT.shape[1]); 
    for k,x in par.items(): v[PN.index(k)]=x
    jp=(PT@v).reshape(-1,7); t=jp[:,:3]+R['joint_offsets']; q=qm(R['joint_prerotations'].astype(float),eq(jp[:,3:6])); s=2.**jp[:,6:]; T,Q,S=t.copy(),q/np.linalg.norm(q,axis=1,keepdims=True),s.copy(); pa=R['joint_parents']; done=set()
    for i in range(len(pa)):
        p=pa[i]
        if p>=0: assert p<i; T[i]=T[p]+S[p]*rv(Q[p],T[i]); Q[i]=qm(Q[p],Q[i]); S[i]=S[p]*S[i]
    return T,Q,S
def mesh(coef=None,par=None):
    # coef {indice: valore}; torna vertici (metri) e giunti
    V=L['base_shape'].astype(float).copy()
    for i,x in (coef or {}).items(): V+=x*L['shape_vectors'][i]
    T,Q,S=fk(par or {}); ib=R['inverse_bind_pose'].astype(float); it,iq,is_=ib[:,:3],ib[:,3:7],ib[:,7:]; iq=iq/np.linalg.norm(iq,axis=1,keepdims=True); jt=T+S*rv(Q,it); jq=qm(Q,iq); js=S*is_
    out=np.zeros_like(V); I,W=L['skin_indices'],L['skin_weights']
    for k in range(I.shape[1]): j=I[:,k]; out+=W[:,k:k+1]*(jt[j]+js[j]*rv(jq[j],V))
    return out/100,T/100
