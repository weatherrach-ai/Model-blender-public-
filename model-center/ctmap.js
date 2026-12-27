/* CT close-up map for the Connecticut Model Center.
   ctmap.json holds member-by-member daily snow and precipitation on a 0.25 degree grid (built by tools/model-center/ctmap.py).
   Town numbers start as the blend's value. Typing over one changes the label and bends the colors to match. */
{
const $=i=>document.getElementById(i),A=window.CT,NAVY='#022E67',BLUE='#285DA3',ICE='#59C8FF',F='PN,"Proxima Nova",system-ui,sans-serif',say=t=>{$('cmMsg').textContent=t};
/* lon/lat to basemap pixels: projective fit to 05_connecticut_close from her Basemaps repo */
const MU=[-72.74598257383484,45.58912906387735],P=[[591.1950007034916,1.9084694011581835,.0032515351138717266],[100.17970812435033,-497.04798286389195,.10364603745529377],[929.2988222155964,612.8613750272591,1]];
const merc=a=>180/Math.PI*Math.log(Math.tan(Math.PI/4+a*Math.PI/360)),unm=y=>(Math.atan(Math.exp(y*Math.PI/180))-Math.PI/4)*360/Math.PI;
const px=(lon,lat)=>{const v=[lon-MU[0],merc(lat)-MU[1],1],r=[0,1,2].map(j=>v[0]*P[0][j]+v[1]*P[1][j]+v[2]*P[2][j]);return [r[0]/r[2],r[1]/r[2]]};
const INV=(m=>{const[a,b,c]=m[0],[d,e,f]=m[1],[g,h,i]=m[2],D=a*(e*i-f*h)-b*(d*i-f*g)+c*(d*h-e*g);return [[e*i-f*h,c*h-b*i,b*f-c*e],[f*g-d*i,a*i-c*g,c*d-a*f],[d*h-e*g,b*g-a*h,a*e-b*d]].map(r=>r.map(x=>x/D))})(P);
const geo=(x,y)=>{const r=[0,1,2].map(j=>x*INV[0][j]+y*INV[1][j]+INV[2][j]);return [r[0]/r[2]+MU[0],unm(r[1]/r[2]+MU[1])]};
/* town, lat, lon, where its tag is centered on the basemap, shown at first */
const TOWNS=[['Norfolk',41.99,-73.20,652,262,1],['Windsor Locks',41.93,-72.63,1008,252,1],['Hartford',41.766,-72.673,962,365,1],['Putnam',41.915,-71.909,1372,296,1],['Torrington',41.80,-73.12,668,392,0],['Storrs',41.808,-72.249,1185,345,1],['Waterbury',41.558,-73.051,726,522,1],['Middletown',41.562,-72.651,1030,540,0],['Danbury',41.395,-73.454,520,640,1],['Norwich',41.524,-72.076,1310,575,0],['New Haven',41.308,-72.928,842,706,1],['New London',41.356,-72.10,1322,668,1],['Old Saybrook',41.292,-72.376,1150,770,0],['Bridgeport',41.18,-73.19,700,850,1],['Stamford',41.053,-73.539,440,935,1]];
const SNOW={t:[.1,1,2,3,4,5,6,8,10,12,18,24],c:['#dbdbdb','#bcd2ff','#97d3fb','#50a5f5','#2883f1','#1464d3','#3e0291','#850289','#f51485','#fd5eaf','#dbabd4','#99f7f7'],l:['0.1"','1"','2"','3"','4"','5"','6"','8"','10"','12"','18"','24"+'],h:['SNOW','INCHES']};
/* rain: same colors as the NBM rain card in her blender. Quarter-inch steps from 1" to 7", labels only on the main amounts */
const RAIN=(()=>{const key=[[.1,'#c5eec0'],[.25,'#8fd694'],[.5,'#3fae49'],[.75,'#1d7a34'],[1,'#f3d23c'],[1.5,'#f39a2b'],[2,'#e2542a'],[3,'#b01426'],[3.5,'#74102f'],[4,'#e667c0'],[4.5,'#be3bb0'],[5,'#8f45d1'],[5.5,'#5a2ca0'],[6,'#3a1a72'],[6.5,'#8f86e0'],[7,'#c3bdf5'],[8,'#f1eeff']],t=[.1,.25,.5,.75],tick={.1:'.10"',1:'1"',2:'2"',3:'3"',4:'4"',5:'5"',6:'6"',7:'7"+'};
 for(let v=1;v<7;v+=.25)t.push(v);t.push(7,8);
 const mix=(p,q,u)=>'#'+[1,3,5].map(i=>Math.round(parseInt(p.slice(i,i+2),16)*(1-u)+parseInt(q.slice(i,i+2),16)*u).toString(16).padStart(2,'0')).join('');
 const c=t.map(v=>{let i=0;while(i<key.length-2&&key[i+1][0]<=v)i++;return mix(key[i][1],key[i+1][1],Math.min(1,(v-key[i][0])/(key[i+1][0]-key[i][0])))});
 return {t,c,l:t.map(v=>tick[v]||''),h:['RAIN','INCHES'],bar:1}})();
const ODDS={t:[10,30,50,70,90],c:['#bfe3fb','#7cc0f2','#3f86dd','#2f4fb8','#3e0291'],l:['10%','30%','50%','70%','90%'],h:['CHANCE','PERCENT']};
const SZ={tv:[1920,1080,'TV 1920 x 1080'],feed:[1080,1350,'Feed 1080 x 1350'],story:[1080,1920,'Story 1080 x 1920']};
let M,V,bg,logo,base,top,land,k='sn',th=1,a=0,b=6,edit={},tok=0,out={},on=new Set(TOWNS.filter(t=>t[5]).map(t=>t[0]));
try{const s=JSON.parse(localStorage.getItem('ct-map-towns'));if(Array.isArray(s)&&s.length)on=new Set(s)}catch(e){}
/* save through the browser's own download */
const dl={save:async({filename,data})=>{const u=URL.createObjectURL(data),a=document.createElement('a');a.href=u;a.download=filename;document.body.append(a);a.click();a.remove();setTimeout(()=>URL.revokeObjectURL(u),6e4)}};
const img=u=>new Promise((ok,no)=>{const i=new Image();i.onload=()=>ok(i);i.onerror=()=>no(Error(u));i.src=u});
async function load(){const r=await fetch('ctmap.json',{cache:'no-store'});M=await r.json();
 const z=Uint8Array.from(atob(M.deflate),c=>c.charCodeAt(0)),u=new Uint8Array(await new Response(new Blob([z]).stream().pipeThrough(new DecompressionStream('deflate'))).arrayBuffer()),n=u.length/2;V=new Uint16Array(n);for(let i=0;i<n;i++)V[i]=u[i]|u[i+n]<<8;delete M.deflate;
 [bg,logo,base,top,land]=await Promise.all(['bg_tv.jpg','logo.png','ct_base.jpg','ct_top.webp','ct_land.webp'].map(img));await Promise.all([document.fonts.load('800 40px PN'),document.fonts.load('600 40px PN')])}
/* ---------- blend: every ensemble counts equally ---------- */
let used=[];
function blend(){const g=M.grid,np=g.nx*g.ny,nd=M.dates.length,v=k==='pr'?1:0,o=new Float64Array(np);used=[];
 for(const m of M.models){const f=new Float64Array(np);let ok=true;
  for(let p=0;p<np&&ok;p++){let s=0;for(let e=0;e<m.n&&ok;e++){let t=0;for(let d=a;d<=b;d++){const q=V[m.at+((v*m.n+e)*nd+d)*np+p];if(q===65535){ok=false;break}t+=q}s+=k==='od'?(t>=th*100-.5?100:0):t/100}f[p]=s/m.n}
  if(ok){used.push(m);f.forEach((x,p)=>o[p]+=x)}}
 return used.length?o.map(x=>x/used.length):null}
/* bilinear, leaning on land points so the shoreline does not read the Sound */
function at(f,lon,lat){const g=M.grid,x=Math.max(0,Math.min(g.nx-1.001,(lon-g.lon0)/g.d)),y=Math.max(0,Math.min(g.ny-1.001,(lat-g.lat0)/g.d)),i=x|0,j=y|0,u=x-i,w=y-j;let s=0,t=0;
 for(const[q,c]of[[j*g.nx+i,(1-u)*(1-w)],[j*g.nx+i+1,u*(1-w)],[(j+1)*g.nx+i,(1-u)*w],[(j+1)*g.nx+i+1,u*w]]){const z=c*M.land[q];s+=z*f[q];t+=z}return s/t}
const fmt=v=>k==='od'?(v>0&&v<1?'<1%':Math.round(v)+'%'):k==='sn'?(v<.05?'0"':v<9.95?+v.toFixed(1)+'"':Math.round(v)+'"'):v<.005?'0"':v<1?v.toFixed(2).replace(/^0/,'')+'"':v.toFixed(1)+'"';
/* what she typed, as a number for the colors: "2-4" is 3, "T" is a trace */
const parse=s=>{if(/^\s*t(race)?\s*$/i.test(s))return k==='od'?null:.05;const n=(s.match(/\d*\.?\d+/g)||[]).map(Number);return n.length?(n.length>1?(n[0]+n[1])/2:n[0]):null};
const unit=s=>{s=s.trim().replace(/-/g,'–');return /^[<>]?[\d.–+ ]+$/.test(s)?s+(k==='od'?'%':'"'):s};
let field=null,vals={};
function compute(){field=blend();vals={};if(field)for(const t of TOWNS)vals[t[0]]=Math.max(0,at(field,t[2],t[1]))}
function bend(){/* edits shift the colors: exact at each shown town, fading between them */
 const T=TOWNS.filter(t=>on.has(t[0])).map(t=>{const p=edit[t[0]]?parse(edit[t[0]]):null;return {x:px(t[2],t[1]),d:p==null?0:p-vals[t[0]]}});if(!T.some(t=>t.d))return null;
 return (x,y)=>{let s=0,w=0;for(const t of T){const q=1/(((x-t.x[0])**2+(y-t.x[1])**2)**1.5+1);s+=q*t.d;w+=q}return s/w}}
/* ---------- colored layer, basemap size ---------- */
function layer(S){const W=240,H=135,f=new Float32Array(W*H),B=bend();for(let j=0;j<H;j++)for(let i=0;i<W;i++){const x=(i+.5)*8,y=(j+.5)*8,[lo,la]=geo(x,y);f[j*W+i]=Math.max(0,at(field,lo,la)+(B?B(x,y):0))}
 for(let n=0;n<3;n++){const c=f.slice();for(let j=0;j<H;j++)for(let i=0;i<W;i++){let s=0,w=0;for(let q=-2;q<=2;q++)for(let r=-2;r<=2;r++){const J=j+q,I=i+r;if(J>=0&&J<H&&I>=0&&I<W){s+=c[J*W+I];w++}}f[j*W+i]=s/w}}
 const w=960,h=540,cv=document.createElement('canvas');cv.width=w;cv.height=h;const x=cv.getContext('2d'),D=x.createImageData(w,h),C=S.c.map(c=>[1,3,5].map(i=>parseInt(c.slice(i,i+2),16)));
 for(let j=0;j<h;j++){const y=Math.max(0,Math.min(H-1.001,(j+.5)/4-.5)),J=y|0,v=y-J;for(let i=0;i<w;i++){const X=Math.max(0,Math.min(W-1.001,(i+.5)/4-.5)),I=X|0,u=X-I,q=J*W+I,z=(f[q]*(1-u)+f[q+1]*u)*(1-v)+(f[q+W]*(1-u)+f[q+W+1]*u)*v;let n=-1;while(n+1<S.t.length&&z>=S.t[n+1])n++;if(n>=0){const o=(j*w+i)*4;D.data[o]=C[n][0];D.data[o+1]=C[n][1];D.data[o+2]=C[n][2];D.data[o+3]=255}}}
 x.putImageData(D,0,0);const L=document.createElement('canvas');L.width=1920;L.height=1080;const y=L.getContext('2d');y.drawImage(cv,0,0,1920,1080);
 const m=document.createElement('canvas');m.width=1920;m.height=1080;const mx=m.getContext('2d',{willReadFrequently:true});mx.drawImage(land,0,0);const md=mx.getImageData(0,0,1920,1080);for(let i=0;i<md.data.length;i+=4)md.data[i+3]=md.data[i];mx.putImageData(md,0,0);y.globalCompositeOperation='destination-in';y.drawImage(m,0,0);return L}
/* ---------- drawing ---------- */
const T=(x,s,X,Y,z,c,o={})=>{s=String(s);const w=o.w||800;x.font=`${w} ${z}px ${F}`;while(o.max&&z>12&&x.measureText(s).width>o.max){z-=1;x.font=`${w} ${z}px ${F}`}x.fillStyle=c;x.textAlign=o.a||'center';x.textBaseline='middle';x.fillText(s,X,Y+z*.04)};
const R=(x,c,X,Y,W,H)=>{x.fillStyle=c;x.fillRect(X,Y,W,H)},U=s=>String(s).toUpperCase();
const day=(d,o)=>A.fd(d,o),per=()=>{const o={weekday:'long',month:'numeric',day:'numeric'},s=day(M.dates[a],o).replace(',','');return a===b?s:s+' – '+day(M.dates[b],o).replace(',','')};
const auto=()=>k==='sn'?'Snowfall forecast':k==='pr'?'Rain forecast':`Chance of ${th}"+ snow`;
function paint(sz,L,S){const[W,H]=SZ[sz],tv=sz==='tv',cv=document.createElement('canvas');cv.width=W;cv.height=H;const x=cv.getContext('2d'),q=Math.max(W/bg.width,H/bg.height);R(x,NAVY,0,0,W,H);x.drawImage(bg,(W-bg.width*q)/2,(H-bg.height*q)/2,bg.width*q,bg.height*q);
 const t=$('cmT').value.trim()||auto(),s=$('cmS').value.trim()||per();let mx,my,mw,mh,cx,cy,z;
 if(tv){R(x,'#fff',82,33,1756,139);x.drawImage(logo,112,41,123*logo.width/logo.height,123);T(x,U(t),1230,86,66,NAVY,{max:1160});T(x,U(s),1230,140,35,BLUE,{max:1160});mx=82;my=194;mw=1476;mh=812;z=.985;cx=905;cy=566}
 else{const y0=sz==='story'?230:40,lh=118,lw=lh*logo.width/logo.height;R(x,'#fff',40,y0,1000,310);x.drawImage(logo,(W-lw)/2,y0+18,lw,lh);T(x,U(t),W/2,y0+190,76,NAVY,{max:940});T(x,U(s),W/2,y0+257,38,BLUE,{max:940});mx=40;my=y0+330;mw=1000;mh=sz==='story'?880:780;z=sz==='story'?.82:.78;cx=908;cy=sz==='story'?543:566}
 const sx=cx-mw/z/2,sy=Math.max(0,Math.min(1080-mh/z,cy-mh/z/2)),sw=mw/z,sh=mh/z;
 R(x,ICE,mx-4,my-4,mw+8,mh+8);x.drawImage(base,sx,sy,sw,sh,mx,my,mw,mh);x.globalAlpha=.86;x.drawImage(L,sx,sy,sw,sh,mx,my,mw,mh);x.globalAlpha=1;x.drawImage(top,sx,sy,sw,sh,mx,my,mw,mh);
 const ns=tv?25:24,vs=tv?44:44;for(const n of TOWNS){if(!on.has(n[0]))continue;const e=edit[n[0]],v=e?unit(e):fmt(vals[n[0]]);x.font=`800 ${ns}px ${F}`;const w1=x.measureText(U(n[0])).width+20;x.font=`800 ${vs}px ${F}`;const w2=x.measureText(v).width+26,w=Math.max(w1,w2),X=Math.max(mx+w/2+6,Math.min(mx+mw-w/2-6,mx+(n[3]-sx)*z)),Y=Math.max(my+46,Math.min(my+mh-46,my+(n[4]-sy)*z));
  R(x,NAVY,X-w1/2,Y-42,w1,33);T(x,U(n[0]),X,Y-25,ns,'#fff');R(x,ICE,X-w2/2,Y-9,w2,52);R(x,'#fff',X-w2/2+3,Y-6,w2-6,46);T(x,v,X,Y+18,vs,NAVY)}
 const n=S.t.length;if(tv){const lx=1580,lw=258;R(x,NAVY,lx,my-4,lw,96);T(x,S.h[0],lx+lw/2,my+30,38,'#fff',{max:lw-20});T(x,S.h[1],lx+lw/2,my+68,30,ICE,{max:lw-20});R(x,'#fff',lx,my+92,lw,mh-88);const r=(mh-112)/Math.max(n,7);if(S.bar){const y0=my+104;R(x,'#8b9bb5',lx+22,y0-2,98,n*r+4);for(let i=0;i<n;i++){const y=y0+(n-1-i)*r;R(x,S.c[i],lx+24,y,94,r+(i?.6:0));if(S.l[i]){R(x,NAVY,lx+118,y+r-1.5,12,3);T(x,S.l[i],lx+138,Math.min(y+r,y0+n*r-14),40,NAVY,{a:'left',max:lw-146})}}}else for(let i=0;i<n;i++){const y=my+104+(Math.max(n,7)-n)*r/2+(n-1-i)*r;R(x,'#8b9bb5',lx+22,y+3,98,r-6);R(x,S.c[i],lx+24,y+5,94,r-10);T(x,S.l[i],lx+136,y+r/2,Math.min(40,r*.72),NAVY,{a:'left',max:lw-146})}}
 else{const y=my+mh+14,h=96;R(x,'#fff',40,y,1000,h);const c=960/n;if(S.bar){R(x,'#8b9bb5',58,y+10,964,42);for(let i=0;i<n;i++)R(x,S.c[i],60+i*c,y+12,c+(i<n-1?.6:0),38);for(let i=0;i<n;i++)if(S.l[i]){R(x,NAVY,60+i*c-(i?1.5:0),y+50,3,8);T(x,S.l[i],60+i*c+(i?0:-2),y+75,32,NAVY,{a:i?'center':'left'})}}else for(let i=0;i<n;i++){R(x,'#8b9bb5',60+i*c+1,y+12,c-2,38);R(x,S.c[i],60+i*c+2,y+13,c-4,36);T(x,S.l[i],60+(i+.5)*c,y+72,Math.min(34,c*.4),NAVY,{max:c-4})}}
 const src='Data: ECMWF, NOAA, Environment Canada, modified',fy=tv?1042:my+mh+136;T(x,src,tv?82:W/2,fy,24,'#fff',{a:tv?'left':'center',w:600});return cv}
const blob=c=>new Promise(r=>c.toBlob(r,'image/png'));
async function draw(){const t=++tok,lock=v=>$('cmOut').querySelectorAll('button').forEach(b=>b.disabled=v);lock(true);
 if(!field){$('cmOut').hidden=true;say('The models do not reach that far. Pick earlier days.');return}$('cmOut').hidden=false;
 const S=k==='sn'?SNOW:k==='pr'?RAIN:ODDS,L=layer(S);for(const s of Object.keys(SZ)){const B=await blob(paint(s,L,S));if(t!==tok)return;if(out[s])URL.revokeObjectURL(out[s].u);out[s]={b:B,u:URL.createObjectURL(B),n:`CT ${auto()} ${M.dates[a].slice(5)} to ${M.dates[b].slice(5)} ${SZ[s][2]}.png`.replace(/"\+/g,' inch').replace(/[^A-Za-z0-9 ._-]/g,'')};const i=$('cm-'+s);i.src=out[s].u;i.alt=`${auto()} map of Connecticut, ${per()}. `+TOWNS.filter(q=>on.has(q[0])).map(q=>`${q[0]} ${edit[q[0]]?unit(edit[q[0]]):fmt(vals[q[0]])}`).join(', ')}
 lock(false);say('')}
/* ---------- controls ---------- */
function towns(){$('cmTowns').replaceChildren(...TOWNS.map((t,i)=>{const r=document.createElement('div'),l=document.createElement('label'),c=document.createElement('input'),n=document.createElement('input');r.className='cmt';c.type='checkbox';c.checked=on.has(t[0]);c.id='cmc'+i;l.append(c,' '+t[0]);n.id='cmv'+i;n.value=edit[t[0]]||'';n.placeholder=field?fmt(vals[t[0]]):'–';n.maxLength=9;n.autocomplete='off';n.setAttribute('aria-label',`${t[0]} amount`);n.disabled=!c.checked;if(n.value)r.classList.add('ed');
  c.addEventListener('change',()=>{c.checked?on.add(t[0]):on.delete(t[0]);n.disabled=!c.checked;try{localStorage.setItem('ct-map-towns',JSON.stringify([...on]))}catch(e){}soon()});
  n.addEventListener('input',()=>{const v=n.value.trim();v?edit[t[0]]=v:delete edit[t[0]];r.classList.toggle('ed',!!v);$('cmR').disabled=!Object.keys(edit).length;soon()});r.append(l,n);return r}));$('cmR').disabled=!Object.keys(edit).length}
let tm;const soon=()=>{clearTimeout(tm);tm=setTimeout(()=>draw().catch(fail),250)},fail=e=>{console.error(e);say('The map could not be drawn. Try reloading the page.')};
function change(msg){const had=Object.keys(edit).length;edit={};compute();$('cmT').placeholder=auto();$('cmS').placeholder=per();$('cmI').textContent=used.length?`Average of the ${used.map(m=>A.nm(m.name)).join(', ')} ensembles, each counted equally. ${A.runs(used.map(m=>[m.name,m.run]),1)}, map data updated ${M.updated}.`+(used.length<M.models.length?` ${M.models.filter(m=>!used.includes(m)).map(m=>A.nm(m.name)).join(', ')} does not reach the last day picked.`:'')+(k==='pr'?' Includes melted snow.':' Snow at 10:1.'):'';towns();draw().then(()=>{if(had)say('Your typed numbers were cleared because the map or the days changed.')}).catch(fail)}
const sync=()=>{for(const[i,v]of[['cmA',a],['cmB',b]]){const e=$(i);if(e.options.length!==M.dates.length)e.replaceChildren(...M.dates.map((d,j)=>new Option(A.fd(d),j)));e.value=v}};
const press=(el,v)=>el.querySelectorAll('button').forEach(b=>b.setAttribute('aria-pressed',b.dataset.v===v));
$('cmK').addEventListener('click',e=>{const q=e.target.closest('button');if(!q||!M)return;const[n,h]=q.dataset.v.split('-');k=n;if(h)th=+h;$('cmT').value='';press($('cmK'),q.dataset.v);change()});
$('cmA').addEventListener('change',e=>{a=+e.target.value;if(b<a)b=a;sync();change()});$('cmB').addEventListener('change',e=>{b=+e.target.value;if(b<a)a=b;sync();change()});
for(const i of['cmT','cmS'])$(i).addEventListener('input',()=>M&&soon());$('cmR').addEventListener('click',()=>{edit={};towns();draw().catch(fail)});
$('cmOut').addEventListener('click',async e=>{const q=e.target.closest('button'),o=q&&out[q.dataset.s];if(!o)return;
 if(q.dataset.a){try{await navigator.clipboard.write([new ClipboardItem({'image/png':o.b})]);say('Copied. Paste it into a text, email or document.')}catch(x){say('This app did not allow the copy. Press and hold the picture (or right-click it) instead.')}return}
 try{if(!dl)throw 0;await dl.save({filename:o.n,data:o.b});say('Saved '+o.n)}catch(x){say('Press and hold the picture (or right-click it) to save it.')}});
/* follow the days picked at the top of the page */
const was=window.studioPeriod;let pt;window.studioPeriod=(x,y)=>{was?.(x,y);if(!M)return;const D=A.D().dates,i=M.dates.indexOf(D[x]),j=M.dates.indexOf(D[y]);if(i<0||j<0)return;clearTimeout(pt);pt=setTimeout(()=>{if(i===a&&j===b)return;a=i;b=j;sync();change()},300)};
say('Loading the map');load().then(()=>{sync();change()}).catch(e=>{console.error(e);$('cmOut').hidden=true;say('The map data did not load. Try reloading the page.')});
}
