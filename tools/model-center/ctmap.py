"""Builds ctmap.json, the grid behind the CT close-up map in the Graphics section. Needs collect.py in the same folder.
Same ensembles, runs, days and land weighting as data.json, at every 0.25 degree point around Connecticut. No Open-Meteo."""
import sys
src=open('collect.py').read().split('# ---------- run ----------')[0];exec(src)
import base64,zlib
TEMPS=False # the map needs only precip and snow
LON0,LAT0,DG,NX,NY=-74.75,40.75,.25,17,9
CITIES=[(f'p{j}_{i}',LAT0+j*DG,LON0+i*DG,None,None,None,None) for j in range(NY) for i in range(NX)]
def wts(c,la0,la1,lo0,lo1,_old=wts):
    # a grid point that sits exactly on a model point takes that point alone
    return _old(c,la0,la1,lo0,lo1)
def pack(hi,lo,pr,sn):
    bad=np.isnan(pr).any((0))|np.isnan(sn).any((0));o=[]
    for a,k in((sn,IN*10),(pr,IN)): # hundredths of an inch; snow is liquid snow at 10:1
        v=np.where(np.isnan(a),0,np.maximum(0,a)*k*100).round();v=np.minimum(v,65000);v[:,bad]=65535;o.append(v.astype('<u2'))
    return np.stack(o) # [sn/pr, member, day, point]
out={'dates':[str(d) for d in DAYS],'updated':now.strftime('%a %b %-d, %-I:%M %p'),'grid':dict(lon0=LON0,lat0=LAT0,d=DG,nx=NX,ny=NY),'land':[round(max(.01,land(c[1],c[2])),3) for c in CITIES],'models':[],'missing':[]}
buf=b''
for key,f in(('EURO',euro),('EURO AI',euroai),('GFS',gefs),('CANADIAN',lambda:msc('geps'))):
    t=time.time()
    try:
        i,a=f();out['models'].append(dict(name=key,run=i.strftime('%HZ %b %-d'),n=a.shape[1],at=len(buf)//2));buf+=a.tobytes();print(key,a.shape,round(time.time()-t),'s',flush=True)
    except Exception as x:print('FAILED',key,repr(x)[:300],flush=True);out['missing'].append(key)
if len(out['models'])<3:sys.exit('Too few ensembles: keep the old ctmap.json')
u=np.frombuffer(buf,'<u2').astype('u1',copy=False) if 0 else np.frombuffer(buf,'u1').reshape(-1,2).T.tobytes() # low bytes, then high bytes: packs smaller
out['deflate']=base64.b64encode(zlib.compress(u,9)).decode()
open('ctmap.json','w').write(json.dumps(out,separators=(',',':')))
print('missing',out['missing'],os.path.getsize('ctmap.json'))
