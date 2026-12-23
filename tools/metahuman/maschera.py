# la tinta sotto i capelli finisce dove finiscono le radici, sfumata e irregolare. uso: python3 maschera.py
import os,shutil
from PIL import Image,ImageFilter
from corte import *
D=W+'mh/'  # collegamento a public/human/mh, lo crea prepara.sh
for sex in('donna','uomo'):
    f=f'{D}{sex}-maschera.webp'; o=f'{W}out/{sex}-maschera-prima.webp'
    if not os.path.exists(o): shutil.copy(f,o)
    im=Image.open(o); Z=np.array(im.convert('RGB')); H,Wd=Z.shape[:2]; b=BASE[sex]; P=rd(b+'-fin-pos.bin'); U=rd(b+'-0-uv.bin',2); I=np.fromfile(W+b+'-0-idx.bin',np.uint32).reshape(-1,3).astype(int); t=Testa(sex)
    pos=np.full((H,Wd,3),np.nan); XY=U*[Wd,H]-.5
    for a in I:
        q=XY[a]; x0,y0=np.maximum(np.floor(q.min(0)).astype(int)-1,0); x1,y1=np.minimum(np.ceil(q.max(0)).astype(int)+2,[Wd,H]); 
        if x1<=x0 or y1<=y0: continue
        gx,gy=np.meshgrid(np.arange(x0,x1),np.arange(y0,y1)); d=(q[1,1]-q[2,1])*(q[0,0]-q[2,0])+(q[2,0]-q[1,0])*(q[0,1]-q[2,1])
        if abs(d)<1e-9: continue
        u=((q[1,1]-q[2,1])*(gx-q[2,0])+(q[2,0]-q[1,0])*(gy-q[2,1]))/d; v=((q[2,1]-q[0,1])*(gx-q[2,0])+(q[0,0]-q[2,0])*(gy-q[2,1]))/d; w=1-u-v; m=(u>-.05)&(v>-.05)&(w>-.05)
        pos[gy[m],gx[m]]=u[m][:,None]*P[a[0]]+v[m][:,None]*P[a[1]]+w[m][:,None]*P[a[2]]
    ok=~np.isnan(pos[...,0]); p=pos[ok]; d,j=t.kt.query(p); y=p[:,1]-t.eye; dentro=(cKDTree(t.F).query(t.T)[0]<1e-7).astype(float); d,j=t.kt.query(p,k=6); w=1/(d+.0008)**2; q=(dentro[j]*w).sum(1)/w.sum(1); zz=t.cz+np.interp(y,t.ky,t.k)+.004; rng=np.random.default_rng(1); n=rng.random((H//4,Wd//4)); n=np.asarray(Image.fromarray((n*255).astype(np.uint8)).resize((Wd,H),Image.BICUBIC))/255.
    s=np.clip((q-.45)/.55,0,1)*(np.clip((y+.060)/.022,0,1) if sex=='donna' else np.clip((y+.072)/.02,0,1))*np.clip((zz-p[:,2])/.014,0,1)**np.where(y>.0,1,0); s=np.clip(s*1.25+(n[ok]-.5)*.5*(s<.85)*(s>.02),0,1); R=np.zeros((H,Wd)); R[ok]=s*np.where(y>-.02,.88,.75)
    g=lambda x:np.asarray(Image.fromarray((x*255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(Wd/2048*7))).astype(float); R=np.clip(g(R)/np.maximum(g(ok.astype(float)),8)*255,0,255); Z[...,0]=R; 
    if sex=='uomo':  # contorno della barba: basetta, linea della guancia, mascella, baffi; labbra libere
        from PIL import ImageDraw
        d_=[(450,457),(480,459),(508,470),(542,502),(565,515),(612,488),(650,455),(672,412),(682,365),(714,365),(721,420),(727,500),(728,555),(700,588),(650,618),(590,638),(520,648),(450,652)]; m=Image.new('L',(1800,1800)); dr=ImageDraw.Draw(m); dr.polygon([(2*x,2*y) for x,y in d_]+[(1800-2*x,2*y) for x,y in d_[::-1]],fill=255); dr.ellipse((2*368,2*486,2*532,2*560),fill=0)
        B=np.asarray(m.filter(ImageFilter.GaussianBlur(11)).resize((Wd,H),Image.BICUBIC)).astype(float); B=B*(1+(rng.random((H,Wd))-.5)*.7); Z[...,2]=np.clip(B,0,255)
        Image.fromarray(np.asarray(m.filter(ImageFilter.GaussianBlur(5)).resize((1024,1024)))).save(W+'out/barba-zona.png')
    Image.fromarray(Z).save(f,quality=88,method=4); Image.fromarray(np.c_[np.array(Image.open(o).convert('RGB'))[...,0],R.astype(np.uint8)]).resize((1200,600)).save(f'{W}out/m-{sex}.png'); print(sex,Z.shape)
