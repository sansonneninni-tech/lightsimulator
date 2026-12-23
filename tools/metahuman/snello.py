# direzione naturale "viso asciutto" del modello GNM: regressione delle identità sulla larghezza della guancia
import numpy as np,ras,volto,gnmv
def lean(g,e=2):
    Z=np.random.default_rng(5).normal(size=(1500,int(gnmv.q['latent_dim']))); C=gnmv.dec(g,e,Z); m=C.mean(0); G=gnmv.G; T=gnmv.T
    # misura: larghezza e sporgenza sotto il mento rispetto all'altezza
    ch=np.where(G['left_parotid_region']|G['left_cheek_region'])[0]; hd=np.where(G['forehead_region'])[0]
    y0=T[G['upper_lip_region']].mean(0); lo=np.where(G['skin_exterior']&(np.abs(T[:,1]-y0[1])<.012)&(T[:,2]<y0[2]-.03)&(T[:,2]>y0[2]-.10))[0]
    sub=np.where(G['skin_exterior']&(np.abs(T[:,0])<.02)&(T[:,1]<T[G['chin_region']][:,1].min()-.004)&(T[:,1]>T[G['chin_region']][:,1].min()-.03)&(T[:,2]>0))[0]
    w=np.abs(T[lo][:,0])[None]+np.tensordot(C,gnmv.IB[:,lo,0]*np.sign(T[lo,0]),1); up=np.where(G['left_temple_region']|G['right_temple_region'])[0]; t=np.tensordot(C,gnmv.IB[:,up,0]*np.sign(T[up,0]),1).mean(1)
    f=w.mean(1)-t*.6-(np.tensordot(C,gnmv.IB[:,sub,1],1).mean(1))*.7
    f=(f-f.mean())/f.std(); return -(C-m).T@f/len(f)   # 1 deviazione
if __name__=='__main__':
    v=volto.Volto('donna'); rows=[]
    for g in(0,1):
        v.c['g']=g; d=lean(g); X=[v.shape(v.target(None,0,fe)+k*d) for k,fe in ((0,.6),(1,.6),(2,.6),(3,.6),(2,1.4 if g==0 else -.3),(3,1.4 if g==0 else 1))]
        for a in(0,.75,1.57): rows.append([ras.view(x,v.F,a,H=420,W=330,h=.3,cy=x[:,1].max()-.135) for x in X])
    ras.save(rows,'/tmp/s/v.png')
