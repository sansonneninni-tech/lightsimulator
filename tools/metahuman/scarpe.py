# scarpe da ginnastica vere ai piedi dei personaggi. Modello "Materials Variants Shoe" di Shopify (CC BY 4.0), marchio sul tallone tolto.
# uso: python3 -I scarpe.py <shoe.glb>
import sys; sys.path.insert(0,'/tmp/work')
import json,struct,io,gzip,pickle,numpy as np
from PIL import Image,ImageFilter
import garments as G
W='/tmp/work/'
def glb(f):
    b=open(f,'rb').read(); n=struct.unpack('<I',b[12:16])[0]; j=json.loads(b[20:20+n]); o=28+n
    def acc(i):
        a=j['accessors'][i]; v=j['bufferViews'][a['bufferView']]; t={5126:'<f4',5123:'<u2',5125:'<u4'}[a['componentType']]; k={'SCALAR':1,'VEC2':2,'VEC3':3}[a['type']]
        return np.frombuffer(b,t,a['count']*k,o+v.get('byteOffset',0)+a.get('byteOffset',0)).reshape(-1,k)
    p=j['meshes'][0]['primitives'][0]; img=lambda i:Image.open(io.BytesIO(b[o+j['bufferViews'][j['images'][i]['bufferView']].get('byteOffset',0):][:j['bufferViews'][j['images'][i]['bufferView']]['byteLength']])).convert('RGB')
    return acc(p['attributes']['POSITION'])*.14893949,acc(p['attributes']['TEXCOORD_0']).astype(float),acc(p['indices']).reshape(-1,3).astype(int),img
P,U,I,img=glb(sys.argv[1]); P=P-[(P[:,0].min()+P[:,0].max())/2,P[:,1].min(),(P[:,2].min()+P[:,2].max())/2]; L0=np.ptp(P[:,0])
# colori: dove il modello è azzurro prende la tinta scelta (rosso puro), suola e lacci restano com'erano
orm,mid,nor=[np.asarray(img(k)).astype(float) for k in(0,1,2)]; ao=.45+.55*orm[...,:1]/255; blu=(mid[...,2]-mid[...,0]>22); s=mid.shape[0]
lum=mid@np.array([.3,.59,.11]); k=blu; loc=np.asarray(Image.fromarray(np.where(k,lum,0).astype(np.uint8)).filter(ImageFilter.BoxBlur(24))).astype(float)/np.maximum(np.asarray(Image.fromarray((k*255).astype(np.uint8)).filter(ImageFilter.BoxBlur(24))).astype(float)/255,.05)
det=np.where(k,190*np.clip(lum/np.maximum(loc,1),.6,1.35),200)*ao[...,0]
col=np.where(k[...,None],[255,0,0],mid*ao)
q=lambda a,b,n:slice(int(a*n),int(b*n)); logo=(q(.27,.35,s),q(.28,.33,s)); col[logo]=np.array([22,21,21.])*ao[logo]; nor[logo]=[128,128,255]
nor[...,1]=255-nor[...,1]
sv=lambda a,n,q=88:Image.fromarray(np.clip(a,0,255).astype(np.uint8)).resize((1024,1024),Image.LANCZOS).save(W+f'out/capo-sneakers-{n}.webp',quality=q)
sv(np.repeat(det[...,None],3,2),'c'); sv(col,'col',92); sv(nor,'n',92)
def leggi(f):
    b=gzip.decompress(open(f,'rb').read()); hl=int.from_bytes(b[:4],'little'); h=json.loads(b[4:4+hl]); n=h['n']; q=np.frombuffer(b,'<u2',n*3,4+hl).reshape(3,n).T/65535; return np.array(h['lo'])+q*(np.array(h['hi'])-h['lo'])
ST=pickle.load(open(W+'stato.pkl','rb'))
for sex in('donna','uomo'):
    F=leggi(W+f'out/{sex}-piedi.capo'); c=ST[sex]; b=c['b']; nm=['calf_l','foot_l','ball_l','calf_r','foot_r','ball_r']; PP=[];II=[];UU=[];JJ=[];WW=[]; o=0
    for sg,x in((1,'l'),(-1,'r')):
        f=F[F[:,0]*sg>0]; an,ba=G.jp(b,'foot_'+x),G.jp(b,'ball_'+x); f=f[f[:,1]<f[:,1].min()+.07]; d=ba-an; d[1]=0; d/=np.linalg.norm(d); lat=np.cross([0,1,0],d); lat*=np.sign(lat[0]*sg)
        a=f@d; l=f@lat; sc=(np.ptp(a)+.022)/L0; m=(a.max()+a.min())/2; w=(l.max()+l.min())/2; print(sex,x,'piede',np.ptp(a).round(3),'largo',np.ptp(l).round(3),'scala',round(sc,3),'avampiede y',f[:,1].min().round(3),f[f@d>np.quantile(a,.8),1].min().round(3))
        Q=(P[:,:1]*sc+m+.002)*d+(P[:,2:]*sc*1.04+w)*lat+np.array([0,1,0])*(P[:,1:2]*sc+f[:,1].min()-.012)
        i=I if np.linalg.det(np.stack([d,[0,1,0],lat]))>0 else I[:,::-1]
        t=np.clip(((Q-ba)@d+.02)/.045,0,1); t=t*t*(3-2*t); z=np.zeros((len(Q),4)); z[:,0]=1-t; z[:,1]=t; jj=np.zeros((len(Q),4),int); kk=0 if x=='l' else 3; jj[:,0]=kk+1; jj[:,1]=kk+2
        PP.append(Q);II.append(i+o);UU.append(U);JJ.append(jj);WW.append(z);o+=len(Q)
    g=dict(P=np.concatenate(PP),U=np.concatenate(UU),I=np.concatenate(II),J=np.concatenate(JJ),W=np.concatenate(WW),names=nm,S=np.zeros((o,1)),rig='x'); G.LATO=None; print(sex,G.finish('sneakers',sex,c,g,g['P'])//1024,'KB')
