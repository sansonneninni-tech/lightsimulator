# pelle chiara femminile: struttura pulita di Ada (labbra, palpebre, pori) su una carnagione chiara,
# con il rossore di guance, naso e orecchie letto dalla pelle chiara di Bo
import json,struct,io,numpy as np
from PIL import Image,ImageFilter
T='/home/user/lightsimulator/public/_mh/'
b=open(T+'bo.glb','rb').read(); n=struct.unpack('<I',b[12:16])[0]; j=json.loads(b[20:20+n]); o=28+n
i=[x for x in j['images'] if 'Face_Skin' in x['name'] and 'BaseColor' in x['name']][0]; v=j['bufferViews'][i['bufferView']]; s=o+v.get('byteOffset',0)
bo=np.asarray(Image.open(io.BytesIO(b[s:s+v['byteLength']])).convert('RGB').filter(ImageFilter.GaussianBlur(14))).astype(float)
bf=np.asarray(Image.open(io.BytesIO(b[s:s+v['byteLength']])).convert('RGB')).astype(float)
ada=Image.open(T+'tex-ada/FaceColor_MAIN.png').convert('RGB'); a=np.asarray(ada).astype(float)+2
lo=np.asarray(ada.filter(ImageFilter.GaussianBlur(10))).astype(float)+2
ref=np.median(a[300:620,300:720].reshape(-1,3),0); base=np.array([226,184,163.])
yy,xx=np.mgrid[0:1024,0:1024]
ell=lambda cx,cy,rx,ry:np.clip(1.6*(1-np.hypot((xx-cx)/rx,(yy-cy)/ry)),0,1)[...,None]
low=(lo/ref); low=np.clip(low,.35,1.8)**np.array([.26,.29,.3]); hi=np.clip(a/lo,.6,1.5)**.8
c=base*low*hi
# grana della pelle chiara (nei e pori) dove Bo non ha barba
face=ell(512,440,210,190); c*=1+(np.clip(bf/bo,.75,1.2)-1)*face*.55
red=np.clip((bo[...,0:1]/bo[...,1:2])/(np.median(bo[330:560,330:690,0])/np.median(bo[330:560,330:690,1]))-1,0,.4)
ch=np.maximum.reduce([ell(370,470,95,80),ell(660,470,95,80),ell(512,475,60,60)]); c*=1-np.array([.0,.45,.38])*red*ch-np.array([0,.07,.05])*ch
lips=np.clip((a[...,0:1]/a[...,1:2]/(ref[0]/ref[1])-1.05)*6,0,1)*ell(515,598,135,72); lips=np.maximum(lips,np.clip(ell(515,590,98,40)*1.3,0,1)); lips=np.asarray(Image.fromarray((lips[...,0]*255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(2)))[...,None]/255.
grey=low[...,1:2]
lc=np.array([188,104,98.])*grey/np.median(grey[590:615,470:560].reshape(-1,3),0)*hi; c=c*(1-lips*.85)+lc*lips*.85
Image.fromarray(np.clip(c,0,255).astype(np.uint8)).save('/tmp/work/pelle-viso.png')
nk=np.median(c[900:1000,300:720].reshape(-1,3),0)
bd=np.asarray(Image.open(T+'tex-ada/BodyBaseColor.png').convert('RGB')).astype(float)+2; m=np.median(a[900:1000,300:720].reshape(-1,3),0)
Image.fromarray(np.clip(nk*(bd/m)**np.array([.3,.38,.42]),0,255).astype(np.uint8)).save('/tmp/work/pelle-corpo.png'); print(ref,nk,m)
# iride: dall'azzurro al nocciola-verde
