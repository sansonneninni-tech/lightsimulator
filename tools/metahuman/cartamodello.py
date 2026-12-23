# cartamodello parametrico (GarmentCode, MIT) sulle misure del corpo. uso: python cartamodello.py <donna|uomo> <capo>
import sys,yaml,copy,json,types; sys.path.insert(0,'/tmp/dl/gc/g')
from pathlib import Path
import numpy as np
_c=np.cross
def _x(a,b,**k):
    a,b=np.asarray(a),np.asarray(b)
    return a[...,0]*b[...,1]-a[...,1]*b[...,0] if a.shape[-1]==2 else _c(a,b,**k)
np.cross=_x
sex,capo=sys.argv[1:3]; W=Path('/tmp/work/sarto')
from assets.garment_programs.meta_garment import MetaGarment
from assets.bodies.body_params import BodyParameters
CAPI=dict(
 maglietta={'meta.upper':'Shirt','shirt.length':1.24 if sex=='uomo' else 1.50,'shirt.width':1.1 if sex=='uomo' else 1.13,'shirt.flare':1.0 if sex=='uomo' else 1.02,'collar.width':-.2,'collar.fc_depth':.20 if sex=='uomo' else .30,'sleeve.sleeveless':False,'sleeve.length':.36 if sex=='uomo' else .32,'sleeve.connecting_width':.25,'sleeve.end_width':.85,'sleeve.sleeve_angle':20},
 pantaloni={'meta.bottom':'Pants','meta.wb':'StraightWB','waistband.width':.2,'pants.length':.700 if sex=='donna' else .755,'pants.width':1.0,'pants.flare':float(__import__('os').environ.get('FL','.76')),'pants.rise':.75},
)
d=yaml.safe_load(open('/tmp/dl/gc/g/assets/design_params/default.yaml'))['design']
for k,v in CAPI[capo].items():
    q=d
    for x in k.split('.'): q=q[x]
    q['v']=v
body=BodyParameters(str(W/f'{sex}.yaml')); g=MetaGarment(f'{sex}_{capo}',body,d); p=g.assembly(); print('auto-intersezione',g.is_self_intersecting())
f=p.serialize(W,to_subfolder=False,with_3d=False,with_text=False,view_ids=False); print(f)
