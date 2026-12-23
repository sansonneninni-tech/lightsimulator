# capelli lunghi a carte: strisce posate a strati sulla testa (dalla nuca alla riga), che scendono pettinate e si
# appoggiano su collo, spalle e vestiti. Attaccatura e foto delle ciocche vengono dalle acconciature professionali.
# uso: python3 stendi.py <donna|uomo> <stile...>
import numpy as np,sys
from scipy.spatial import cKDTree
from carte import *
STILI=dict(
 lunghi=dict(len=.40,part=.018),
 caschetto=dict(len=.21,part=.022,taglio=-.085,turn=.6),
 medi=dict(len=.29,part=-.02,taglio=-.15,wave=.35),
 mossi=dict(len=.37,part=.02,wave=1.,vol=1.5),
)
PIENE=[(0.,.08),(.09,.17),(.17,.25),(.26,.34),(.59,.67)]; RADE=[(.34,.41),(.51,.59),(.42,.50),(.68,.76),(.93,1.)]
def radici(sex):  # punti del cuoio capelluto dove le acconciature professionali hanno capelli
    import os
    if os.path.exists(W+f'radici-{sex}.bin'): return rd(f'radici-{sex}.bin')  # già calcolati: i capelli originali non stanno nel repository
    P=np.fromfile(W+'carte/bo-hair_s_sidesweptfringe.p',np.float32).reshape(-1,3).astype(float); I=np.fromfile(W+'carte/bo-hair_s_sidesweptfringe.i',np.uint32).reshape(-1,3).astype(int); U=np.fromfile(W+'carte/bo-hair_s_sidesweptfringe.u',np.float32).reshape(-1,2); c=isole(I,len(P)); n=c.max()+1
    v=np.full(n,9.); np.minimum.at(v,c,U[:,1]); r=np.zeros((n,3)); m=U[:,1]<v[c]+.004; np.add.at(r,c[m],P[m]); r/=np.maximum(np.bincount(c[m],minlength=n),1)[:,None]; return campo('bo',sex)(r)
def fai(sex,nome):
    o=STILI[nome]; rng=np.random.default_rng(5); T,TN=testa(sex); cr=dict(donna='d7',uomo='u7')[sex]; CP=rd(cr+'-cp.bin'); CN=rd(cr+'-cn.bin'); R=radici(sex); ht=cKDTree(T); d,j=ht.query(R); R=R[d<.02]; j=j[d<.02]; R=T[j]
    ey=json.load(open(W+f'{BASE[sex]}-meta.json'))['J']; top=T[:,1].max(); eye=top-.118; cz=T[T[:,1]>top-.09][:,2].mean(); cen=np.array([0,top-.095,cz])
    # radici distribuite in modo regolare, fitte lungo riga e attaccatura
    sc=np.where(cKDTree(R).query(T)[0]<.007)[0]; F=T[sc]; 
    def sparse(n):
        a=rng.permutation(len(F)); q=F[a[:1]]; dist=np.linalg.norm(F-q[0],axis=1); out=[a[0]]
        for _ in range(n-1): k=int(np.argmax(dist*rng.uniform(.9,1.1,len(F)))); out.append(k); dist=np.minimum(dist,np.linalg.norm(F-F[k],axis=1))
        return np.array(out)
    part=o['part']; Ps=[];Ns=[];Us=[];Is=[];Cs=[];off=0; allP=np.r_[T,CP]; allN=np.r_[TN,CN]; tr=cKDTree(allP); isT=np.arange(len(allP))<len(T)
    front=T[:,2].max(); ear=np.abs(T[(T[:,1]<eye+.0)&(T[:,1]>eye-.05)][:,0]).max(); vol=o.get('vol',1.)
    for strato,(n,alt,strip,wid,dens) in enumerate(((420,.0035,PIENE,.024,.62),(420,.0075,PIENE,.022,.82),(400,.0115,PIENE,.019,1.),(230,.0140,RADE,.017,1.08),(90,.0175,RADE,.015,1.12))):
        k=sparse(n); lin=np.where((np.abs(F[:,0]-part)<(.004 if strato<3 else .007))&(F[:,2]>cz-.045)&(F[:,1]>eye+.05))[0]; k=np.r_[k,rng.choice(lin,(70,70,60,40,0)[strato])]; n=len(k); X=F[k]+np.c_[rng.uniform(-.002,.002,n),np.zeros(n),rng.uniform(-.002,.002,n)]; N0=TN[sc][k]; dx=X[:,0]-part*np.clip(( X[:,2]-cz)/.04+1,0,1); dietro=np.clip((cz-.035-X[:,2])/.03,0,1); lato=np.where(dx>0,1.,-1.)*(1-dietro)+np.clip(X[:,0]/.05,-1,1)*dietro; sopra=X[:,1]>top-.05; ST=26; L=o['len']*rng.uniform(.93,1.03,n)*(1-.0*strato); ds=(L/ST)[:,None]; alt=alt*vol*rng.uniform(.85,1.15,n); fr=np.clip((X[:,2]-cz)/(front-cz),-1,1); ph=rng.random(n)*6.28; cl=np.round(X@np.array([31.,17,23])); ph=ph*.25+cl*1.7
        cur=X-N0*.0015; Q=None; NN=[N0]; riga=np.exp(-(dx/.010)**2)*(1-dietro); d=unit(N0*(.75-.5*riga)[:,None]+np.c_[lato*.9,np.zeros(n),-.3*np.ones(n)]); cur=X-np.c_[lato*.0055*riga,np.zeros(n),np.zeros(n)]-N0*.001; Q=[cur.copy()]
        for s in range(ST):
            dist,j=tr.query(cur,k=6); w=1/(dist+.004)**2; w/=w.sum(1,keepdims=True); m=unit((allN[j]*w[...,None]).sum(1)); q=(allP[j]*w[...,None]).sum(1); h=((cur-q)*m).sum(1)
            piatto=np.clip((m[:,1]-.25)/.5,0,1)[:,None]*(cur[:,1:2]>eye)  # sopra la testa: via dalla riga
            want=np.array([0,-1.,0])+piatto*(np.c_[lato*1.7,np.zeros(n),-.55-.75*np.clip(fr,0,1)])
            # davanti al viso le ciocche passano di lato e tornano verso la guancia
            f=(cur[:,2]>cz+.035)&(cur[:,1]<eye+.055)&(cur[:,1]>eye-.13)&(np.abs(cur[:,0])<ear*.90); want[f]+=np.c_[lato*2.2,np.zeros(n),-1.6*np.ones(n)][f]
            want=want-m*(.38*np.clip((h-alt)/.012,0,1))[:,None]*np.clip((eye+.03-cur[:,1:2])/.05,0,1); giu=np.interp(cur[:,1],[eye-.27,eye-.20,eye-.14,eye-.09],[0,.35,.8,0]); want[:,0]-=giu*np.sign(cur[:,0])*np.clip((np.abs(cur[:,0])-np.where(cur[:,2]>cz,.085,.055))/.03,0,2.2)*.8
            if o.get('turn'): u=np.clip((s/ST-.6)/.4,0,1); want+=-m*o['turn']*u
            near=np.clip(1-(h-alt)/.03,0,1)[:,None]; want=want-m*np.minimum((want*m).sum(1,keepdims=True),0)*near
            if o.get('wave'): u=s*ds[:,0]; want+=np.c_[np.cos(ph),np.zeros(n),np.sin(ph)]*(o['wave']*np.clip(u/.12,0,1)*np.sin(u*62+ph))[:,None]
            d=unit(d*.55+unit(want)*.45); cur=cur+d*ds
            tgt=np.minimum(alt,.0022+s*.0034); 
            for _ in range(2):
                dist,j=tr.query(cur,k=6); w=1/(dist+.004)**2; w/=w.sum(1,keepdims=True); m=unit((allN[j]*w[...,None]).sum(1)); q=(allP[j]*w[...,None]).sum(1); h=((cur-q)*m).sum(1); cur+=m*np.maximum(tgt-h,0)[:,None]*(dist[:,0]<.05)[:,None]
            Q.append(cur.copy()); NN.append(m)
        Q=np.stack(Q,1)
        for _ in range(2): Q[:,2:-1]=.5*Q[:,2:-1]+.25*(Q[:,1:-2]+Q[:,3:])
        M=ST+1; Tn=unit(np.gradient(Q,axis=1)); O=unit(unit((Q-cen)*np.array([1,.35,1]))*.7+np.stack(NN,1)*.5)
        for _ in range(4): O[:,1:-1]=(O[:,:-2]+O[:,1:-1]+O[:,2:])/3
        O=unit(O-Tn*(O*Tn).sum(2,keepdims=True)); a=rng.normal(size=(n,1,1))*.22; S=np.cross(Tn,O); S,O=S*np.cos(a)+O*np.sin(a),O*np.cos(a)-S*np.sin(a)
        if o.get('taglio'): vv=(Q[...,1]>eye+o['taglio']-rng.uniform(0,.012,n)[:,None]); keep=np.maximum(vv.sum(1),6)
        else: keep=np.full(n,M)
        wd=wid*rng.uniform(.8,1.2,n)[:,None]*np.interp(np.arange(M)/ST,[0,.12,.6,1],[.55,1,1,.6])[None]; st=[strip[i] for i in rng.integers(0,len(strip),n)]; br=dens*rng.uniform(.86,1.12,n)
        via=((np.abs(Q[...,0])<.030)&(Q[...,2]>cz+.02)&(Q[...,1]<eye-.07)).any(1)|((np.sign(Q[:,-1,0])!=np.sign(Q[:,3,0]))&(Q[:,-1,2]>cz+.02)); via&=~np.zeros(n,bool)
        for i in np.where(~via)[0]:
            K=keep[i]; t=np.linspace(0,1,K); a,b=st[i]; b=b-.004; a=a+.004; a,b=(b,a) if rng.random()<.5 else (a,b)
            for e,g in enumerate((-1,0,1)):
                Ps.append(Q[i,:K]+S[i,:K]*(wd[i,:K]*.5*g)[:,None]-O[i,:K]*(abs(g)*wd[i,:K]*.12)[:,None]); Ns.append(unit(O[i,:K]+S[i,:K]*.45*g)); Us.append(np.c_[np.full(K,a+(b-a)*e/2),.008+.338*t]); Cs.append(br[i]*np.interp(t,[0,.1,.5,1],[.6,.85,1,1.08]))
            r=np.arange(K-1); 
            for e in(0,1): A=off+e*K+r; B=A+K; Is.append(np.c_[A,A+1,B]); Is.append(np.c_[B,A+1,B+1])
            off+=3*K
    P,N,U,C,I=map(np.concatenate,(Ps,Ns,Us,Cs,Is)); salva(sex,nome,P,N,U,I,C*.95,'lisci')
if __name__=='__main__':
    for s in sys.argv[2:]: fai(sys.argv[1],s)
