/* Original 160×96 pixel assets. Integer coordinates, nearest-neighbor integer scaling. */
window.PixelShop=(()=>{
const W=160,H=96,palette={g:'#387b4a',G:'#73a955',r:'#db4e5c',R:'#c5433b',Y:'#ffdb7e',W:'#fff8df',B:'#80b9d0',C:'#ebd783',c:'#b69c61',D:'#b8d3cc'};
const sprites={strawberry:['..ggg...','.ggGgg..','..rrrr..','.rYrrr..','rYrrYrr.','rrrYrrr.','.rrrrr..','..rrr...'],milk:['..CCCC..','..cCCc..','.WWWWW..','.WBWWW..','.WBBWW..','.WBBWW..','.WWWWW..','.DDDDD..'],tomato:['...gg...','..gGgg..','.RRRRR..','RrRRRRR.','RrrRRRR.','RRRRRRR.','.RRRRR..','..RRR...']};
let active=null;window.pixelAnimationEvents=window.pixelAnimationEvents||[];
function sprite(c,name,x,y,scale=1){scale=Math.max(1,Math.floor(scale));const asset=sprites[name]||sprites.strawberry;asset.forEach((row,j)=>[...row].forEach((v,i)=>{if(v!=='.'){c.fillStyle=palette[v];c.fillRect(Math.round(x)+i*scale,Math.round(y)+j*scale,scale,scale)}}));}
const icons={};function icon(name){if(icons[name])return icons[name];const cv=document.createElement('canvas');cv.width=12;cv.height=12;sprite(cv.getContext('2d'),name,2,2);return icons[name]=cv.toDataURL();}
function draw(c,model,progress=1,time=0){
const R=(x,y,w,h,color)=>{c.fillStyle=color;c.fillRect(Math.round(x),Math.round(y),w,h)},L=(pts,color)=>pts.forEach(([x,y,w,h])=>R(x,y,w,h,color));
const e=model.event,anim=!!e&&progress<1,ap=e?.arrival?Math.min(1,progress*4):1,sp=e?.sold?Math.max(0,Math.min(1,(progress-.25)/.65)):1;
const graphicStock=e?Math.max(0,Math.round(e.opening+e.arrival*ap-e.sold*sp)):model.stock;
c.clearRect(0,0,W,H);R(0,0,160,96,'#d9eee8');R(0,42,160,54,'#b5d0a0');R(0,46,160,50,'#bcd6a6');
// Clouds, sun, windmill and pixelated distant hills.
R(19,11,8,8,'#f3d78b');L([[6,18,17,3],[10,15,8,3],[123,10,21,3],[129,7,8,3]],'#f5faf0');
L([[0,38,16,6],[9,33,15,12],[25,39,17,7],[124,34,16,10],[136,30,15,16],[148,38,12,8]],'#a6c8a0');
R(141,24,2,22,'#91b08d');R(138,26,8,2,'#fcf4cf');R(141,23,2,8,'#fcf4cf');
// Raised garden island and cobbled storefront path.
L([[8,61,144,23],[16,54,127,36],[25,50,111,44]],'#9cb980');L([[8,61,144,20],[16,54,127,33],[25,50,111,41]],'#c9dcaa');
L([[14,73,134,8],[25,69,116,20],[41,65,79,26]],'#c5b58b');L([[16,72,130,6],[27,68,112,18],[43,65,75,23]],'#dfd0aa');
for(let i=0;i<7;i++){R(59+i*7,78+(i%2)*3,6,3,'#f2e4c1');R(60+i*7,81+(i%2)*3,5,1,'#c9bc94');}
// Trees use block clusters, no rounded vector shapes or pixel filters.
function tree(x,y,small=false){const s=small?1:2;R(x+3*s,y+8*s,2*s,12*s,'#a79161');L([[x+2*s,y,5*s,3*s],[x,y+3*s,9*s,7*s],[x+1*s,y+10*s,7*s,3*s]],'#6f9e63');L([[x+3*s,y+1*s,4*s,2*s],[x+1*s,y+3*s,5*s,6*s],[x+2*s,y+9*s,4*s,2*s]],'#91ba76');R(x+2*s,y+5*s,1*s,1*s,'#ebc86c');R(x+6*s,y+8*s,1*s,1*s,'#e5c66c');}
tree(17,29);tree(137,34);tree(4,53,true);tree(148,60,true);
// Shop wall, roof tiles and striped awning.
R(40,34,73,39,'#f4e6bc');R(113,34,12,35,'#c7cea4');R(42,72,71,3,'#a9a479');R(113,69,12,4,'#adb28c');
L([[37,31,80,4],[40,27,74,4],[43,23,68,4],[46,19,62,4]],'#245c4d');L([[42,27,71,3],[45,23,65,3],[48,20,59,2]],'#3e8568');
for(let i=0;i<8;i++){R(49+i*7,22,2,3,'#559779');R(46+i*8,26,2,3,'#57967a');}
R(46,34,61,9,'#e1bf6e');R(48,35,57,6,'#f8dda0');
// Small Latin sign is drawn in pixels; readable Chinese lives in DOM nearby.
const glyphs={X:['101','101','010','101','101'],I:['111','010','010','010','111'],A:['010','101','111','101','101'],O:['010','101','101','101','010'],M:['101','111','111','101','101'],N:['101','111','111','111','101']};
let gx=57;for(const letter of 'XIAOMAN'){glyphs[letter].forEach((row,y)=>[...row].forEach((v,x)=>{if(v==='1')R(gx+x,36+y,1,1,'#526442')}));gx+=5;}
R(44,46,35,24,'#557d64');R(47,48,29,20,'#d2e4ba');R(47,56,29,2,'#789d77');R(47,66,29,2,'#789d77');
const group=Math.max(10,Math.ceil(model.initial/8));const packs=Math.min(8,Math.ceil(graphicStock/group));for(let i=0;i<packs;i++)sprite(c,model.sprite,48+(i%4)*7,49+Math.floor(i/4)*10,.75);
R(87,46,20,28,'#46725d');R(90,48,14,16,'#b8d4b7');R(90,66,14,5,'#799e7c');R(102,64,1,2,'#f0d584');R(92,54,10,5,model.closed?'#d8b67b':'#f6df9c');R(94,56,6,1,'#7c915b');
R(116,45,6,12,'#638e76');R(117,46,4,9,'#accba9');R(116,60,6,4,'#b6ac79');
for(let i=0;i<12;i++){R(37+i*7,43,7,5,i%2?'#d16f56':'#f9ecc9');R(37+i*7,48,7,2,i%2?'#bc634d':'#e5dab5');R(38+i*7,50,5,1,i%2?'#bc634d':'#e5dab5');}
// Exact stock is exposed in DOM; crate groups reflect the real inventory.
function crate(x,y,goods=true){R(x,y,12,8,'#bd8f57');R(x+1,y+1,10,2,'#e3bd79');R(x+1,y+5,10,1,'#d4ac6a');R(x+3,y+2,1,5,'#9f7848');R(x+8,y+2,1,5,'#9f7848');if(goods)sprite(c,model.sprite,x+3,y-5,.75);}
const crates=Math.min(4,Math.ceil(graphicStock/(group*2)));if(!crates)crate(31,72,false);for(let i=0;i<crates;i++)crate(31+i*11,72+(i%2)*4,true);
// Characters are 8×14 game sprites and walk only on actual sale events.
function person(x,y,coat,walking=false){R(x,y+14,9,2,'#aeb58a');R(x+2,y,5,5,'#e8bf8a');R(x+1,y-1,6,2,'#66583d');R(x+2,y+2,1,1,'#5d6440');R(x+5,y+2,1,1,'#5d6440');R(x+1,y+5,7,6,coat);R(x+2,y+6,4,5,'#f0d8a2');R(x,y+6,1,5,'#e6bf91');R(x+8,y+6,1,5,'#e6bf91');const step=walking?Math.floor(time/110)%2:0;R(x+1,y+11,2,3+step,'#526a55');R(x+5,y+11,2,4-step,'#526a55');}
person(99,68,'#6e9a6a');R(99,65,10,2,'#e2c66e');R(101,63,6,2,'#edcf77');
let customerX=69;if(anim&&e.sold)customerX=34+Math.round(progress*65);if(!model.closed||anim)person(customerX,75,'#d48c70',anim&&!!e.sold);
// Delivery cargo and movement come only from actual arrivals/pipeline.
const truckX=anim&&e.arrival?Math.round(155-30*progress):125;
R(truckX-2,82,29,2,'#a7b183');R(truckX,70,18,11,'#e6c579');R(truckX+1,71,16,3,'#f2d88b');R(truckX+18,74,8,7,'#ca7d59');R(truckX+19,74,5,4,'#98b7ab');R(truckX+25,78,2,3,'#e9c976');R(truckX+3,80,5,4,'#485a4b');R(truckX+19,80,5,4,'#485a4b');R(truckX+4,81,2,2,'#b8c49e');R(truckX+20,81,2,2,'#b8c49e');
for(let i=0;i<Math.min(4,Math.ceil(model.pipeline/group));i++){R(truckX+2+(i%2)*6,65-Math.floor(i/2)*5,5,5,'#bb8f57');R(truckX+4+(i%2)*6,65-Math.floor(i/2)*5,1,5,'#ead198');}
if(anim&&e.arrival){const cp=Math.min(1,Math.max(0,(progress-.15)*2));crate(Math.round(truckX-55*cp),Math.round(66+5*cp),true);}
if(e?.lost){const bx=customerX+1;R(bx,65,7,7,'#fff2d0');R(bx+2,66,2,3,'#ce704c');R(bx+2,70,2,1,'#ce704c');}
// Plants, mailbox, fence and little ground details are authored at native resolution.
R(28,60,2,10,'#b49c68');R(25,58,8,5,'#c47956');R(26,59,6,1,'#e7b582');R(27,61,2,1,'#e9ce8d');
for(const [x,y] of [[11,71],[23,85],[142,64],[131,88],[7,59],[144,86]]){R(x,y,1,3,'#7fa16b');R(x-1,y,3,1,'#f2dc9c');R(x,y-1,1,3,'#efd380');}
R(121,24,1,15,'#a69f6d');R(122,24,8,4,'#e2bf62');R(122,28,5,1,'#e2bf62');
return {truckX,customerX,graphicStock,packs,arrival:e?.arrival||0,sold:e?.sold||0,lost:e?.lost||0,progress};
}
function mount(model){if(active){cancelAnimationFrame(active.raf);active.observer.disconnect()}const canvas=document.querySelector('#shop-canvas');if(!canvas)return;canvas.width=W;canvas.height=H;const context=canvas.getContext('2d');context.imageSmoothingEnabled=false;const reduced=matchMedia('(prefers-reduced-motion: reduce)').matches||localStorage.getItem('xiaomanReduceMotion')==='1';const event=model.event;const id=event?model.runId+':'+event.day:null;const seen=id&&window.pixelAnimationEvents.some(e=>e.id===id);const record=event&&!seen?{id,scenarioId:model.scenarioId,day:event.day,arrival:event.arrival,sold:event.sold,lost:event.lost,opening:event.opening,endingStock:event.stock,reducedMotion:reduced,startedAt:Date.now(),frames:[]}:null;if(record)window.pixelAnimationEvents.push(record);const start=performance.now();let lastSample=-100;active={raf:0,observer:null};
const resize=()=>{const available=canvas.parentElement.clientWidth;const scale=Math.max(1,Math.min(4,Math.floor(available/W)));canvas.style.width=(W*scale)+'px';canvas.style.height=(H*scale)+'px';canvas.parentElement.style.height=(H*scale+28)+'px';canvas.dataset.pixelScale=String(scale);};
const paint=now=>{const elapsed=now-start,p=record&&!reduced?Math.min(1,elapsed/2200):1;const frame=draw(context,model,p,elapsed);canvas.dataset.frame=JSON.stringify(frame);canvas.dataset.event=id||'idle';if(record&&(elapsed-lastSample>90||p===1)){record.frames.push({...frame,elapsed:Math.round(elapsed)});lastSample=elapsed;}if(record&&p<1){active.raf=requestAnimationFrame(paint)}else if(record){record.finishedAt=Date.now();canvas.dataset.animation='complete'}};
active.observer=new ResizeObserver(resize);active.observer.observe(canvas.parentElement);resize();paint(performance.now());}
return {mount,icon,sprites};})();
