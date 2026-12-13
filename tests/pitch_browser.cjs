const {LocalBrowser,delay}=require('./local_browser.cjs'),fs=require('node:fs'),path=require('node:path');
const b=new LocalBrowser(),base='http://127.0.0.1:8765',out=path.resolve('evidence/pitch-roadshow'),checks=[];
function check(name,ok){checks.push({check:name,passed:!!ok});if(!ok)throw Error(name)}
const shot=name=>b.shot(path.join(out,name+'.png'));
async function atTop(){await b.key('Home',36,2);await delay(100)}
async function navigate(url){await b.goto(url);await delay(300)}
async function noOverflow(name){check(name,await b.read('document.documentElement.scrollWidth<=innerWidth'))}
(async()=>{try{
await b.launch(base+'/pitch');await b.wait('!!window.PitchDemo?.facts');await b.viewport(1440,1000);await shot('desktop-opening');
check('six modules rendered',await b.read('document.querySelectorAll("[data-module]").length===6'));
await b.click('#pitch-fullscreen');check('user-click fullscreen works',await b.read('!!document.fullscreenElement'));await b.key('Escape',27);
await b.click('[data-module="1"]');await b.wait('PitchDemo.calculation?.pool===1000');check('actual default allocation 658 / 342 / 0',JSON.stringify(await b.read('PitchDemo.calculation.rows.map(r=>r.points)'))==='[658,342,0]');await atTop();await shot('desktop-rewards');
await b.fill('#pitch-pool-number',2000);await b.wait('PitchDemo.calculation.pool===2000');check('live pool input updates',JSON.stringify(await b.read('PitchDemo.calculation.rows.map(r=>r.points)'))==='[1316,684,0]');
await b.click('#pitch-winner');await b.wait('PitchDemo.calculation.method==="winner"');check('winner mode visibly comparison only',await b.read('document.querySelector(".pitch-comparison-note").innerText.includes("未采用")'));
await b.click('#pitch-only-failed');await b.wait('PitchDemo.calculation.rows.length===1&&PitchDemo.calculation.allocated===0');await shot('desktop-failed-zero');check('all-failed leaves pool unassigned',await b.read('PitchDemo.calculation.unallocated===2000'));
await b.click('#pitch-reset');await b.fill('#pitch-pool-number',1000);await b.wait('PitchDemo.calculation.pool===1000&&PitchDemo.calculation.rows.length===3');
await b.click('#pitch-group');await b.key('End',35);await b.key('Enter',13);await b.wait('PitchDemo.calculation.group==="league"');check('league failed per-SKU and actual player included',JSON.stringify(await b.read('PitchDemo.calculation.rows.map(r=>r.points).sort((a,b)=>a-b)'))==='[0,500,500]');await shot('desktop-league-rewards');
for(const i of [2,3,4,5]){await b.click('[data-module="'+i+'"]');await noOverflow('desktop module '+(i+1)+' fits');await atTop();await shot('desktop-module-'+(i+1))}
for(const id of ['client','task','miner','validator','chain','delivery']){await b.click('[data-arch="'+id+'"]');check('architecture '+id+' details change',await b.read('document.querySelector("[data-arch='+id+']").classList.contains("selected")'))}
await b.click('.pitch-notes summary');check('presenter notes expandable',await b.read('document.querySelector(".pitch-notes").open'));
await b.viewport(390,844,true);await b.click('[data-module="0"]');await atTop();await noOverflow('phone opening fits 390px');await shot('mobile-opening');
check('phone primary six-section controls usable',await b.read('[...document.querySelectorAll("[data-module]")].every(b=>b.getBoundingClientRect().height>=44)'));
await b.click('[data-module="1"]');await b.wait('document.querySelector("#pitch-allocation .pitch-allocation-row")');await atTop();await noOverflow('phone reward calculator fits');await shot('mobile-rewards-controls');
await b.click('#pitch-only-failed');await b.wait('PitchDemo.calculation.allocated===0');await b.click('#pitch-allocation');await shot('mobile-zero-reward');check('phone touch zero eligibility feedback',await b.read('document.getElementById("pitch-allocation").innerText.includes("权重0")'));
await b.click('#pitch-reset');await b.fill('#pitch-pool-number',500);await b.wait('PitchDemo.calculation.pool===500');check('phone reward input interactive',await b.read('PitchDemo.calculation.allocated===500'));
for(const i of [2,3,4,5]){await b.click('[data-module="'+i+'"]');await noOverflow('phone module '+(i+1)+' fits')}
await b.click('[data-arch="chain"]');await shot('mobile-architecture');check('phone chain proof detail readable',await b.read('document.getElementById("pitch-architecture-detail").innerText.includes("8650046")'));
await navigate(base+'/pitch#rewards');await b.wait('!!window.PitchDemo?.facts&&!!PitchDemo.calculation');check('direct rewards link refresh restores section',await b.read('PitchDemo.section==="rewards"'));
await navigate(base+'/');await b.wait('!!document.querySelector("#pitch-entry")');await b.viewport(390,844,true);await atTop();await shot('mobile-game-entry');await noOverflow('classic phone entry fits');check('classic primary action remains on first fold',await b.read('document.querySelector("#start-form button").getBoundingClientRect().bottom<=innerHeight'));await b.click('#pitch-entry');await b.wait('!!window.PitchDemo?.facts');check('classic website roadshow entry works',await b.read('location.pathname==="/pitch"'));
await navigate(base+'/shelf');await b.wait('!!document.querySelector("#pitch-entry")');await b.viewport(390,844,true);await atTop();await shot('mobile-shelf-entry');await noOverflow('three-shelf phone entry fits');check('advanced primary action remains on first fold',await b.read('document.querySelector("#shelf-start-form button").getBoundingClientRect().bottom<=innerHeight'));
await navigate(base+'/network');await b.wait('!!document.querySelector("#pitch-network-entry")&&!!document.querySelector(".network-confirmed")');await b.click('#pitch-network-entry');await b.wait('!!window.PitchDemo?.facts');check('actual blockchain page roadshow entry works',await b.read('location.pathname==="/pitch"'));
await navigate(base+'/pitch?print=1');await b.wait('!!window.PitchDemo?.calculation');await b.viewport(1440,1000);check('print copy has all six modules',await b.read('document.querySelectorAll(".pitch-slide").length===6'));const pdf=await b.send('Page.printToPDF',{printBackground:true,preferCSSPageSize:true});fs.writeFileSync(path.join(out,'roadshow-print.pdf'),Buffer.from(pdf.data,'base64'));check('actual printable PDF generated',Buffer.from(pdf.data,'base64').length>30000);
check('no browser JS exceptions',b.errors.length===0);
fs.writeFileSync(path.join(out,'browser-validation.json'),JSON.stringify({passed:checks.length,checks,errors:b.errors},null,2));console.log(JSON.stringify({passed:checks.length,errors:b.errors.length,screenshots:out}));
}finally{await b.close()}})().catch(e=>{fs.writeFileSync(path.join(out,'browser-validation.json'),JSON.stringify({passed:checks.filter(x=>x.passed).length,checks,errors:b.errors,failure:String(e)},null,2));console.error(e);process.exitCode=1});
