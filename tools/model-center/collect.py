"""Builds data.json for the Connecticut Model Center from public agency data. No Open-Meteo.
GEFS, GFS, ECMWF ENS, AIFS (via dynamical.org copies of NOAA/ECMWF open data), ECMWF open-data snowfall,
Canadian GEPS/GDPS (MSC Datamart), NBM text (Iowa Environmental Mesonet), NWS gridpoints, NOAA climate via ACIS."""
import json,sys,os,time,warnings,datetime as dt,urllib.request,urllib.error
from concurrent.futures import ThreadPoolExecutor
from zoneinfo import ZoneInfo
import numpy as np, eccodes as ec, icechunk, xarray as xr
warnings.filterwarnings('ignore')
ET=ZoneInfo('America/New_York');UTC=dt.timezone.utc;NDAY=14;H=dt.timedelta(hours=1)
UA={'User-Agent':'ct-model-center (FOX61 weather)'}
now=dt.datetime.now(ET);T0=dt.datetime(now.year,now.month,now.day,6,tzinfo=UTC) # model days run 06Z to 06Z (1 AM EST)
END=T0+dt.timedelta(days=NDAY);WIN=[T0,END];TEMPS=True # WIN: the hours being added up right now, see newest()
DAYS=[(now.date()+dt.timedelta(days=i)) for i in range(NDAY)]
CITIES=[
('Hartford',41.94,-72.68,'KBDL',('BDL','Bradley Airport'),('BDL','Bradley Airport'),('BDLthr','Hartford area')),
('New Haven',41.31,-72.92,'KHVN',('HVN','Tweed Airport'),('BDR','Bridgeport Airport'),('HVN','Tweed Airport')),
('Bridgeport',41.18,-73.15,'KBDR',('BDR','Sikorsky Airport'),('BDR','Sikorsky Airport'),('BDRthr','Bridgeport area')),
('Danbury',41.40,-73.45,'KDXR',('061762','Danbury co-op'),('061762','Danbury co-op'),('061762','Danbury co-op')),
('Norwich',41.53,-72.08,None,('065910','Norwich co-op'),('065910','Norwich co-op'),('065910','Norwich co-op')),
('Groton',41.33,-72.05,'KGON',('063207','Groton co-op'),('063207','Groton co-op'),('063207','Groton co-op')),
('Storrs',41.80,-72.25,'KIJD',('068138','Storrs co-op'),('068138','Storrs co-op'),('068138','Storrs co-op')),
('Norfolk',41.97,-73.22,None,('065445','Norfolk 2 SW co-op'),('065445','Norfolk 2 SW co-op'),('065445','Norfolk 2 SW co-op'))]
def raw(u,rng=None,data=None,tries=4):
    for k in range(tries):
        try:
            h=dict(UA)
            if rng:h['Range']='bytes=%d-%d'%rng
            if data:h['Content-Type']='application/json'
            return urllib.request.urlopen(urllib.request.Request(u,data=data,headers=h),timeout=90).read()
        except urllib.error.HTTPError as e:
            if e.code==404 or k==tries-1: raise
        except Exception:
            if k==tries-1: raise
        time.sleep(2*(k+1))
js=lambda u,d=None:json.loads(raw(u,data=json.dumps(d).encode() if d else None))
F=lambda c:c*9/5+32
_W={}
EC='https://storage.googleapis.com/ecmwf-open-data'
# ---------- grid helpers: bilinear to each town ----------
import threading
_M=None;_ML=threading.Lock()
def land(lat,lon):
    """land fraction from ECMWF's own mask, so shoreline towns do not read points out in the Sound"""
    global _M
    with _ML: # downloads run in threads: the first one in loads it, the rest wait
      if _M is None:
        M=0
        for b in range(3):
            i=dt.datetime(now.year,now.month,now.day,tzinfo=UTC)-dt.timedelta(days=b);u=f"{EC}/{i:%Y%m%d}/00z/aifs-single/0p25/oper/{i:%Y%m%d}000000-0h-oper-fc"
            try:
                x=[q for q in(json.loads(l) for l in raw(u+'.index').decode().splitlines()) if q['param']=='lsm'][0]
                g=ec.codes_new_from_message(raw(u+'.grib2',(x['_offset'],x['_offset']+x['_length']-1)));M=(ec.codes_get_values(g).reshape(721,1440),ec.codes_get(g,'longitudeOfFirstGridPointInDegrees'));break
            except Exception as e:print('mask',e)
        _M=M
    if _M==0:raise RuntimeError('no land mask')
    return float(_M[0][round((90-lat)*4),round(((lon-_M[1])%360)*4)%1440])
def wts(c,la0,la1,lo0,lo1):
    """four corner weights: (lat0,lon0),(lat0,lon1),(lat1,lon0),(lat1,lon1)"""
    fy=(c[1]-la0)/(la1-la0);fx=(c[2]-lo0)/(lo1-lo0)
    w=[(1-fy)*(1-fx),(1-fy)*fx,fy*(1-fx),fy*fx];p=[(la0,lo0),(la0,lo1),(la1,lo0),(la1,lo1)]
    w=[a*max(.01,land(*q)) for a,q in zip(w,p)];return [a/sum(w) for a in w]
def pts_grid(buf):
    """every message in a GRIB buffer -> [(member, stepRange, 8 town values)]"""
    out=[];o=0
    while True:
        i=buf.find(b'GRIB',o)
        if i<0:break
        n=int.from_bytes(buf[i+8:i+16],'big');g=ec.codes_new_from_message(buf[i:i+n]);o=i+n
        k=lambda x:ec.codes_get(g,x)
        ni,nj=k('Ni'),k('Nj');la0,lo0=k('latitudeOfFirstGridPointInDegrees'),k('longitudeOfFirstGridPointInDegrees')
        dx,dy=k('iDirectionIncrementInDegrees'),k('jDirectionIncrementInDegrees')*(1 if k('jScansPositively') else -1)
        key=(la0,dy,lo0,dx,nj,ni)
        if key not in _W:
            Q=[]
            for c in CITIES:
                y=(c[1]-la0)/dy;x=((c[2]-lo0)%360)/dx;j,q=int(y),int(x);q2=(q+1)%ni;L0=(lo0+q*dx+180)%360-180
                w=wts(c,la0+j*dy,la0+(j+1)*dy,L0,L0+dx);Q.append(([j*ni+q,j*ni+q2,(j+1)*ni+q,(j+1)*ni+q2],w))
            _W[key]=(np.array([a for a,_ in Q]),np.array([b for _,b in Q]))
        I,W=_W[key];r=(ec.codes_get_values(g)[I]*W).sum(1)
        m=ec.codes_get(g,'perturbationNumber') if ec.codes_is_defined(g,'perturbationNumber') else 0
        out.append((m,str(k('stepRange')),r*(1000 if k('units') in('m of water equivalent','m') else 1)));ec.codes_release(g)
    return out
def store(b,p):
    r=icechunk.Repository.open(icechunk.s3_storage(bucket=b,prefix=p,region='us-west-2',anonymous=True))
    return xr.open_zarr(r.readonly_session('main').store,consolidated=False,chunks=None)
def zpts(ds,init,names):
    """{name: array [member, lead, town]}, leads in hours"""
    d=ds.sel(init_time=np.datetime64(init.replace(tzinfo=None),'ns'));lead=(d.lead_time/np.timedelta64(1,'h')).values.astype(int)
    la,lo=ds.latitude.values,ds.longitude.values
    j=[int(np.searchsorted(-la,-c[1])) for c in CITIES];q=[int(np.searchsorted(lo,c[2]))-1 for c in CITIES]
    J=slice(min(j)-1,max(j)+1);Q=slice(min(q),max(q)+2);out={}
    for n in names:
        a=d[n].isel(latitude=J,longitude=Q)
        if 'ensemble_member' in a.dims:a=a.transpose('ensemble_member','lead_time','latitude','longitude').load().values
        else:a=a.transpose('lead_time','latitude','longitude').load().values[None]
        r=[]
        for i,c in enumerate(CITIES):
            j1=j[i]-J.start;j0=j1-1;q0=q[i]-Q.start;w=wts(c,la[j[i]-1],la[j[i]],lo[q[i]],lo[q[i]+1])
            r.append(w[0]*a[...,j0,q0]+w[1]*a[...,j0,q0+1]+w[2]*a[...,j1,q0]+w[3]*a[...,j1,q0+1])
        out[n]=np.stack(r,-1)
    return lead,out
def cycles(*hours):
    """run times of the last two days, newest first"""
    t=dt.datetime(now.year,now.month,now.day,tzinfo=UTC)+dt.timedelta(days=1);a=[t-6*k*H for k in range(13)]
    return [x for x in a if x.hour in hours and x<=now]
def edges(init):
    """[(day, first hour, last hour)] of the model days inside WIN, as hours into the run"""
    o=[]
    for i in range(NDAY):
        a=max(T0+24*i*H,WIN[0]);b=min(T0+24*(i+1)*H,WIN[1])
        if b>a:o.append((i,int((a-init)/H),int((b-init)/H)))
    return o
def bounds(init):return sorted({x for _,s,e in edges(init) for x in(s,e)})
def agg(lead,init,a,how,snap=False):
    """a [member, lead, town] -> [member, day, town]; a day needs every step through its end"""
    R=np.full((a.shape[0],NDAY,a.shape[2]),np.nan)
    for i,s,e in edges(init):
        w=(lead>=s)&(lead<e) if snap else (lead>s)&(lead<=e)
        if (e-6 if snap else e) not in lead:continue
        x=a[:,w]
        if np.isnan(x).any():continue
        R[:,i]=getattr(x,how)(axis=1)
    return R
def diff(cum,init):
    """cum {step: [member, town]} -> [member, day, town]"""
    n=next(iter(cum.values())).shape[0];R=np.full((n,NDAY,len(CITIES)),np.nan)
    for i,s,e in edges(init):
        if e in cum and(s in cum or s==0):R[:,i]=np.maximum(0,cum[e]-(cum[s] if s else 0))
    return R
def whole(A):
    """a run that is still loading has holes in its first week: refuse it"""
    if any(np.isnan(A[k][:,i]).any() for k in(2,3) for i,s,e in edges(WIN[0]) if i<8):raise RuntimeError('run not complete')
    return A
def newest(f,runs):
    """newest finished run. f(init) -> highs, lows, precip, snow as [member, day, town] inside WIN.
    A run that starts partway through today has no early hours, so those come from the run before the day began."""
    for i in runs:
        try:
            WIN[:]=[max(T0,i),END];A=whole(f(i))
            if i>T0:
                WIN[:]=[T0,i];B=None
                for b in runs:
                    if b>T0:continue
                    try:B=whole(f(b));break
                    except Exception as x:print('  early hours',b.strftime('%HZ %b %-d'),repr(x)[:160],flush=True)
                if B is None:raise RuntimeError('no run for the early hours of today')
                A=[a.copy() for a in A];n=min(A[2].shape[0],B[2].shape[0])
                A=[a[:n] for a in A]
                for k,h in enumerate((np.maximum,np.minimum,np.add,np.add)):A[k][:,0]=h(A[k][:,0],B[k][:n,0])
            return i,pack(*A)
        except Exception as x:print('  skipped',i.strftime('%HZ %b %-d'),repr(x)[:160],flush=True)
        finally:WIN[:]=[T0,END]
    raise RuntimeError('no finished run')
IN=1/25.4
def pack(hi,lo,pr,sn):
    ok=lambda v,f:None if np.isnan(v) else f(v);o=[]
    for c in range(len(CITIES)):
        P=pr[:,:,c];S=sn[:,:,c];bad=np.isnan(P).any(0)|np.isnan(S).any(0)
        e={}
        for k,a,f in(('hi',hi,lambda v:round(F(v))),('lo',lo,lambda v:round(F(v))),('pr',pr,lambda v:round(max(0,v*IN),2)),('sn',sn,lambda v:round(max(0,v*IN*10),1))):
            e[k]=[[None if k in('pr','sn') and bad[t] else ok(a[m,t,c],f) for t in range(NDAY)] for m in range(a.shape[0])]
        o.append(e)
    return o
# ---------- sources ----------
EC='https://storage.googleapis.com/ecmwf-open-data'
_X={}
def ec_get(init,model,param,steps,kinds,stream='enfo'):
    """ECMWF open data, one surface field -> {step: [member, town]}. Gusts are 10fg, but 10fg3 from hour 93 to 144."""
    def index(a):
        if a not in _X:_X[a]=[json.loads(x) for x in raw(a+'.index').decode().splitlines() if x.strip()]
        return _X[a]
    def files(s):
        for kind in kinds:
            st='oper' if kind=='fc' else stream
            yield f"{EC}/{init:%Y%m%d}/{init:%H}z/{model}/0p25/{st}/{init:%Y%m%d%H}0000-{s}h-{st}-{kind}"
    def one(a):
        s,u,x=a;return s,int(x.get('number',0) or 0),pts_grid(raw(u+'.grib2',(x['_offset'],x['_offset']+x['_length']-1)))[0][2]
    with ThreadPoolExecutor(16) as p:
        F_=[(s,u) for s in steps for u in files(s)];list(p.map(lambda a:index(a[1]),F_))
        got={}
        for s,m,v in p.map(one,[(s,u,x) for s,u in F_ for x in index(u) if x['param'] in(param,param+'3') and x['levtype']=='sfc']):got.setdefault(s,{})[m]=v
    return {s:np.stack([g[m] for m in sorted(g)]) for s,g in got.items()}
def ec_snow(init,model,kinds):return ec_get(init,model,'sf',[b for b in bounds(init) if 0<b<=360],kinds)
def rate(lead,a):
    step=np.diff(lead,prepend=0)*3600.0;return a*step[None,:,None]
def series(got):
    L=sorted(got);return np.array(L),np.stack([got[s] for s in L],1)
def none(a):return np.full_like(a,np.nan)
def ec_steps(init):
    """3-hourly to 144, then 6-hourly, inside WIN"""
    e=edges(init);return [s for s in[*range(0,145,3),*range(150,361,6)] if e[0][1]<=s<=e[-1][2]]
EURO=('dynamical-ecmwf-ifs-ens','ecmwf-ifs-ens-forecast-15-day-0-25-degree/v0.1.0.icechunk/')
GEFS=('dynamical-noaa-gefs','noaa-gefs-forecast-35-day/v0.2.0.icechunk/')
def euro_ready(i):
    d=f"{EC}/{i:%Y%m%d}/{i:%H}z/ifs/0p25"
    for k,e in(('enfo','ef'),('oper','fc')):raw(f"{d}/{k}/{i:%Y%m%d%H}0000-360h-{k}-{e}.index",(0,9),tries=2)
def euro_run(i):
    """dynamical.org keeps the 00Z runs in a form that loads fast. 12Z comes straight from ECMWF."""
    if i.hour==0:
        try:
            L,z=zpts(store(*EURO),i,['temperature_2m','precipitation_surface']);t=z['temperature_2m']
            return whole([agg(L,i,t,'max',True),agg(L,i,t,'min',True),agg(L,i,rate(L,z['precipitation_surface']),'sum'),diff(ec_snow(i,'ifs',['fc','ef']),i)])
        except Exception as x:print('  dynamical euro',repr(x)[:120],flush=True)
    euro_ready(i);K=['fc','ef'];pr=diff(ec_get(i,'ifs','tp',[b for b in bounds(i) if 0<b<=360],K),i);sn=diff(ec_snow(i,'ifs',K),i)
    if not TEMPS:return [none(pr),none(pr),pr,sn]
    L,t=series(ec_get(i,'ifs','2t',ec_steps(i),K));t=t-273.15
    return [agg(L,i,t,'max',True),agg(L,i,t,'min',True),pr,sn]
def euro():return newest(euro_run,cycles(0,12)) # 06Z and 18Z stop at 6 days
def aifs(b,p,model,kinds):
    ds=store(b,p)
    def f(i):
        L,z=zpts(ds,i,['temperature_2m','precipitation_surface']);t=z['temperature_2m']
        return [agg(L,i,t,'max',True),agg(L,i,t,'min',True),agg(L,i,rate(L,z['precipitation_surface']),'sum'),diff(ec_snow(i,model,kinds),i)]
    return newest(f,cycles(0,6,12,18))
def euroai():return aifs('dynamical-ecmwf-aifs-ens','ecmwf-aifs-ens-forecast/v0.1.0.icechunk/','aifs-ens',['cf','pf'])
def aifs1():return aifs('dynamical-ecmwf-aifs-single','ecmwf-aifs-single-forecast/v0.1.0.icechunk/','aifs-single',['fc'])
def noaa(b,p,i):
    L,z=zpts(store(b,p),i,['maximum_temperature_2m','minimum_temperature_2m','precipitation_surface','categorical_snow_surface'])
    pr=rate(L,z['precipitation_surface'])
    return whole([agg(L,i,z['maximum_temperature_2m'],'max'),agg(L,i,z['minimum_temperature_2m'],'min'),agg(L,i,pr,'sum'),agg(L,i,pr*np.clip(z['categorical_snow_surface'],0,1),'sum')])
MEM=['gec00']+[f'gep{m:02d}' for m in range(1,31)]
def gefs_url(i,m,s):
    d=f'https://noaa-gefs-pds.s3.amazonaws.com/gefs.{i:%Y%m%d}/{i:%H}/atmos/'
    return d+(f'pgrb2sp25/{m}.t{i:%H}z.pgrb2s.0p25.f{s:03d}' if s<=240 else f'pgrb2ap5/{m}.t{i:%H}z.pgrb2a.0p50.f{s:03d}')
def gefs_get(i,names,steps):
    """NOAA's own GEFS files -> {field: (hours, [member, hour, town])}"""
    def one(a):
        n,m,s=a;u=gefs_url(i,m,s);I=[x.split(':') for x in raw(u+'.idx').decode().splitlines()];o=[]
        for v,lev in names:
            q=next(k for k,x in enumerate(I) if x[3]==v and x[4]==lev);end=int(I[q+1][1])-1 if q+1<len(I) else int(I[q][1])+4000000
            g=pts_grid(raw(u,(int(I[q][1]),end)))[0]
            if v!='GUST' and g[1]!=f'{s-6}-{s}':raise RuntimeError(f'{v} window {g[1]}')
            o.append(g[2])
        return o
    with ThreadPoolExecutor(24) as p:R=list(p.map(one,[(n,m,s) for n,m in enumerate(MEM) for s in steps]))
    A=np.array(R).reshape(len(MEM),len(steps),len(names),-1);return {v[0]:A[:,:,k] for k,v in enumerate(names)}
def gefs_ready(i):
    with ThreadPoolExecutor(16) as p:list(p.map(lambda m:raw(gefs_url(i,m,384)+'.idx',(0,9),tries=2),MEM))
def gefs_run(i):
    """00Z loads fast from dynamical.org. Other runs come straight from NOAA."""
    if i.hour==0:
        try:return noaa(*GEFS,i)
        except Exception as x:print('  dynamical gefs',repr(x)[:120],flush=True)
    gefs_ready(i);e=edges(i);st=list(range(e[0][1]+6,e[-1][2]+1,6));L=np.array(st)
    z=gefs_get(i,[('APCP','surface'),('CSNOW','surface')]+([('TMAX','2 m above ground'),('TMIN','2 m above ground')] if TEMPS else []),st)
    pr=agg(L,i,z['APCP'],'sum');sn=agg(L,i,z['APCP']*np.clip(z['CSNOW'],0,1),'sum')
    return [agg(L,i,z['TMAX']-273.15,'max'),agg(L,i,z['TMIN']-273.15,'min'),pr,sn] if TEMPS else [none(pr),none(pr),pr,sn]
def gefs():return newest(gefs_run,cycles(0,6,12,18))
def gfs():return newest(lambda i:noaa('dynamical-noaa-gfs','noaa-gfs-forecast/v0.2.7.icechunk/',i),cycles(0,6,12,18))
_H=None
def msc_host():
    """Environment Canada's main server, or its backup copy when the main one can't be reached. Gives up fast when both are down."""
    global _H
    if _H is None:
        _H=''
        for h in('dd.weather.gc.ca','hpfx.collab.science.gc.ca')*2:
            try:
                d=now.astimezone(UTC)-6*H
                urllib.request.urlopen(urllib.request.Request(f'https://{h}/{d:%Y%m%d}/WXO-DD/',headers=UA),timeout=20).read(100);_H=h;break
            except Exception as e:print('  no answer from',h,repr(e)[:100],flush=True)
    if not _H:raise RuntimeError('Environment Canada servers not reachable')
    return _H
def msc(kind):
    host=msc_host()
    last=342 if kind=='geps' else 240
    def url(i,v,s):
        d=f'https://{host}/{i:%Y%m%d}/WXO-DD/'
        if kind=='geps':return d+f'ensemble/geps/grib2/raw/{i:%H}/{s:03d}/CMC_geps-raw_{v}_latlon0p5x0p5_{i:%Y%m%d%H}_P{s:03d}_allmbrs.grib2'
        return d+f'model_gdps/15km/{i:%H}/{s:03d}/{i:%Y%m%dT%H}Z_MSC_GDPS_{v}_LatLon0.15_PT{s:03d}H.grib2'
    V=dict(geps=('TMAX_TGL_2m','TMIN_TGL_2m','APCP_SFC_0','ASNOW_SFC_0'),gdps=('AirTemp-Max_AGL-2m','AirTemp-Min_AGL-2m','Precip-Accum_Sfc','Snow-Accum_Sfc'))[kind]
    return newest(lambda i:msc_run(i,url,V,last),cycles(0,12))
def msc_run(i,url,V,last):
    for v in V:raw(url(i,v,last),(0,9),tries=2)
    b=[x for x in bounds(i) if 0<x<=last];st=list(range(edges(i)[0][1]+6,b[-1]+1,6)) if TEMPS else []
    def get(a):
        v,s=a;g=sorted(pts_grid(raw(url(i,v,s))),key=lambda x:x[0])
        if v in V[:2] and g[0][1]!=f'{s-6}-{s}':raise RuntimeError(f'{v} window {g[0][1]}')
        return a,np.stack([x[2] for x in g])
    with ThreadPoolExecutor(8) as p:G=dict(p.map(get,[(v,s) for v in V[:2] for s in st]+[(v,s) for v in V[2:] for s in b]))
    T=lambda v,how:agg(np.array(st),i,np.stack([G[v,s] for s in st],1)-273.15,how)
    pr=diff({s:G[V[2],s] for s in b},i);sn=diff({s:G[V[3],s] for s in b},i)
    return [T(V[0],'max'),T(V[1],'min'),pr,sn] if TEMPS else [none(pr),none(pr),pr,sn]
def nbm():
    out=[];run=None
    for c in CITIES:
        e={k:[[None]*NDAY] for k in('hi','lo','pr','sn')};out.append(e if c[3] else None)
        if not c[3]:continue
        R={}
        for m in('NBS','NBE'):
            d=js(f'https://mesonet.agron.iastate.edu/api/1/mos.json?station={c[3]}&model={m}')['data']
            for r in d:R.setdefault(r['ftime'][:13],{}).update({k:r.get(k) for k in('txn','q12','s12') if r.get(k) is not None})
            # NBS has 6-hour snow only: add pairs into 12-hour amounts
            s6={r['ftime'][:13]:r.get('s06') for r in d if r.get('s06') is not None}
            for k,v in s6.items():
                t=dt.datetime.strptime(k,'%Y-%m-%d %H');q=(t-6*H).strftime('%Y-%m-%d %H')
                if t.hour in(0,12) and 's12' not in R.get(k,{}) and(q in s6):R.setdefault(k,{})['s12']=v+s6[q]
            if d:run=max(run or '',d[0]['runtime'])
        for t,day in enumerate(DAYS):
            n=day+dt.timedelta(days=1);a,z,y=R.get(f'{n} 00',{}),R.get(f'{n} 12',{}),R.get(f'{day} 12',{})
            e['hi'][0][t]=a.get('txn') and round(a['txn']);e['lo'][0][t]=None if y.get('txn') is None else round(y['txn'])
            if None not in(a.get('q12'),z.get('q12')):e['pr'][0][t]=round((a['q12']+z['q12'])/100,2)
            if None not in(a.get('s12'),z.get('s12')):e['sn'][0][t]=round((a['s12']+z['s12'])/10,1)
    return dt.datetime.strptime(run,'%Y-%m-%d %H:%M').replace(tzinfo=UTC),out
def nws():
    out=[];up=None
    import re
    for c in CITIES:
        p=js(js(f'https://api.weather.gov/points/{c[1]},{c[2]}')['properties']['forecastGridData'])['properties']
        up=dt.datetime.fromisoformat(p['updateTime']);e={k:[[None]*NDAY] for k in('hi','lo','pr','sn')}
        def it(k):
            for v in p[k]['values']:
                s,d=v['validTime'].split('/');m=re.match(r'P(?:(\d+)D)?(?:T(?:(\d+)H)?)?',d);yield dt.datetime.fromisoformat(s),int(m[1] or 0)*24+int(m[2] or 0),v['value']
        for s,d,v in it('maxTemperature'):
            q=(s.astimezone(ET).date()-DAYS[0]).days
            if 0<=q<NDAY:e['hi'][0][q]=round(F(v))
        for s,d,v in it('minTemperature'): # overnight low: the morning it ends
            q=((s+d*H).astimezone(ET).date()-DAYS[0]).days
            if 0<=q<NDAY:e['lo'][0][q]=round(F(v))
        for k,n in(('quantitativePrecipitation','pr'),('snowfallAmount','sn')):
            tot=[0.0]*NDAY;end=T0
            for s,d,v in it(k):
                for h in range(d):
                    q=int((s+h*H-T0)//(24*H))
                    if 0<=q<NDAY:tot[q]+=(v or 0)/d
                end=max(end,s+d*H)
            for q in range(NDAY):
                if T0+24*(q+1)*H<=end:e[n][0][q]=round(tot[q]*IN,2 if n=='pr' else 1)
        g=[None]*NDAY;end=T0;e['gu']=[g] # biggest gust each day, mph
        for s,d,v in it('windGust') if p.get('windGust',{}).get('values') else ():
            for h in range(d):
                q=int((s+h*H-T0)//(24*H))
                if 0<=q<NDAY and v is not None:g[q]=max(g[q] or 0,round(v/1.609344))
            end=max(end,s+d*H)
        for q in range(NDAY):
            if T0+24*(q+1)*H>end:g[q]=None
        out.append(e)
    return up,out
# ---------- wind gusts: Euro and GFS ensembles, mph, biggest in each 6-hour block from 1 AM EST on day one ----------
def gust_run(key,i):
    """hours, gusts in m/s [member, hour, town] inside WIN"""
    b,v,ready=dict(EURO=(EURO,'wind_gust_10m',euro_ready),GFS=(GEFS,'wind_gust_surface',gefs_ready))[key]
    if i.hour==0:
        try:
            L,z=zpts(store(*b),i,[v]);a=z[v]
            if np.isnan(a[:,(L>6)&(L<=240)]).any():raise RuntimeError('still loading')
            return L,a
        except Exception as x:print('  dynamical gusts',key,repr(x)[:120],flush=True)
    ready(i)
    if key=='EURO':return series(ec_get(i,'ifs','10fg',[s for s in ec_steps(i) if s],['fc','ef']))
    e=edges(i);st=list(range(e[0][1]+3,min(240,e[-1][2])+1,3));return np.array(st),gefs_get(i,[('GUST','surface')],st)['GUST']
def gusts(key):
    def fill(R,i,k0,k1):
        L,a=gust_run(key,i);off=int((T0-i)/H)
        if R is None:R=np.full((a.shape[0],NDAY*4,a.shape[2]),np.nan)
        for k in range(k0,k1):
            s,e=off+6*k,off+6*(k+1)
            if e in L:R[:,k]=a[:,(L>s)&(L<=e)].max(1)*2.236936
        return R
    runs=cycles(*((0,12) if key=='EURO' else (0,6,12,18)))
    for i in runs:
        try:
            k=max(0,int((i-T0)/(6*H)));WIN[:]=[max(T0,i),END];R=fill(None,i,k,NDAY*4)
            if k:WIN[:]=[T0,i];R=fill(R,next(b for b in runs if b<=T0),0,k)
            if np.isnan(R[:,:32]).any():raise RuntimeError('run not complete')
            break
        except Exception as x:print('  skipped gusts',key,i.strftime('%HZ %b %-d'),repr(x)[:160],flush=True)
        finally:WIN[:]=[T0,END]
    else:raise RuntimeError('no finished run')
    if not 1<np.nanmax(R)<200:raise RuntimeError('gust units changed')
    return i,[[[None if np.isnan(x) else round(float(x)) for x in m] for m in R[:,:,c]] for c in range(len(CITIES))]
def add_wind(out,cs):
    out['wind']={}
    for k in('EURO','GFS'):
        try:
            i,r=gusts(k);out['wind'][k]=i.strftime('%HZ %b %-d')
            for c,e in zip(cs,r):c.setdefault('w',{})[k]=e
            print('wind',k,out['wind'][k])
        except Exception as x:print('FAILED wind',k,repr(x)[:300]);out['missing'].append(k+' wind')
# ---------- climatology ----------
def num(x):
    x=str(x).strip()
    if x in('M','S',''):return None
    if x=='T':return 0.0
    try:return float(x.rstrip('A'))
    except ValueError:return None
def stn(sid,el,s,e,**k):return {r[0]:r[1:] for r in js('https://data.rcc-acis.org/StnData',dict(sid=sid,sdate=s,edate=e,elems=[dict(name=x,**k) for x in el]))['data']}
def climo(c):
    (tid,tl),(sid,sl),(rid,rl)=c[4:];D=DAYS
    nt=stn(tid,['maxt','mint','pcpn'],'2020-01-01','2020-12-31',normal='1');ns=stn(sid,['snow'],'2020-01-01','2020-12-31',normal='1')
    nor=[[*(num(v) for v in nt[f'2020-{d:%m-%d}']),num(ns[f'2020-{d:%m-%d}'][0])] for d in D]
    P=stn(tid,['pcpn'],'1991-01-01','2021-01-31');S=stn(sid,['snow'],'1991-01-01','2021-01-31');yrs=[]
    for y in range(1991,2021):
        k=[f'{y+d.year-D[0].year}-{d:%m-%d}' for d in D];yrs.append([y,[num(P[x][0]) if x in P else None for x in k],[num(S[x][0]) if x in S else None for x in k]])
    rec=stn(rid,['maxt','mint'],'por','por');mm={f'{d:%m-%d}':i for i,d in enumerate(D)};best=[[None]*4 for _ in D];first=None
    for k,(a,b) in rec.items():
        a,b=num(a),num(b)
        if a is not None and first is None:first=int(k[:4])
        i=mm.get(k[5:])
        if i is None or k==str(D[0]):continue
        q=best[i]
        if a is not None and(q[0] is None or a>=q[0]):q[0],q[1]=a,int(k[:4])
        if b is not None and(q[2] is None or b<=q[2]):q[2],q[3]=b,int(k[:4])
    return dict(st=tl,snst=sl,rst=rl,since=first,nor=nor,yrs=yrs,rec=best)
# ---------- run ----------
out={'updated':now.strftime('%a %b %-d, %-I:%M %p'),'updated_iso':now.isoformat(timespec='seconds'),'dates':[str(d) for d in DAYS],'models':{},'single':{},'missing':[]}
cs=[{'name':c[0],'m':{},'d':{}} for c in CITIES]
def do(kind,key,f):
    t=time.time()
    try:
        i,r=f();lab=i.astimezone(ET).strftime('%-I:%M %p %a') if key=='NWS' else i.strftime('%HZ %b %-d')
        for c,e in zip(cs,r):
            if e is None:continue
            if kind=='m':c['m'][key]=e
            else:c['d'][key]={k:v[0] for k,v in e.items()}
        out['models' if kind=='m' else 'single'][key]={'run':lab,'n':len(next(e for e in r if e)['hi'])}
        print(key,lab,round(time.time()-t),'s')
    except Exception as x:print('FAILED',key,repr(x)[:300]);out['missing'].append(key+(' ENS' if kind=='m' else ''))
for a in(('m','EURO',euro),('m','EURO AI',euroai),('m','GFS',gefs),('m','CANADIAN',lambda:msc('geps')),('d','NWS',nws),('d','NBM',nbm)):do(*a)
for c in cs: # the Euro ensemble's control member is the same run as the single Euro
    if 'EURO' in c['m']:c['d']['EURO']={k:v[0] for k,v in c['m']['EURO'].items()}
if 'EURO' in out['models']:out['single']['EURO']={'run':out['models']['EURO']['run'],'n':1}
for a in(('d','EURO AI',aifs1),('d','GFS',gfs),('d','CANADIAN',lambda:msc('gdps'))):do(*a)
n_open=len(out['models']);out['internal']=[]
if n_open<3:sys.exit('Too few ensembles: keep the old data.json')
for c,q in zip(cs,CITIES):
    try:c['cl']=climo(q)
    except Exception as x:print('climo',q[0],repr(x));out['missing'].append(q[0]+' climatology')
add_wind(out,cs)
D=lambda o:json.dumps(o,separators=(',',':'),default=float)
open('data.json','w').write(D(out)[:-1]+',"cities":[\n'+',\n'.join(D(c) for c in cs)+'\n]}')
print('missing',out['missing'],os.path.getsize('data.json'))
