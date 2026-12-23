import sys,numpy as np,pickle,ras
sex=sys.argv[1]; W='/tmp/work/sarto/'; rows=[]
for a_,b_ in(('X0','P0'),('X1','P1')):
    Vs=[];Fs=[];o=0
    for i,c in enumerate(sys.argv[2:]):
        r=pickle.load(open(W+f'{sex}_{c}_fatto.pkl','rb'))
        if i==0: Vs.append(r[b_]);Fs.append(r['BF']);o=len(r[b_])
        Vs.append(r[a_]);Fs.append(r['F']+o);o+=len(r[a_])
    V=np.concatenate(Vs);F=np.concatenate(Fs); s='pantaloni' in sys.argv or 'gonna' in sys.argv; k=dict(H=760,W=480,h=1.7 if s else 1.,cy=.85 if s else 1.2); rows.append([ras.view(V,F,a,**k) for a in(0,.8,1.57,3.14)])
ras.save(rows,'/tmp/s/v.png')
