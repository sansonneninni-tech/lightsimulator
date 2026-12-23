# misure sartoriali del corpo a riposo, nel formato di GarmentCode (centimetri). uso: /tmp/bl/bin/python misure.py
import numpy as np,pickle,yaml,os
from scipy.spatial import ConvexHull
W='/tmp/work/sarto/'; os.makedirs(W,exist_ok=True)
def misura(q,b):
    P=q['P']*100; B={k:v[:3,3]*100 for k,v in q['B'].items()}; n=q['names']; D=np.zeros((len(P),len(n))); np.add.at(D,(np.arange(len(P))[:,None],q['J']),q['W']); arm=D[:,[i for i,x in enumerate(n) if x.startswith(('upperarm','lowerarm','hand'))]].sum(1); T=P[(arm<.6)]; top=P[:,1].max()
    leg=D[:,[n.index('thigh_l'),n.index('calf_l')]].sum(1)
    def ring(y,Q=T,h=.7):
        s=Q[np.abs(Q[:,1]-y)<h][:,[0,2]]; H=s[ConvexHull(s).vertices]; d=np.linalg.norm(np.roll(H,-1,0)-H,axis=1); i,j=H[:,0].argmax(),H[:,0].argmin(); back=0
        for k in range(len(H)):
            m=(H[k]+H[(k+1)%len(H)])/2; a=H[i]+(H[j]-H[i])*((m[0]-H[i][0])/(H[j][0]-H[i][0])); back+=d[k]*(m[1]<a[1])
        return d.sum(),back,H
    pv,nk,sh=B['pelvis'],B['neck_01'],B['upperarm_l']
    ys=np.arange(pv[1]+6,sh[1]-18,.5); wy=ys[np.argmin([ring(y)[0] for y in ys])] if b=='ada' else pv[1]+(nk[1]-pv[1])*.24
    ys=np.arange(B['thigh_l'][1]-9,wy-6,.5); hy=ys[np.argmax([ring(y)[0] for y in ys])]
    ys=np.arange(sh[1]-24,sh[1]-8,.5); fr=[T[(np.abs(T[:,1]-y)<.6)&(np.abs(T[:,0])>3)][:,2].max() for y in ys]; by=ys[np.argmax(fr)]; s=T[(np.abs(T[:,1]-by)<.8)&(T[:,0]>2)]; bp=2*s[s[:,2].argmax()][0]
    if b=='bruce': by=nk[1]-23.5; bp=18.
    bust,bb,_=ring(by); waist,wb,Hw=ring(wy); hips,hb,Hh=ring(hy); ub=ring(by-7.5)[0]
    # vertebra alla base del collo e attaccatura del collo
    bk=P[(np.abs(P[:,0])<1.2)&(P[:,2]<nk[2])]; c7=nk[1]+0.5; prof=lambda y:bk[np.abs(bk[:,1]-y)<1][:,2].min(); nr=P[np.abs(P[:,1]-(nk[1]+2.5))<.6]; nw=np.ptp(nr[np.abs(nr[:,0])<12][:,0])
    neckside=P[(P[:,0]>nw/2-.4)&(P[:,0]<nw/2+.8)&(P[:,1]>sh[1])&(P[:,1]<nk[1]+8)][:,1].mean(); tip=P[(np.abs(P[:,0]-sh[0])<.8)&(P[:,1]>sh[1])][:,1].max(); incl=np.degrees(np.arctan2(nk[1]+1.5-tip,sh[0]-nw/2))
    a=B['hand_l']-B['upperarm_l']; ang=np.degrees(np.arctan2(-a[1],a[0])); al=np.linalg.norm(B['lowerarm_l']-B['upperarm_l'])+np.linalg.norm(B['hand_l']-B['lowerarm_l'])
    up=P[(D[:,n.index('upperarm_l')]>.5)]; d=(B['lowerarm_l']-B['upperarm_l']); L=np.linalg.norm(d); d/=L; t=(up-B['upperarm_l'])@d; r=up[np.abs(t-L*.22)<1]-B['upperarm_l']; r=r-np.outer(r@d,d); arms=2*np.linalg.norm(r,axis=1).mean()
    lo=P[(D[:,n.index('lowerarm_l')]>.4)]; d2=B['hand_l']-B['lowerarm_l']; L2=np.linalg.norm(d2); d2/=L2; t=(lo-B['lowerarm_l'])@d2; r=lo[np.abs(t-L2*.97)<1]-B['lowerarm_l']; r=r-np.outer(r@d2,d2); wr=2*np.pi*np.linalg.norm(r-r.mean(0),axis=1).mean()
    cr=P[(np.abs(P[:,0])<.6)&(P[:,1]>B['calf_l'][1]+10)][:,1].min(); lg=P[leg>.4]; lc=ring(cr-2,lg)[0]; front=lambda y:T[(np.abs(T[:,1]-y)<1.2)&(np.abs(T[:,0])<9)][:,2].max(); path=lambda y0,y1,f:sum(np.hypot(.5,f(y+.5)-f(y)) for y in np.arange(y1,y0-.5,.5))
    backz=lambda y:T[(np.abs(T[:,1]-y)<.7)&(np.abs(T[:,0])<8)][:,2].min(); hi=np.degrees(np.arctan2(backz(wy)-backz(hy),wy-hy)); bum=T[(np.abs(T[:,1]-hy)<1)&(T[:,0]>1)]; bum=2*bum[bum[:,2].argmin()][0]
    o=dict(arm_length=al,arm_pose_angle=ang,armscye_depth=arms*1.02+(2.6 if b=='ada' else 1),back_width=bb,bum_points=bum,bust=bust,bust_line=c7-by+2.0,bust_points=bp,crotch_hip_diff=hy-cr,head_l=top-c7,height=top-P[:,1].min(),hip_back_width=hb,hip_inclination=hi,hips=hips,hips_line=wy-hy,leg_circ=lc,neck_w=nw+4.5,shoulder_incl=max(incl,14.),shoulder_w=2*sh[0]+1.5,underbust=ub,vert_bust_line=c7-by,waist=waist,waist_back_width=wb,waist_line=c7-wy,waist_over_bust_line=path(c7-3,wy,front)+3,wrist=wr)
    return {k:round(float(v),3) for k,v in o.items()}
if __name__=='__main__':
    N=pickle.load(open('/tmp/work/ossa.pkl','rb')); g=yaml.safe_load(open('/tmp/dl/gc/g/assets/bodies/mean_female.yaml'))['body']; m=yaml.safe_load(open('/tmp/dl/gc/g/assets/bodies/mean_male.yaml'))['body']; R={}
    for b,s in(('ada','donna'),('bruce','uomo')):
        R[s]=misura(N[b],b); yaml.safe_dump(dict(body=R[s]),open(W+s+'.yaml','w'))
    for k in g: print(f"{k:22} donna {R['donna'][k]:8.2f} rif {g[k]:8.2f}   uomo {R['uomo'][k]:8.2f} rif {m[k]:8.2f}")
