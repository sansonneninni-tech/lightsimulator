# la texture di un capo nasce sul suo cartamodello: cuciture, impunture, orli, coste, tasche, scoloriture, pieghe fini.
# uso: python3 tessuto.py <donna|uomo> <capo> <stoffa: maglia|jeans|tela>  scrive out/capo-<sex>-<nome>-c/-n.webp
import numpy as np,pickle,sys
from PIL import Image,ImageDraw
from scipy.ndimage import distance_transform_edt as edt,gaussian_filter as gf,map_coordinates
from scipy.interpolate import LinearNDInterpolator
from scipy.sparse import coo_matrix
W='/tmp/work/sarto/'; OUT='/tmp/work/out/'; R=2048
def disponi(r):  # pannelli affiancati in un quadrato, in metri veri
    U=r['U'].copy(); L=[]; g=.016
    for i in range(len(r['nomi'])): k=r['lab']==i; lo=U[k].min(0); U[k]-=lo; L.append((*U[k].max(0),i))
    if r.get('mio') is not None:  # passante e bottone hanno il loro ritaglio di tela
        import denim,tela; ex=list((tela.pezzi(r['mio']['capo']) if r['mio'].get('tipo')=='sopra' else {} if r['mio'].get('tipo')=='gonna' else denim.EXTRA).items()); L+=[(w+.012,h+.012,1000+k) for k,(_,(w,h)) in enumerate(ex)]
    L.sort(key=lambda t:-t[1])
    for S in np.arange(.5,3,.02):
        x=y=g; h=0; pos={}; ok=True
        for w,hh,i in L:
            if x+w+g>S: x=g; y+=h+g; h=0
            pos[i]=(x,y); x+=w+g; h=max(h,hh)
            if x>S+1e-6 or y+hh+g>S: ok=False; break
        if ok: break
    if r.get('mio') is not None: r['ex_pos']={ex[i-1000][0]:(p[0]+.006,p[1]+.006) for i,p in pos.items() if i>=1000}
    for i,p in pos.items():
        if i<1000: U[r['lab']==i]+=p
    return U/S,S
def bordi(r):
    F=r['Fu']; gl=r['glob']; E=np.concatenate([F[:,[0,1]],F[:,[1,2]],F[:,[2,0]]]); k=np.sort(E,1); _,i,c=np.unique(k,axis=0,return_index=True,return_counts=True); B=E[i[c==1]]; q=np.sort(gl[B],1); _,inv,c=np.unique(q,axis=0,return_inverse=True,return_counts=True); return B,c[inv.ravel()]>1,q
def cuoci(sex,capo,nome,st):
    r=pickle.load(open(W+f'{sex}_{capo}_fatto.pkl','rb')); U,S=disponi(r); nomi=np.array(r['nomi']); lab=r['lab']; X=r['X1'][r['glob']]; px=S/R; P=lambda a:[tuple(v) for v in (U[a]*R-.5).tolist()]
    B,cuc,q=bordi(r); H=np.zeros((R,R)); D=np.ones((R,R)); rng=np.random.default_rng(4)
    # centro davanti e dietro della maglia: nella realtà è un pezzo solo, niente cucitura
    d={}
    for (a,_),k in zip(B.tolist(),map(tuple,q.tolist())): d.setdefault(k,[]).append(nomi[lab[a]])
    finta=np.array([len(v:=d[tuple(k)])>1 and (v[0]==v[1]) or len(v)>1 and any(t in v[0] for t in('torso',)) and v[0].split('_')[-1]==v[1].split('_')[-1] for k in q.tolist()])
    # la manica vera ha una cucitura sola, sotto il braccio: quella sopra non si disegna
    X0=r['X0'][r['glob']]; ms=np.char.find(nomi[lab],'sleeve')>=0
    for sg in(1,-1):
        k=ms&(X0[:,0]*sg>0)
        if k.any(): c_=np.polyfit(X0[k,0],X0[k,1],1); m_=X0[B].mean(1); finta|=k[B].all(1)&cuc&(m_[:,1]>np.polyval(c_,m_[:,0]))&np.array([len(set(d[tuple(z)]))>1 and all('sleeve' in t for t in d[tuple(z)]) for z in q.tolist()])
    def linea(m): im=Image.new('1',(R,R)); dr=ImageDraw.Draw(im)
    def dist(sel):
        im=Image.new('L',(R,R)); dr=ImageDraw.Draw(im)
        for a,b in B[sel]: dr.line(P([a,b]),fill=255,width=1)
        m=np.asarray(im)>0; return edt(~m)*px if m.any() else np.full((R,R),9.)
    lb=np.full((R,R),-1,np.int16)
    im=Image.new('I;16',(R,R)); 
    tmp=Image.new('L',(R,R),255); dr=ImageDraw.Draw(tmp)
    for t in r['Fu']: dr.polygon(P(t),fill=int(lab[t[0]]))
    lb=np.asarray(tmp).astype(int); dent=lb<255
    y=X[B].mean(1)[:,1]; pn=nomi[lab[B[:,0]]]; man=np.char.find(pn,'sleeve')>=0; ym=X[:,1].max(); yn=X[:,1].min(); collo=~cuc&~man&(y>ym-.22); orlo=~cuc&~man&(y<yn+.10); polso=~cuc&man; vita=~cuc&(np.char.startswith(pn,'wb'))
    dc=dist(cuc&~finta); co=lambda sel:dist(sel) if sel.any() else np.full((R,R),9.)
    yy,xx=np.mgrid[:R,:R]*px
    punto=lambda dd,s,w=.0009:np.exp(-((dd-s)/w)**2)
    tratti=.55+.45*(np.sin((xx+yy)*2*np.pi/.0042)>-.35)
    # campi dal capo cucito: conca e dosso delle pieghe, altezza sul corpo
    F=r['F']; n=len(r['X1']); A=coo_matrix((np.ones(len(F)*6),(F[:,[0,1,1,2,2,0]].ravel(),F[:,[1,0,2,1,0,2]].ravel())),(n,n)).tocsr(); A.data[:]=1; dg=np.maximum(np.asarray(A.sum(1)),1); Y=r['X1']; f=np.cross(Y[F[:,1]]-Y[F[:,0]],Y[F[:,2]]-Y[F[:,0]]); N=np.zeros((n,3)); [np.add.at(N,F[:,k],f) for k in range(3)]; N/=np.maximum(np.linalg.norm(N,axis=1,keepdims=True),1e-12); Z=Y
    for _ in range(30): Z=.5*Z+.5*(A@Z)/dg
    conca=((Y-Z)*N).sum(1)[r['glob']]
    lo=R//4; g=np.mgrid[:lo,:lo][::-1].reshape(2,-1).T/lo; campo=lambda v:np.nan_to_num(np.asarray(Image.fromarray(LinearNDInterpolator(U,v)(g).reshape(lo,lo).astype(np.float32)).resize((R,R),Image.BICUBIC)).astype(float))
    K=campo(conca); D*=1+np.clip(K/.004,-1,1)*(.10 if st!='jeans' else .12); alt=campo(X[:,1]); lat=campo(X[:,0]); av=campo(X[:,2])
    if st=='maglia':
        dn=co(collo); do=co(orlo); dp=co(polso); rib=dn<.017; H+=rib*(.0011+.00035*np.cos(2*np.pi*edgecoord(U,B,collo,S)/.0034)); D*=1-.18*punto(dn,.0175,.0011); H-=.0006*punto(dn,.0178,.0012)
        for dd in(do,dp): 
            for s in(.019,.0235): H-=.00045*punto(dd,s)*tratti; D*=1-.10*punto(dd,s)*tratti
            H+=.0004*(dd<.021)
        H+=.0010*punto(dc,.004,.0032)-.0011*punto(dc,0,.0012); D*=1-.22*punto(dc,0,.0013)
        gr=rng.normal(size=(R,R)); H+=gf(gr,1.)*.00010; D*=1+gf(gr,(3,1))*.05
    else:
        do=co(orlo); ve=co(vita)
        H+=.0014*punto(dc,.0045,.0036)-.0014*punto(dc,0,.0012); D*=1-.35*punto(dc,0,.0016)
        im_=st=='jeans'; lu=.55 if im_ else -.10
        def imp(dd,s): 
            nonlocal H,D
            m=punto(dd,s,.0008)*tratti; H+=.0004*m; D*=1+lu*m
        for s in((.017,) if im_ else ()): imp(do,s)
        if im_:
            imp(dc,.0060); H+=.0008*(do<.018); wb=np.isin(lb,[i for i,t in enumerate(nomi) if t.startswith('wb')]); D*=np.where(wb,.95,1)
            # orlo arricciato e scolorito dall'uso
            D*=1+.16*punto(do,.001,.004)+.10*punto(dc,.0045,.003)*(.5+gf(rng.normal(size=(R,R)),6)*6).clip(0,1)
            co_=campo(np.where(np.char.find(nomi[lab],'_f_')>=0,1.,0)); th=(alt.max()-alt)
            y0=X[:,1].max(); cos=np.exp(-((alt-(y0-.42))/.17)**2); gin=np.exp(-((alt-(y0-.55))/.07)**2); cx=np.abs(lat); asse=np.exp(-((cx-.088)/.045)**2); D*=1+.22*asse*cos*(co_>.5)+.10*asse*gin*(co_>.5)+.14*asse*np.exp(-((alt-(y0-.24))/.08)**2)*(co_<.5)
            D*=1+gf(rng.normal(size=(R,R)),(14,2))*.35+gf(rng.normal(size=(R,R)),(2,9))*.12
            # tasche: davanti curva, dietro applicata; patta
            for i,t in enumerate(nomi):
                if not t.startswith('pant'): continue
                k=lab==i; V=U[k]*S; Xk=X[k]; m=lb==i; s=1 if t.endswith('_l') else -1; top=Xk[:,1].max(); 
                px_=lat*s; py_=top-alt
                if '_f_' in t:
                    cen=np.array([.150,.0]); rr=np.hypot((px_-.158)/1.0,(py_-.0)/1.25); dd=np.abs(rr-.072)*1.; mm=m&(py_<.115); H+=mm*(-.0016*np.exp(-((rr-.072)/.0012)**2)); D*=np.where(mm,1-.35*np.exp(-((rr-.072)/.0014)**2),1); q=mm*np.exp(-((rr-.079)/.0008)**2)*tratti; D*=1+lu*q; H+=.0004*q; H+=mm*(rr>.072)*.0006
                    if s>0:
                        fx=px_-.030*np.sqrt(np.clip(1-(py_/.125)**6,0,1)); q=m*(py_<.128)*np.exp(-(fx/.0009)**2)*tratti; D*=1+lu*q; H+=.0004*q
                else:
                    a,b=.082,.075; tt=np.abs(px_-a)/.062; vv=(py_-.050); lim=.125+.018*(1-tt); ins=m&(tt<1)&(vv>0)&(vv<lim); dd=edt(ins)*px; H+=np.minimum(dd,.0015)*.8; D*=np.where(ins,1.04,1); bd=m&~ins; dq=edt(~ins)*px; D*=1-.28*np.exp(-(dq/.0018)**2)*bd; 
                    for z in(.002,.0075): q=ins*np.exp(-((dd-z)/.0007)**2)*tratti; D*=1+lu*q
                    q=ins*np.exp(-((vv-.024)/.0008)**2)*tratti; D*=1+lu*q
        else:
            # piega stirata al centro della gamba, orlo invisibile
            pass
        gr=rng.normal(size=(R,R)); H+=gf(gr,.8)*(.00022 if im_ else .00008)
        # grinze fini dove la stoffa si piega: inguine, ginocchio, caviglia
        zz=gf(rng.normal(size=(R,R)),(5,26))*60; y0=X[:,1].max(); wz=np.exp(-((alt-(y0-.52))/.07)**2)*.8+np.exp(-((alt-X[:,1].min()-.05)/.05)**2)*1.0+np.exp(-((alt-(y0-.23))/.035)**2)*.7; H+=zz*wz*.0006*dent
    # fuori dai pannelli si allungano i bordi
    j=edt(~dent,return_distances=False,return_indices=True); H=H[tuple(j)]; D=D[tuple(j)]
    gy,gx=np.gradient(gf(H,.6),px); nz=1/np.sqrt(gx**2+gy**2+1); NN=np.stack([-gx*nz,-gy*nz,nz],2); Image.fromarray(np.clip(NN*127.5+127.5,0,255).astype(np.uint8)).save(f'{OUT}capo-{sex}-{nome}-n.webp',quality=88,method=4); Image.fromarray(np.clip(D*180,0,255).astype(np.uint8)).convert('RGB').save(f'{OUT}capo-{sex}-{nome}-c.webp',quality=86,method=4); print(sex,nome,'lato m',round(S,2))
def edgecoord(U,B,sel,S):  # ascissa lungo il bordo, per le coste del colletto
    from scipy.spatial import cKDTree
    e=B[sel]; nx={int(a):int(b) for a,b in e}; st=[a for a in nx if a not in nx.values()] or list(nx)[:1]; pos={}
    for a in st:
        s=0.; pos[a]=0.
        while a in nx and nx[a] not in pos: b=nx[a]; s+=np.linalg.norm(U[a]-U[b])*S; pos[b]=s; a=b
    ed=[]; sv=[]
    for a,b in nx.items():
        if a in pos and b in pos and pos[b]>pos[a]:
            t=np.linspace(0,1,16)[:-1]; ed.append(U[a]+(U[b]-U[a])*t[:,None]); sv.append(pos[a]+(pos[b]-pos[a])*t)
    ed=np.concatenate(ed)*R; sv=np.concatenate(sv); yy,xx=np.mgrid[:R,:R]; o=np.zeros((R,R)); d,j=cKDTree(ed).query(np.c_[xx.ravel(),yy.ravel()],distance_upper_bound=.02/S*R); m=j<len(ed); f=o.ravel(); f[m]=sv[j[m]]; return f.reshape(R,R)
if __name__=='__main__': cuoci(*sys.argv[1:5])
