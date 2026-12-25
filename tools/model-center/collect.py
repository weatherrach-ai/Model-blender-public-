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
_M=None
def land(lat,lon):
    """land fraction from ECMWF's own mask, so shoreline towns do not read points out in the Sound"""
    global _M
    if _M is None:
        _M=0
        for b in range(3):
            i=dt.datetime(now.year,now.month,now.day,tzinfo=UTC)-dt.timedelta(days=b);u=f"{EC}/{i:%Y%m%d}/00z/aifs-single/0p25/oper/{i:%Y%m%d}000000-0h-oper-fc"
            try:
                x=[q for q in(json.loads(l) for l in raw(u+'.index').decode().splitlines()) if q['param']=='lsm'][0]
                g=ec.codes_new_from_message(raw(u+'.grib2',(x['_offset'],x['_offset']+x['_length']-1)));_M=(ec.codes_get_values(g).reshape(721,1440),ec.codes_get(g,'longitudeOfFirstGridPointInDegrees'));break
            except Exception as e:print('mask',e)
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
        v=ec.codes_get_values(g).reshape(nj,ni);r=[]
        for c in CITIES:
            y=(c[1]-la0)/dy;x=((c[2]-lo0)%360)/dx;j,q=int(y),int(x);q2=(q+1)%ni;L0=(lo0+q*dx+180)%360-180
            w=_W.setdefault((c[0],la0,dy,lo0,dx),None) or wts(c,la0+j*dy,la0+(j+1)*dy,L0,L0+dx);_W[c[0],la0,dy,lo0,dx]=w
            r.append(w[0]*v[j,q]+w[1]*v[j,q2]+w[2]*v[j+1,q]+w[3]*v[j+1,q2])
        m=ec.codes_get(g,'perturbationNumber') if ec.codes_is_defined(g,'perturbationNumber') else 0
        out.append((m,str(k('stepRange')),np.array(r)*(1000 if k('units')=='m of water equivalent' else 1)));ec.codes_release(g)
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
def latest00(ds):
    t=[x for x in ds.init_time.values.astype('datetime64[s]').astype(int)[-12:] if x%86400==0][-1]
    return dt.datetime.fromtimestamp(int(t),UTC)
def agg(lead,init,a,how,snap=False):
    """a [member, lead, town] -> [member, day, town]; a day needs every step through its end"""
    off=int((T0-init)/H);R=np.full((a.shape[0],NDAY,a.shape[2]),np.nan)
    for i in range(NDAY):
        s,e=off+24*i,off+24*(i+1);w=(lead>=s)&(lead<e) if snap else (lead>s)&(lead<=e)
        if (e-6 if snap else e) not in lead:continue
        x=a[:,w]
        if np.isnan(x).any():continue
        R[:,i]=getattr(x,how)(axis=1)
    return R
def bounds(init):return [int((T0-init)/H)+24*i for i in range(NDAY+1)]
def diff(cum,init):
    """cum {step: [member, town]} -> [member, day, town]"""
    b=bounds(init);n=next(iter(cum.values())).shape[0];R=np.full((n,NDAY,len(CITIES)),np.nan)
    for i in range(NDAY):
        if b[i+1] in cum and(b[i] in cum or b[i]==0):R[:,i]=np.maximum(0,cum[b[i+1]]-(cum[b[i]] if b[i] else 0))
    return R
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
def ec_snow(init,model,kinds,stream='enfo'):
    """ECMWF open data 'sf' (snowfall water, accumulated) at day boundaries -> {step: [member, town] mm}"""
    def one(s):
        got={}
        for kind in kinds:
            st='oper' if kind=='fc' else stream
            u=f"{EC}/{init:%Y%m%d}/{init:%H}z/{model}/0p25/{st}/{init:%Y%m%d%H}0000-{s}h-{st}-{kind}"
            L=[json.loads(x) for x in raw(u+'.index').decode().splitlines() if x.strip()]
            L=[x for x in L if x['param']=='sf' and x['levtype']=='sfc']
            for x in L:
                g=pts_grid(raw(u+'.grib2',(x['_offset'],x['_offset']+x['_length']-1)))[0]
                got[int(x.get('number',0) or 0)]=g[2]
        return s,np.stack([got[m] for m in sorted(got)])
    steps=[b for b in bounds(init) if 0<b<=360]
    with ThreadPoolExecutor(8) as p:return dict(p.map(one,steps))
def rate(lead,a):
    step=np.diff(lead,prepend=0)*3600.0;return a*step[None,:,None]
def euro():
    ds=store('dynamical-ecmwf-ifs-ens','ecmwf-ifs-ens-forecast-15-day-0-25-degree/v0.1.0.icechunk/');i=latest00(ds)
    L,z=zpts(ds,i,['temperature_2m','precipitation_surface']);t=z['temperature_2m']
    sn=diff(ec_snow(i,'ifs',['fc','ef']),i);p=rate(L,z['precipitation_surface'])
    return i,pack(agg(L,i,t,'max',True),agg(L,i,t,'min',True),agg(L,i,p,'sum'),sn)
def euroai():
    ds=store('dynamical-ecmwf-aifs-ens','ecmwf-aifs-ens-forecast/v0.1.0.icechunk/');i=latest00(ds)
    L,z=zpts(ds,i,['temperature_2m','precipitation_surface']);t=z['temperature_2m']
    return i,pack(agg(L,i,t,'max',True),agg(L,i,t,'min',True),agg(L,i,rate(L,z['precipitation_surface']),'sum'),diff(ec_snow(i,'aifs-ens',['cf','pf']),i))
def aifs1():
    ds=store('dynamical-ecmwf-aifs-single','ecmwf-aifs-single-forecast/v0.1.0.icechunk/');i=latest00(ds)
    L,z=zpts(ds,i,['temperature_2m','precipitation_surface']);t=z['temperature_2m']
    return i,pack(agg(L,i,t,'max',True),agg(L,i,t,'min',True),agg(L,i,rate(L,z['precipitation_surface']),'sum'),diff(ec_snow(i,'aifs-single',['fc']),i))
def noaa(b,p):
    ds=store(b,p);i=latest00(ds);L,z=zpts(ds,i,['maximum_temperature_2m','minimum_temperature_2m','precipitation_surface','categorical_snow_surface'])
    if np.isnan(z['precipitation_surface'][:,(L>0)&(L<=240)]).any(): # still filling: use the day before
        i-=dt.timedelta(days=1);L,z=zpts(ds,i,list(z))
    pr=rate(L,z['precipitation_surface'])
    return i,pack(agg(L,i,z['maximum_temperature_2m'],'max'),agg(L,i,z['minimum_temperature_2m'],'min'),agg(L,i,pr,'sum'),agg(L,i,pr*np.clip(z['categorical_snow_surface'],0,1),'sum'))
gefs=lambda:noaa('dynamical-noaa-gefs','noaa-gefs-forecast-35-day/v0.2.0.icechunk/')
gfs=lambda:noaa('dynamical-noaa-gfs','noaa-gfs-forecast/v0.2.7.icechunk/')
def msc(kind):
    last=342 if kind=='geps' else 240
    def url(i,v,s):
        d='https://dd.weather.gc.ca/'+f'{i:%Y%m%d}/WXO-DD/'
        if kind=='geps':return d+f'ensemble/geps/grib2/raw/{i:%H}/{s:03d}/CMC_geps-raw_{v}_latlon0p5x0p5_{i:%Y%m%d%H}_P{s:03d}_allmbrs.grib2'
        return d+f'model_gdps/15km/{i:%H}/{s:03d}/{i:%Y%m%dT%H}Z_MSC_GDPS_{v}_LatLon0.15_PT{s:03d}H.grib2'
    V=dict(geps=('TMAX_TGL_2m','TMIN_TGL_2m','APCP_SFC_0','ASNOW_SFC_0'),gdps=('AirTemp-Max_AGL-2m','AirTemp-Min_AGL-2m','Precip-Accum_Sfc','Snow-Accum_Sfc'))[kind]
    for back in(0,1):
        i=dt.datetime(now.year,now.month,now.day,tzinfo=UTC)-dt.timedelta(days=back)
        try:raw(url(i,V[3],last),tries=2);break
        except Exception:
            if back:raise
    b=[x for x in bounds(i) if 0<x<=last];top=b[-1];st=list(range(b[0]+6,top+1,6))
    def get(a):
        v,s=a;g=sorted(pts_grid(raw(url(i,v,s))),key=lambda x:x[0])
        if v in V[:2] and g[0][1]!=f'{s-6}-{s}':raise RuntimeError(f'{v} window {g[0][1]}')
        return a,np.stack([x[2] for x in g])
    with ThreadPoolExecutor(8) as p:G=dict(p.map(get,[(v,s) for v in V[:2] for s in st]+[(v,s) for v in V[2:] for s in b]))
    T=lambda v,how:agg(np.array(st),i,np.stack([G[v,s] for s in st],1)-273.15,how)
    return i,pack(T(V[0],'max'),T(V[1],'min'),diff({s:G[V[2],s] for s in b},i),diff({s:G[V[3],s] for s in b},i))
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
def gusts(b,p,v):
    ds=store(b,p);i=latest00(ds);L,z=zpts(ds,i,[v]);a=z[v]
    if np.isnan(a[:,(L>6)&(L<=240)]).any(): # still filling: use the day before
        i-=dt.timedelta(days=1);L,z=zpts(ds,i,[v]);a=z[v]
    off=int((T0-i)/H);R=np.full((a.shape[0],NDAY*4,a.shape[2]),np.nan)
    for k in range(NDAY*4):
        s,e=off+6*k,off+6*(k+1)
        if e in L:R[:,k]=a[:,(L>s)&(L<=e)].max(1)*2.236936
    if not 1<np.nanmax(R)<200:raise RuntimeError('gust units changed')
    return i,[[[None if np.isnan(x) else round(float(x)) for x in m] for m in R[:,:,c]] for c in range(len(CITIES))]
GUST=dict(EURO=('dynamical-ecmwf-ifs-ens','ecmwf-ifs-ens-forecast-15-day-0-25-degree/v0.1.0.icechunk/','wind_gust_10m'),GFS=('dynamical-noaa-gefs','noaa-gefs-forecast-35-day/v0.2.0.icechunk/','wind_gust_surface'))
def add_wind(out,cs):
    out['wind']={}
    for k,a in GUST.items():
        try:
            i,r=gusts(*a);out['wind'][k]=i.strftime('%HZ %b %-d')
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
