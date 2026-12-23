# scheletro e pelle nuovi: le ossa MetaHuman si spostano dentro il corpo della scansione (MHR), non il contrario.
# uso: python3 ossa.py  (dopo volto.py, prima di garments.py e figura.mjs)
import numpy as np,json,pickle
import garments as G,corpo,mhr
W=G.W; u=lambda v:v/np.linalg.norm(v)
def rot(a,b):  # rotazione minima fra due direzioni
    a,b=u(a),u(b); v=np.cross(a,b); c=a@b; K=np.array([[0,-v[2],v[1]],[v[2],0,-v[0]],[-v[1],v[0],0]]); return np.eye(3)+K+K@K/(1+c)
def M4(R,t): return np.block([[R,np.asarray(t)[:,None]],[np.zeros((1,3)),np.ones((1,1))]])
def simil(a,b):
    ca,cb=a.mean(0),b.mean(0); U,S,Vt=np.linalg.svd((b-cb).T@(a-ca)); D=np.diag([1,1,np.sign(np.linalg.det(U@Vt))]); R=U@D@Vt; s=(S*np.diag(D)).sum()/((a-ca)**2).sum(); return s,R,cb-s*R@ca
def name(n):
    x='_'+n[0] if n[:2] in('l_','r_') else ''; k=n[2:] if n[1]=='_' else n
    for p,q in (('upleg','thigh'),('lowleg','calf'),('ball','ball'),('foot','foot'),('talo','foot'),('subt','foot'),('trans','foot'),('clavicle','clavicle'),('uparm','upperarm'),('lowarm','lowerarm'),('wrist_twist','lowerarm')):
        if k.startswith(p) and x: return q+x
    if x and not k.startswith('eye'): return 'hand'+x
    return {'body_world':'pelvis','root':'pelvis','spine0':'spine_01','spine1':'spine_02','spine2':'spine_03','spine3':'spine_05','neck':'neck_01','neck_twist1_proc':'neck_01','neck_twist0_proc':'neck_01'}.get(k,'head')
def fai(sex,b):
    old=G.RIG[b+'0']['B']; V,T,_=corpo.build(sex,b); J=lambda n:T[mhr.JN.index(n)]; o=lambda n:old[n][:3,3]
    B={}; D={}; put=lambda n,R,t:B.__setitem__(n,M4(R@old[n][:3,:3],t))
    s0=(J('l_upleg')[1]-J('l_foot')[1])/(o('thigh_l')[1]-o('foot_l')[1]); th=(J('l_upleg')+J('r_upleg'))/2; pv=th+(o('pelvis')-(o('thigh_l')+o('thigh_r'))/2); I3=np.eye(3)
    ch=np.array([J(n) for n in('root','c_spine0','c_spine1','c_spine2','c_spine3','c_neck')]); al=json.load(open(W+f'alza-{sex}.json')); nk=o('neck_01')+np.array([0,al,0]); f=lambda y:(y-o('pelvis')[1])/(o('neck_01')[1]-o('pelvis')[1])
    for n in('neck_01','neck_02','head'): B[n]=old[n].copy(); B[n][1,3]+=al
    put('pelvis',I3,pv)
    for i in range(1,6):
        n=f'spine_0{i}'; t=f(o(n)[1]); y=pv[1]+t*(nk[1]-pv[1]); z=np.interp(y,ch[:,1],ch[:,2]); w=min(1,3*min(t,1-t)); put(n,I3,[0,y,z*w+(1-w)*(pv[2]*(1-t)+nk[2]*t)])
    ydir={}; bo=G.RIG['bo']['B']; BP=G.BO['P']; hf={}
    for x in 'lr':
        X='_'+x; q=lambda n:J(x+'_'+n)
        for n,m in (('clavicle','clavicle'),('upperarm','uparm'),('lowerarm','lowarm'),('thigh','upleg'),('calf','lowleg')): ydir[n+X]=q(m)
        # piede di Bo, girato e ingrandito come quello della scansione, con la suola a terra
        sg=1 if x=='l' else -1; ft=V[(V[:,0]*sg>0)&(V[:,1]<V[:,1].min()+.07)]; bf=BP[(BP[:,0]*sg>0)&(BP[:,1]<BP[:,1].min()+.07)]; d=q('ball')-q('foot'); e=bo['ball'+X][:3,3]-bo['foot'+X][:3,3]; yaw=np.arctan2(d[0],d[2])-np.arctan2(e[0],e[2]); R=np.array([[np.cos(yaw),0,np.sin(yaw)],[0,1,0],[-np.sin(yaw),0,np.cos(yaw)]]); L=lambda Q,a:np.ptp(Q@np.array([np.sin(a),0,np.cos(a)])); s=L(ft,np.arctan2(d[0],d[2]))/L(bf,np.arctan2(e[0],e[2]))
        p=bo['foot'+X][:3,3]; t=np.array([ft[:,0].mean(),0,ft[:,2].mean()])-s*R@np.array([bf[:,0].mean(),0,bf[:,2].mean()]); t[1]=V[:,1].min()-s*BP[:,1].min(); hf[X]=(s,R,t); ydir['foot'+X]=s*R@p+t; ydir['ball'+X]=s*R@bo['ball'+X][:3,3]+t; print(sex,x,'piede scala',round(s,3),'caviglia',ydir['foot'+X].round(3),'scansione',q('foot').round(3))
        nm=[('hand','wrist'),('index_01','index1'),('middle_01','middle1'),('ring_01','ring1'),('pinky_01','pinky1'),('index_02','index2'),('middle_02','middle2'),('ring_02','ring2')]; s,R,t=simil(np.array([o(a+X) for a,_ in nm]),np.array([q(c) for _,c in nm])); t=q('wrist')-s*R@o('hand'+X); ydir['hand'+X]=q('wrist'); D['hand'+X]=(s,R,t); print('mano scala',round(s,3))
        for n in old:
            if n.endswith(X) and n.split('_')[0] in('hand','thumb','index','middle','ring','pinky'): put(n,R,s*R@o(n)+t)
        for a,c in (('clavicle','upperarm'),('upperarm','lowerarm'),('lowerarm','hand'),('thigh','calf'),('calf','foot'),('foot','ball')):
            put(a+X,rot(o(c+X)-o(a+X),ydir[c+X]-ydir[a+X]),ydir[a+X])
        put('ball'+X,rot(o('ball'+X)-o('foot'+X),ydir['ball'+X]-ydir['foot'+X]),ydir['ball'+X])
    nm=[name(n) for n in mhr.JN]; un=sorted(set(nm)); mp=np.array([un.index(n) for n in nm]); K=np.asarray(mhr.L['skin_indices']).astype(int); Wt=np.asarray(mhr.L['skin_weights']).astype(float); A=np.zeros((len(V),len(un)))
    for k in range(K.shape[1]): np.add.at(A,(np.arange(len(V)),mp[K[:,k]]),Wt[:,k])
    JJ=np.argsort(-A,1)[:,:4]; WW=np.take_along_axis(A,JJ,1); WW/=WW.sum(1,keepdims=True)
    # per figura.mjs: ossa nuove e trasformazione delle mani (colonne come in three/gltf)
    hand={}
    for X in('_l','_r'): s,R,t=D['hand'+X]; hand[X]=M4(s*R,t).T.ravel().tolist()
    fore={X:(B['lowerarm'+X]@np.linalg.inv(old['lowerarm'+X])).T.ravel().tolist() for X in('_l','_r')}
    json.dump(dict(bones={n:m.T.ravel().tolist() for n,m in B.items()},hand=hand,fore=fore),open(W+f'ossa-{sex}.json','w'))
    return dict(B=B,P=V,I=np.asarray(mhr.F).astype(int),J=JJ,W=WW,names=un,hand=D,foot=hf)
if __name__=='__main__':
    pickle.dump({b:fai(sex,b) for sex,b in (('donna','ada'),('uomo','bruce'))},open(W+'ossa.pkl','wb'))
