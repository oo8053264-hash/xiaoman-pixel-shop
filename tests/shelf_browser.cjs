// One actual full live league, desktop then 390px touch, with event/state proof exports.
const {LocalBrowser,delay}=require('./local_browser.cjs'),fs=require('node:fs'),path=require('node:path');
const out=path.resolve('evidence/three-shelf'),base=process.argv[2]||'http://127.0.0.1:8765',b=new LocalBrowser();
const save=(name,data)=>fs.writeFileSync(path.join(out,name+'.json'),JSON.stringify(data,null,2));
const shot=name=>b.shot(path.join(out,name+'.png'));
(async()=>{try{
await b.launch(base+'/shelf');await b.wait('typeof shelfState!=="undefined"&&!!shelfState');await b.viewport(390,844,true);await shot('mobile-start');save('mobile-start-fold',await b.read("({width:innerWidth,height:innerHeight,overflow:document.documentElement.scrollWidth>innerWidth,button:document.querySelector('#shelf-start-form button').getBoundingClientRect().toJSON()})"));await b.viewport(1440,1000);await shot('desktop-start');await b.fill('#shelf-nickname','三货架实玩店长');await b.click('#shelf-start-form button');await b.wait('!!document.getElementById("shelf-open")');
await b.click('[data-shelf="fresh-02"]');await b.click('#shipping-normal');await b.fill('#shelf-qty',20);save('manual-normal-preview',await b.read('({selected,cart,preview:preview()})'));await shot('desktop-shelf-normal');await b.click('#shipping-express');save('manual-express-preview',await b.read('({selected,cart,preview:preview()})'));await shot('desktop-shelf-express');await b.click('#shelf-batches');await shot('desktop-batches');await b.click('#shelf-close');
for(let day=1;day<=14;day++){
  if(day===6){await b.viewport(390,844,true);await shot('mobile-morning');save('mobile-order-fold',await b.read("({width:innerWidth,height:innerHeight,overflow:document.documentElement.scrollWidth>innerWidth,button:document.getElementById('shelf-open').getBoundingClientRect().toJSON()})"));await b.click('[data-shelf="fresh-03"]');await b.click('#shipping-normal');await b.fill('#shelf-qty',10);await shot('mobile-shelf-touch');await b.click('#shipping-express')}
  await b.click('#shelf-plan');await b.click('#shelf-open');await b.wait(`document.getElementById('shelf-app').dataset.submitted==='${day}'`);
  if(day===2){await shot('desktop-delivery-moving');await delay(1400);await shot('desktop-delivery-later')}
  if(day===3){await delay(2200);await shot('desktop-spoilage-animation')}
  if(day===7){await shot('mobile-opening-animation');await b.click('#shelf-skip')}
  await b.wait("document.getElementById('shelf-app').dataset.phase==='night'");
  save('day-'+day,await b.read('shelfState.session.rows.at(-1)'));
  if(day===3)await shot('desktop-night-bill');
  if(day===5){save('events-before-refresh',await b.read('window.shelfAnimationEvents'));save('refresh-before',await b.read('shelfState.session'));await b.send('Page.reload');await b.wait('typeof shelfState!=="undefined"&&!!shelfState?.session');await b.viewport(1440,1000);save('refresh-after',await b.read('shelfState.session'));await b.wait("document.getElementById('shelf-app').dataset.phase==='night'")}
  if(day<14){await b.click('#shelf-next');await b.wait("document.getElementById('shelf-app').dataset.phase==='morning'")}
  console.log('Real league browser day '+day+' complete');
}
save('events-after-refresh',await b.read('window.shelfAnimationEvents'));await b.click('#shelf-validate');await b.wait("document.getElementById('shelf-app').dataset.phase==='result'");await shot('mobile-result');await b.click('#shelf-weights');await shot('mobile-weights');await b.wait('!document.getElementById("shelf-settle").disabled');await b.click('#shelf-settle');await shot('mobile-learning');save('live-session',await b.read('shelfState.session'));await b.click('#shelf-close');await b.viewport(1440,1000);await shot('desktop-result');await b.click('#shelf-result-board');await shot('desktop-leaderboard');save('visible-board',await b.read("document.getElementById('shelf-dialog-content').innerText"));await b.click('#shelf-close');await b.click('#shelf-report');await b.wait('!!document.getElementById("shelf-download")');save('browser-report',await b.read('download'));await shot('desktop-validator-ledger');await b.click('#shelf-close');
// Read-only classic/guide route regression in the same browser; no extra unfinished runs.
await b.goto(base+'/');await b.wait('typeof state!=="undefined"&&!!state');save('classic-regression',await b.read('({scenarios:state.scenarios.map(x=>x.id),session:state.session,body:document.title})'));await b.click('#guide-nav');await b.wait('!!document.getElementById("guide-publish")');await shot('classic-guide-still-open');save('browser-errors',b.errors);console.log('Actual 8765 league replay, board and local learning flow finished');
}finally{await b.close()}})().catch(e=>{console.error(e);process.exitCode=1});
