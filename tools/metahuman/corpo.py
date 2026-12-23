# corpo da scansioni (MHR) messo in posa sulle ossa dei personaggi: si regolano pose e lunghezze, la pelle non si stira
import numpy as np, mhr, garments as G
from scipy.optimize import least_squares
SH=dict(donna={0:-1.35,1:.9,4:.5},uomo={0:-.95,1:-1.9})
PAIR=[('thigh','upleg',3),('calf','lowleg',2),('foot','foot',2),('ball','ball',1),('clavicle','clavicle',.5),('upperarm','uparm',3),('lowerarm','lowarm',2.5),('hand','wrist',3)]
SOLO=['root_ty','root_tz','root_rz','spine_bend0','spine_bend1','spine2_rz_flexible','spine3_rz_flexible','neck_bend','head_bend']
LR=['clavicle_rx','clavicle_ry','clavicle_rz','uparm_twist','uparm_ry','uparm_rz','elbow_bend','lowarm_twist','wrist_ry','wrist_rz','upleg_twist','upleg_ry','upleg_rz','knee_bend','lowleg_twist','foot_bend','foot_lean0']
SC=['scale_spine_length','scale_neck_length','scale_shoulder_width','scale_uparms','scale_lowarms','scale_hip_width','scale_hip_height','scale_hip_depth','scale_uplegs','scale_lowlegs','scale_ankle_height','scale_foot_length']
def expand(x):
    n1,n2=len(SOLO),len(LR); p=dict(zip(SOLO,x[:n1])); p.update({s+'_'+k:v for k,v in zip(LR,x[n1:n1+n2]) for s in 'lr'}); p.update(zip(SC,x[n1+n2:])); return p
J=mhr.JN.index
import json
STY=dict(donna=dict(scale_uplegs=.25,scale_lowlegs=.25,scale_shoulder_width=-.1,scale_neck_length=.2),uomo=dict(scale_uplegs=.2,scale_lowlegs=.2,scale_shoulder_width=.1,scale_neck_length=.25))
u=lambda v:v/np.linalg.norm(v,axis=-1,keepdims=True)
DIR=[('upperarm','lowerarm','uparm','lowarm'),('lowerarm','hand','lowarm','wrist')]
FREE=['clavicle_rx','clavicle_ry','clavicle_rz','uparm_ry','uparm_rz','elbow_bend','uparm_twist','upleg_ry','upleg_rz','knee_bend','upleg_twist','foot_bend']
def pose(sex,b):
    # le braccia seguono le direzioni delle ossa a riposo; le gambe scendono dritte sotto il bacino, appena aperte
    ta=[u(G.jp(b+'0',c+'_l')-G.jp(b+'0',a+'_l')) for a,c,_,_ in DIR]; leg=u(np.array([.055,-1,.0])); calf=u(np.array([.045,-1,-.055])); foot=u(np.array([.22,-.35,1]))
    pr=lambda x:{**STY[sex],**{s+'_'+k:v for k,v in zip(FREE,x) for s in 'lr'}}
    def f(x):
        T,_,_=mhr.fk(pr(x)); d=lambda a,c:u(T[J('l_'+c)]-T[J('l_'+a)]); t=d('foot','ball'); return np.r_[(d('uparm','lowarm')-ta[0])*3,(d('lowarm','wrist')-ta[1])*3,(d('upleg','lowleg')-leg)*4,(d('lowleg','foot')-calf)*4,(t[0]-foot[0])*2,x*np.array([.6,.5,.7,.02,.02,.02,.06,.01,.01,.01,.05,.12])]
    r=least_squares(f,np.zeros(len(FREE)),max_nfev=80); print(sex,'residuo',np.abs(f(r.x)[:12]).max().round(3),dict(zip(FREE,r.x.round(2)))); return pr(r.x)
def seat(V,H):
    # scala e posizione dalla calotta: il cranio della scansione coincide con quello del viso
    s=1.; t=np.zeros(3); top=V[:,1].max(); k=V[:,1]>top-.105; C=V[k]; from scipy.spatial import cKDTree; tr=cKDTree(H); c0=C.mean(0); hk=H[H[:,1]>H[:,1].max()-.105]; t=hk.mean(0)-c0
    for _ in range(40):
        X=(C-c0)*s+c0+t; d,j=tr.query(X); g=d<np.quantile(d,.85); a,bb=C[g]-C[g].mean(0),H[j][g]-H[j][g].mean(0); s=np.clip((a*bb).sum()/(a*a).sum(),.85,1.2); t=H[j][g].mean(0)-((C[g].mean(0)-c0)*s+c0)
    print('scala',round(float(s),3),'scarto mm',(d[g].mean()*1000).round(1)); return lambda P:(P-c0)*s+c0+t
def build(sex,b,coef=None,H=None):
    p=pose(sex,b); V,T=mhr.mesh(coef or SH[sex],p); H=np.fromfile(G.W+f'{b}-fin-pos.bin',np.float32).reshape(-1,3).astype(float) if H is None else H; m=seat(V,H); return m(V),m(T),H
if __name__=='__main__':
    import ras; rows=[]
    for sex,b in (('donna','ada'),('uomo','bruce')):
        V,T,H=build(sex,b); HI=np.fromfile(G.W+f'{b}-0-idx.bin',np.uint32).reshape(-1,3).astype(int)
        print('corpo',V.min(0).round(3),V.max(0).round(3),'viso',H[:,1].max().round(3),'collo',T[J('c_neck')].round(3),G.jp(b,'neck_01').round(3),'spalla',T[J('l_uparm')].round(3),G.jp(b,'upperarm_l').round(3))
        k=dict(H=620,W=370,h=2.05,cy=(V[:,1].max()+V[:,1].min())/2); A=np.concatenate([V,H]); AF=np.concatenate([mhr.F,HI+len(V)]); rows.append([ras.view(V,mhr.F,0,**k),ras.view(V,mhr.F,1.57,**k),ras.view(V,mhr.F,3.14,**k),ras.view(A,AF,0,**k),ras.view(A,AF,1.57,**k)])
    ras.save(rows,'/tmp/s/v.png')
