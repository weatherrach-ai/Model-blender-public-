/* Member grid and graphics maker for the Connecticut Model Center.
   Graphics follow Weather Impact 2.0 and use only the blend, so internal-only models can never appear in them. */
{
const $=i=>document.getElementById(i),A=window.CT,NAVY='#022E67',BLUE='#285DA3',ICE='#59C8FF',GRAY='#A3B1CB',F='PN,"Proxima Nova",system-ui,sans-serif';
const sum=a=>a.reduce((s,x)=>s+x,0),avg=a=>a.length?sum(a)/a.length:null;
let ready=null,bg,logo;
const img=u=>new Promise((ok,no)=>{const i=new Image();i.onload=()=>ok(i);i.onerror=no;i.src=u});
const load=()=>ready||(ready=Promise.all([img('bg_tv.jpg'),img('logo.png'),document.fonts.load('800 40px PN'),document.fonts.load('600 40px PN')]).then(r=>{[bg,logo]=r}));
/* save through the browser's own download */
const dl={save:async({filename,data})=>{const u=URL.createObjectURL(data),a=document.createElement('a');a.href=u;a.download=filename;document.body.append(a);a.click();a.remove();setTimeout(()=>URL.revokeObjectURL(u),6e4)}};
const T=(x,s,X,Y,z,c,o={})=>{s=String(s);const w=o.w||800;x.font=`${w} ${z}px ${F}`;while(o.max&&z>12&&x.measureText(s).width>o.max){z-=1;x.font=`${w} ${z}px ${F}`}x.fillStyle=c;x.textAlign=o.a||'center';x.textBaseline='middle';x.fillText(s,X,Y+z*.04);return z};
const R=(x,c,X,Y,W,H)=>{x.fillStyle=c;x.fillRect(X,Y,W,H)};
const blob=c=>new Promise(r=>c.toBlob(r,'image/png'));
const clean=s=>s.replace(/[^A-Za-z0-9 ._-]/g,'');
async function save(b,name,say){if(!dl){say('Press and hold the picture (or right-click it) to save it.');return false}
 try{await dl.save({filename:clean(name),data:b});say('Saved '+clean(name));return true}catch(e){say('Not saved. Press and hold the picture (or right-click it) to save it.');return false}}
/* ---------- member grid: her own legend colors ---------- */
const SC={sn:{t:[.1,1,2,4,7,9,10,12],c:['#BAB7BB','#00EBEB','#0190DE','#0026CF','#7600C3','#B7009A','#E0007F','#6E0040'],l:['<1','1','2','4','7','9','10','12+'],o:[1,3]},
 pr:{t:[.01,.5,1,2,3,4,5,6,7],c:['#008B00','#54E76D','#106FB0','#00D4EE','#7A00AE','#8968CD','#8B0000','#EE4000','#FFFF00'],l:['<.5','.5','1','2','3','4','5','6','7+'],o:[.5,1]}};
const DARKTXT=new Set(['#BAB7BB','#00EBEB','#54E76D','#00D4EE','#FFFF00']);
let G={m:'EURO',k:'sn',acc:'run',sort:'m',a:0,b:13,pic:null},gBlob=null;
function gridData(){const c=A.C(),all=G.m==='ALL',use=all?A.ms():[G.m],k=G.k,n=G.b-G.a+1;
 const acc=r=>{const s=r.slice(G.a,G.b+1);if(G.acc==='day')return s;if(G.acc==='48')return s.map((v,i)=>{const p=r[G.a+i-1];return v==null||G.a+i===0||p==null?null:v+p});let t=0,e=0;return s.map(v=>{if(v==null)e=1;return e?null:(t+=v)})};
 let rows=use.flatMap(m=>c.m[m][k].map((r,i)=>({m,i,v:acc(r)})));const per=use.map(m=>rows.filter(r=>r.m===m)),col=(rs,i)=>rs.map(r=>r.v[i]).filter(x=>x!=null);
 const pk=r=>Math.max(0,...r.v.map(x=>x||0)),total=rows.length;if(G.sort==='big')rows=[...rows].sort((a,b)=>pk(b)-pk(a));if(all)rows=rows.slice(0,50);
 const days=Array.from({length:n},(_,i)=>i),mean=days.map(i=>avg(per.map(p=>avg(col(p,i))).filter(x=>x!=null))),odds=SC[k].o.map(t=>days.map(i=>avg(per.map(p=>col(p,i)).filter(v=>v.length).map(v=>100*v.filter(x=>x>=t-1e-6).length/v.length))));
 /* odds from each day's own amount, whatever the totals view: one value per ensemble, then averaged equally */
 const o24=SC[k].o.map(t=>days.map(i=>avg(use.map(m=>c.m[m][k].map(q=>q[G.a+i]).filter(v=>v!=null)).filter(v=>v.length).map(v=>100*v.filter(q=>q>=t-1e-6).length/v.length))));
 const d=!all&&c.d?.[G.m]?.[k];return {all,use,rows,total,n,mean,odds,o24,det:d?acc(d):null}}
const num=(v,k)=>v==null?'':k==='sn'?(v<.95?v.toFixed(1):v<9.95?(+v.toFixed(1))+'':v.toFixed(0)):v<.995?v.toFixed(2).replace(/^0/,''):v.toFixed(1);
function drawGrid(W,scale){const g=gridData(),s=SC[G.k],D=A.D(),P=24,L=g.all?190:128,LG=66,rh=24,top=150,cw=(W-2*P-L-LG)/g.n,sumRows=1+(g.det?1:0)+(G.acc==='day'?2:4),H=top+g.rows.length*rh+14+sumRows*32+74;
 const cv=document.createElement('canvas');cv.width=W*scale;cv.height=H*scale;const x=cv.getContext('2d');x.scale(scale,scale);R(x,'#fff',0,0,W,H);
 const lh=60,lw=lh*logo.width/logo.height;x.drawImage(logo,W-P-lw,14,lw,lh);const intl=A.intl(G.m),city=A.C().name,nm=g.all?'All ensembles':A.nm(G.m),what=(G.acc==='run'?'Running ':G.acc==='48'?'48-hour ':'Daily ')+(G.k==='sn'?'snow':'precipitation');
 T(x,`${city}: ${nm}`,P,34,30,NAVY,{a:'left',max:W-lw-3*P});T(x,`${what}, ${A.fd(D.dates[G.a])} to ${A.fd(D.dates[G.b])}`,P,64,18,BLUE,{a:'left',w:600,max:W-lw-3*P});
 if(intl){R(x,'#FFD83A',P,80,330,26);T(x,'INTERNAL ONLY: do not air or share',P+10,93,16,NAVY,{a:'left'})}
 const X=i=>P+L+i*cw;for(let i=0;i<g.n;i++){const d=D.dates[G.a+i];T(x,A.fd(d,{weekday:'short'}),X(i)+cw/2,120,15,NAVY,{max:cw-2});T(x,A.md(d),X(i)+cw/2,137,14,BLUE,{w:600,max:cw-2})}
 const cell=(v,i,y,h)=>{let b=-1;s.t.forEach((t,j)=>{if(v!=null&&v>=t-1e-6)b=j});if(b>=0){R(x,s.c[b],X(i),y,cw+.4,h);T(x,num(v,G.k),X(i)+cw/2,y+h/2,14,DARKTXT.has(s.c[b])?NAVY:'#fff',{max:cw-3})}else if(v!=null)T(x,'0',X(i)+cw/2,y+h/2,12,'#A3B1CB',{w:600})};
 g.rows.forEach((r,j)=>{const y=top+j*rh;T(x,(g.all?A.nm(r.m)+' ':'')+(r.i?'M'+String(r.i).padStart(2,'0'):'Control'),P+L-8,y+rh/2,13,NAVY,{a:'right',w:600,max:L-8});r.v.forEach((v,i)=>cell(v,i,y,rh));R(x,'#dfe6f0',P+L,y+rh-.5,g.n*cw,.6)});
 for(let i=0;i<=g.n;i++)R(x,'#c3d3e8',X(i),top,.7,g.rows.length*rh);
 let y=top+g.rows.length*rh+14;const row=(t,v,pct)=>{T(x,t,P+L-8,y+16,14,NAVY,{a:'right',max:L-8});v.forEach((q,i)=>{if(pct){if(q!=null){R(x,`rgba(89,200,255,${q/100*.8})`,X(i),y,cw+.4,30);T(x,A.pc(q),X(i)+cw/2,y+15,14,NAVY,{max:cw-3})}}else cell(q,i,y,30)});x.strokeStyle=NAVY;x.lineWidth=1;x.strokeRect(P+L,y,g.n*cw,30);y+=32};
 row('Mean',g.mean);if(g.det)row('Single run',g.det);s.o.forEach((t,j)=>row(`24-hr ${t}"+ odds`,g.o24[j],1));if(G.acc!=='day')s.o.forEach((t,j)=>row(`${G.acc==='48'?'48-hr':'Total'} ${t}"+ odds`,g.odds[j],1));
 const kh=Math.min(26,g.rows.length*rh/s.c.length);s.c.forEach((c,i)=>{const ky=top+(s.c.length-1-i)*kh;R(x,c,W-P-LG+10,ky,16,kh-1);T(x,s.l[i]+'"',W-P-LG+31,ky+kh/2,13,NAVY,{a:'left',w:600})});
 T(x,(G.k==='sn'?'Inches of snow at 10:1. ':'Inches of rain plus melted snow. ')+(g.all?`50 of ${g.total} members shown${G.sort==='big'?', biggest first':''}; means and odds use all, each ensemble equally. `:`${g.total} members. `)+'Run: '+g.use.map(m=>(g.all?A.nm(m)+' ':'')+D.models[m].run).join(', ')+'.',P,y+20,14,BLUE,{a:'left',w:600,max:W-2*P});
 T(x,'Individual model runs, not a forecast. Data: ECMWF, NOAA, Environment Canada, modified.',P,y+42,14,BLUE,{a:'left',w:600,max:W-2*P});return cv}
let gUrl=null,gTok=0;async function grid(){const t=++gTok;$('gSave').disabled=$('gCopy').disabled=true;await load();const E=A.every();if(G.m!=='ALL'&&!E.includes(G.m))G.m=E[0];
 const box=$('gM');box.replaceChildren(...['ALL',...E].map(m=>{const b=document.createElement('button');b.dataset.v=m;b.setAttribute('aria-pressed',m===G.m);b.textContent=m==='ALL'?'ALL':A.nm(m);if(A.intl(m)){const s=document.createElement('span');s.className='io';s.textContent='Internal only';b.append(' ',s)}return b}));
 const cv=drawGrid(1200,2),b=await blob(cv);if(t!==gTok)return;gBlob=b;$('gSave').disabled=$('gCopy').disabled=false;if(gUrl)URL.revokeObjectURL(gUrl);gUrl=URL.createObjectURL(b);$('gPic').src=gUrl;const g=gridData();
 $('gPic').alt=`${A.C().name}, ${G.m}: ${G.k==='sn'?'snow':'precipitation'} by member. Mean by the last day ${g.mean.at(-1)==null?'not available':A.amt(g.mean.at(-1),G.k)}.`}
/* ---------- graphics ---------- */
const SZ={tv:[1920,1080,'TV 1920 x 1080'],feed:[1080,1350,'Feed 1080 x 1350'],story:[1080,1920,'Story 1080 x 1920']};
let K='snow',ga=0,gb=6,h1='',h2='',gTok2=0,out={};
const rng=(m,k)=>{const a=A.C().m[m][k].map(r=>r.slice(ga,gb+1));return a.some(r=>r.includes(null))?null:a.map(sum)};
const sets=k=>A.ms().map(m=>rng(m,k)).filter(Boolean),od=(k,t)=>avg(sets(k).map(v=>A.odd(v,t))),Q=(k,f)=>A.q(A.pool(sets(k)),f);
const clim=k=>{const c=A.C().cl;if(!c)return [];return c.yrs.map(y=>y[k==='pr'?1:2].slice(ga,gb+1)).map(a=>{const g=a.filter(x=>x!=null);return a.length-g.length<=Math.floor(a.length*.15)?sum(g):null}).filter(x=>x!=null)};
const inch=(v,k)=>v==null?'–':k==='sn'?(v<.05?'0"':v<3?(+v.toFixed(1))+'"':Math.round(v)+'"'):v<.005?'0"':v<1?v.toFixed(2).replace(/^0/,'')+'"':v.toFixed(1)+'"';
const tmp=(k,i)=>A.q(A.pool(A.ms().map(m=>A.C().m[m][k].map(r=>r[i]).filter(x=>x!=null)).filter(v=>v.length)),.5);
function content(){const D=A.D(),c=A.C(),n=gb-ga+1,days=Array.from({length:n},(_,i)=>ga+i),wd=i=>A.fd(D.dates[i],{weekday:'long'}),per=n>1?`${A.fd(D.dates[ga])} – ${A.fd(D.dates[gb])}`:A.fd(D.dates[ga],{weekday:'long',month:'short',day:'numeric'}),o={sub:`${c.name} • ${per}`};
 const oddsOf=(k,list,word)=>{let i=0;while(i<list.length-3&&od(k,list[i+1])>=97)i++;while(i>0&&0)i--;if(od(k,list[i])==null)return null;return list.slice(i,i+3).map(t=>{const p=od(k,t),cl=clim(k);return {top:(t===.1&&k==='sn'?'Any snow':inch(t,k)+' or more'),big:A.pc(p),pct:p,low:cl.length>=18?`Normal: ${A.pc(A.odd(cl,t))}`:word}})};
 if(K==='snow'){o.title='Snow odds';o.cards=oddsOf('sn',od('sn',1)>=5?[1,3,6,12,18]:[.1,1,3],'');const p=od('sn',1);if(p!=null){o.h1=p>=70?'Snow is likely':p>=40?'Snow is possible':p>=15?'Low chance of snow':'Accumulating snow unlikely';o.h2=`${A.pc(p)} chance of 1" or more`}}
 if(K==='bb'||K==='rbb'){const k=K==='bb'?'sn':'pr',a=Q(k,.1),b=Q(k,.5),d=Q(k,.9);o.title=k==='sn'?'Snow: boom or bust':'Rain: boom or bust';if(b!=null){o.cards=[['Bust',a,'1 in 10 runs this low'],['Middle',b,'Half above, half below'],['Boom',d,'1 in 10 runs this high']].map(z=>({top:z[0],big:inch(z[1],k),low:z[2]}));const q=k==='sn'?'snow':'rain';o.h1=d<(k==='sn'?1:.25)?`Little ${q} in most model runs`:a<(k==='sn'?.5:.1)&&b>=(k==='sn'?1:.5)?`Big range on ${q}`:`Middle of the pack: ${inch(b,k)}`;o.h2=`8 in 10 model runs land between ${inch(a,k)} and ${inch(d,k)}`}}
 if(K==='rain'){o.title='Rain odds';o.cards=oddsOf('pr',od('pr',1)>=5?[.25,.5,1,2,3]:[.1,.25,.5],'');const p=od('pr',.25),a=Q('pr',.25),b=Q('pr',.75);if(p!=null){o.h1=p>=70?'Rain is likely':p>=40?'Rain is possible':p>=15?'Low chance of rain':'Mostly dry';o.h2=`Middle half of model runs: ${inch(a,'pr')} to ${inch(b,'pr')}`}}
 if(K==='trend'||K==='ext'){const H=days.map(i=>tmp('hi',i)),L=days.map(i=>tmp('lo',i)),N=c.cl?.nor;o.title=K==='trend'?'Temperature trend':'Warmest and coldest';o.tr={days,H,L,N:N&&days.map(i=>N[i])};
  const i=H.indexOf(Math.max(...H)),j=L.indexOf(Math.min(...L));if(N){const df=avg(H.map((v,q)=>v-N[days[q]][0]));o.h1=df>=3?'Milder than normal':df<=-3?'Colder than normal':'Close to normal';o.h2=`Highs average ${Math.abs(Math.round(df))}° ${df>=0?'above':'below'} normal`}else o.h1=`Warmest ${wd(days[i])}`;
  if(K==='ext')o.cards=[{top:'Warmest',strip:A.fd(D.dates[days[i]]),big:A.deg(H[i]),low:N?`Normal high: ${A.deg(N[days[i]][0])}`:'',c:NAVY},{top:'Coldest',strip:A.fd(D.dates[days[j]]),big:A.deg(L[j]),low:N?`Normal low: ${A.deg(N[days[j]][1])}`:'',c:BLUE}]}
 return o}
function paint(sz,o){const[W,H]=SZ[sz],cv=document.createElement('canvas');cv.width=W;cv.height=H;const x=cv.getContext('2d'),U=s=>String(s).toUpperCase(),tv=sz==='tv',k=Math.max(W/bg.width,H/bg.height);R(x,NAVY,0,0,W,H);x.drawImage(bg,(W-bg.width*k)/2,(H-bg.height*k)/2,bg.width*k,bg.height*k);
 const X=tv?82:40,w=W-2*X,y0=sz==='story'?230:40;let cy,cb,by,bh;
 if(tv){R(x,'#fff',X,33,w,139);x.drawImage(logo,X+30,41,123*logo.width/logo.height,123);T(x,U(o.title),X+520+(w-540)/2,86,66,NAVY,{max:w-580});T(x,U(o.sub),X+520+(w-540)/2,140,35,NAVY,{max:w-580});cy=200;cb=760;by=790;bh=150}
 else{const lh=118,lw=lh*logo.width/logo.height;R(x,'#fff',X,y0,w,310);x.drawImage(logo,(W-lw)/2,y0+18,lw,lh);T(x,U(o.title),W/2,y0+190,76,NAVY,{max:w-60});T(x,U(o.sub),W/2,y0+257,38,BLUE,{max:w-60});cy=y0+330;by=sz==='story'?1445:1125;bh=145;cb=by-20}
 if(o.cards){const n=o.cards.length,gp=tv?17:18;o.cards.forEach((c,i)=>{if(tv||n===2&&false){const cw=(w-gp*(n-1))/n,a=X+i*(cw+gp),m=a+cw/2;R(x,'#fff',a,cy,cw,cb-cy);R(x,c.c||NAVY,a,cy,cw,92);T(x,U(c.top),m,cy+47,50,'#fff',{max:cw-40});if(c.strip)T(x,U(c.strip),m,cy+140,40,BLUE,{max:cw-40});T(x,c.big,m,cy+(c.pct!=null?245:285),n===2?260:200,NAVY,{max:cw-50});
   if(c.pct!=null){R(x,GRAY,a+40,cy+385,cw-80,30);R(x,ICE,a+40,cy+385,(cw-80)*c.pct/100,30)}if(c.low)T(x,U(c.low),m,cy+485,34,BLUE,{max:cw-50})}
  else{const ch=(cb-cy-gp*(n-1))/n,a=cy+i*(ch+gp),lw=360;R(x,'#fff',X,a,w,ch);R(x,c.c||NAVY,X,a,lw,ch);T(x,U(c.top),X+lw/2,a+ch/2-(c.strip?24:0),52,'#fff',{max:lw-40});if(c.strip)T(x,U(c.strip),X+lw/2,a+ch/2+36,34,'#fff',{max:lw-40});const m=X+lw+(w-lw)/2,iw=w-lw-80;T(x,c.big,m,a+ch*(c.pct!=null?.36:.4),Math.min(170,ch*.55),NAVY,{max:iw});if(c.pct!=null){R(x,GRAY,X+lw+40,a+ch*.66,iw,24);R(x,ICE,X+lw+40,a+ch*.66,iw*c.pct/100,24)}if(c.low)T(x,U(c.low),m,a+ch*(c.pct!=null?.87:.78),32,BLUE,{max:iw})}})}
 else if(o.tr){const{days,H:hi,L:lo,N}=o.tr,D=A.D(),n=days.length,hh=cb-cy;R(x,'#fff',X,cy,w,hh);const cw=(w-60)/n,px=i=>X+30+cw*(i+.5),all=[...hi,...lo,...(N?N.flatMap(v=>[v[0],v[1]]):[])],mn=Math.min(...all),mx=Math.max(...all),t0=cy+(tv?135:165),t1=cb-(tv?145:165),py=v=>t1-(t1-t0)*(v-mn)/Math.max(1,mx-mn),z=Math.min(tv?54:50,cw*.52);
  const ln=(v,c,d)=>{x.strokeStyle=c;x.lineWidth=d?4:9;x.setLineDash(d?[14,10]:[]);x.lineJoin='round';x.beginPath();v.forEach((q,i)=>i?x.lineTo(px(i),py(q)):x.moveTo(px(i),py(q)));x.stroke();x.setLineDash([])};
  if(N){ln(N.map(v=>v[0]),GRAY,1);ln(N.map(v=>v[1]),GRAY,1)}ln(hi,NAVY);ln(lo,ICE);const ky=cy+(tv?32:40);[['HIGHS',NAVY],['LOWS',ICE],...(N?[['NORMAL',GRAY]]:[])].forEach((q,i)=>{const kx=X+36+i*(tv?210:205);R(x,q[1],kx,ky-5,48,i===2?5:10);T(x,q[0],kx+62,ky,28,NAVY,{a:'left'})});
  hi.forEach((v,i)=>{x.fillStyle=NAVY;x.beginPath();x.arc(px(i),py(v),11,0,7);x.fill();x.fillStyle=ICE;x.beginPath();x.arc(px(i),py(lo[i]),11,0,7);x.fill();const put=(s,X1,Y1,c)=>{x.font=`800 ${z}px ${F}`;x.lineWidth=10;x.strokeStyle='#fff';x.textAlign='center';x.textBaseline='middle';x.lineJoin='round';x.strokeText(s,X1,Y1+z*.04);T(x,s,X1,Y1,z,c)};put(A.deg(v),px(i),py(v)-z*.5-20,NAVY);put(A.deg(lo[i]),px(i),py(lo[i])+z*.5+20,BLUE);
   const d=D.dates[days[i]];T(x,U(A.fd(d,{weekday:'short'})),px(i),cb-58,Math.min(34,cw*.42),NAVY,{max:cw-4});T(x,A.md(d),px(i),cb-22,Math.min(27,cw*.36),BLUE,{max:cw-4})});
 }else{R(x,'#fff',X,cy,w,cb-cy);T(x,'NOT ENOUGH RUNS REACH THAT FAR',W/2,(cy+cb)/2,50,NAVY,{max:w-80})}
 const a=h1||o.h1||'',b=h2||o.h2||'';if(a||b){R(x,ICE,X,by,w,bh);R(x,NAVY,X+5,by+5,w-10,bh-10);if(a)T(x,U(a),W/2,by+bh*(b?.37:.5),tv?62:58,'#fff',{max:w-60});if(b)T(x,U(b),W/2,by+bh*(a?.75:.5),34,'#fff',{max:w-60})}
 const ms=A.ms(),f1=(K==='trend'||K==='ext'?'Middle of ':'Based on ')+ms.map(m=>A.nm(m)).join(', ')+' ensembles'+(K==='trend'&&o.tr?.N?' • Dashed: 1991–2020 normal':'')+(K==='snow'||K==='bb'?' • Snow at 10:1':K==='rain'||K==='rbb'?' • Includes melted snow':''),f2=`${A.runs(ms.map(m=>[m,A.D().models[m].run]))} • Data: ECMWF, NOAA, Environment Canada, modified • Forecast can change`,fy=by+bh+(tv?30:28);
 if(tv){T(x,f1,X,fy+6,25,'#fff',{a:'left',w:600,max:w});T(x,f2,X,fy+40,25,'#fff',{a:'left',w:600,max:w})}else{T(x,f1,W/2,fy,24,'#fff',{w:600,max:w});T(x,f2,W/2,fy+30,24,'#fff',{w:600,max:w})}return cv}
async function graphics(){const t=++gTok2,lock=v=>$('fOut').querySelectorAll('button').forEach(b=>b.disabled=v);lock(true);sayF('Drawing…');await load();const o=content();$('h1').placeholder=o.h1||'';$('h2').placeholder=o.h2||'';
 for(const s of Object.keys(SZ)){const b=await blob(paint(s,o));if(t!==gTok2)return;if(out[s])URL.revokeObjectURL(out[s].u);out[s]={b,u:URL.createObjectURL(b),n:`${A.C().name} ${o.title} ${A.D().dates[ga].slice(5)} to ${A.D().dates[gb].slice(5)} ${SZ[s][2]}.png`};const i=$('i-'+s);i.src=out[s].u;i.alt=`${o.title}, ${o.sub}. ${h1||o.h1||''}. ${h2||o.h2||''}`}lock(false);sayF('')}
/* ---------- controls ---------- */
const opts=(el,v)=>{const D=A.D();if(el.options.length!==D.dates.length)el.replaceChildren(...D.dates.map((d,i)=>new Option(A.fd(d),i)));el.value=v};
const sync=()=>{opts($('gA'),G.a);opts($('gB'),G.b);opts($('fA'),ga);opts($('fB'),gb)};
const press=(el,v)=>el.querySelectorAll('button').forEach(b=>b.setAttribute('aria-pressed',b.dataset.v===v));
const tabs=(id,f)=>$(id).addEventListener('click',e=>{const b=e.target.closest('button');if(b){f(b.dataset.v);press($(id),b.dataset.v)}});
let tm;const soon=()=>{clearTimeout(tm);tm=setTimeout(graphics,200)};
tabs('gM',v=>{G.m=v;if(v==='ALL'){G.sort='big';press($('gS'),'big')}grid()});tabs('gV',v=>{G.k=v;grid()});tabs('gC',v=>{G.acc=v;grid()});tabs('gS',v=>{G.sort=v;grid()});
for(const[i,w]of[['gA','a'],['gB','b']])$(i).addEventListener('change',e=>{G[w]=+e.target.value;if(G.b<G.a)w==='a'?G.b=G.a:G.a=G.b;sync();grid()});
$('fA').addEventListener('change',e=>{ga=+e.target.value;if(gb<ga)gb=ga;sync();graphics()});$('fB').addEventListener('change',e=>{gb=+e.target.value;if(gb<ga)ga=gb;sync();graphics()});
tabs('gK',v=>{K=v;h1=h2='';$('h1').value=$('h2').value='';graphics()});
$('h1').addEventListener('input',e=>{h1=e.target.value.trim();soon()});$('h2').addEventListener('input',e=>{h2=e.target.value.trim();soon()});
const sayG=t=>{$('gMsg').textContent=t},sayF=t=>{$('fMsg').textContent=t};
$('gSave').addEventListener('click',()=>gBlob&&save(gBlob,`${A.C().name} ${G.m} ${G.k==='sn'?'snow':'precip'} grid ${A.D().updated_iso.slice(0,10)}.png`,sayG));
const copy=async(b,say)=>{try{await navigator.clipboard.write([new ClipboardItem({'image/png':b})]);say('Copied. Paste it into a text, email or document.')}catch(e){say('This app did not allow the copy. Press and hold the picture (or right-click it) instead.')}};
$('gCopy').addEventListener('click',()=>gBlob&&copy(gBlob,sayG));
$('fOut').addEventListener('click',e=>{const b=e.target.closest('button');if(!b||!out[b.dataset.s])return;b.dataset.a==='copy'?copy(out[b.dataset.s].b,sayF):save(out[b.dataset.s].b,out[b.dataset.s].n,sayF)});
window.studio=()=>{const n=A.D().dates.length-1;G.b=Math.min(G.b,n);gb=Math.min(gb,n);sync();grid().catch(()=>sayG('The grid could not be drawn. Try reloading.'));graphics().catch(()=>sayF('The graphics could not be drawn. Try reloading.'))};
window.studioPeriod=(a,b)=>{ga=a;gb=b;sync();soon()};
if(A.D())window.studio();
}
