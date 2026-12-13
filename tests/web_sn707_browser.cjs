const {LocalBrowser,delay}=require('./local_browser.cjs'),fs=require('node:fs'),path=require('node:path');
const b=new LocalBrowser(),base='http://127.0.0.1:8765',out=path.resolve('evidence/web-sn707'),checks=[];
const save=(name,value)=>fs.writeFileSync(path.join(out,name+'.json'),JSON.stringify(value,null,2)),shot=name=>b.shot(path.join(out,name+'.png'));
function check(name,ok){checks.push({check:name,passed:!!ok});if(!ok)throw Error(name)}
(async()=>{try{
for(let i=0;i<60;i++){if((await(await fetch(base+'/api/shelf/chain/network')).json()).available)break;await delay(1000)}
await b.launch(base+'/shelf');await b.viewport(1440,1000);await b.wait('!!document.querySelector("#shelf-mode-sn707")');await b.click('#shelf-mode-sn707');await b.wait('document.querySelector("#shelf-chain-lobby").innerText.includes("UID 1")');await shot('desktop-live-lobby');
await b.viewport(390,844,true);await b.key('Home',36,2);await shot('mobile-live-lobby');check('phone chain mode fits',await b.read('document.documentElement.scrollWidth<=innerWidth'));save('phone-live-first-fold',await b.read('({height:innerHeight,button:document.querySelector("#shelf-start-form button").getBoundingClientRect().toJSON()})'));
await b.fill('#shelf-nickname','SN707网页实战店长');await b.click('#shelf-start-form button');await b.wait('!!shelfState?.session?.chain');await shot('mobile-bound-seat');check('real platform UID1 bound',await b.read('shelfState.session.chain.seat.uid===1&&shelfState.session.chain.seat.platformSeat&&!shelfState.session.chain.seat.walletOwnedByUser'));
const run=await b.read('shelfState.session.id');save('browser-run',{runId:run,createdAt:new Date().toISOString(),source:'14 days trusted browser controls, server suggested fixed safe plan confirmed daily'});
await b.send('Page.reload');await b.wait('document.readyState==="complete"&&!!document.getElementById("shelf-plan")');check('refresh preserves frozen run/seat',await b.read('shelfState.session.id==='+JSON.stringify(run)+'&&shelfState.session.chain.seat.uid===1'));
await b.viewport(1440,1000);
for(let day=1;day<=14;day++){
await b.wait('document.getElementById("shelf-app").dataset.phase==="morning"');await b.click('#shelf-plan');await b.click('#shelf-open');await b.wait('Number(document.getElementById("shelf-app").dataset.submitted)==='+day);if(day===2)await shot('desktop-live-arrival');if(await b.read('!!document.getElementById("shelf-skip")'))await b.click('#shelf-skip');await b.wait('document.getElementById("shelf-app").dataset.phase==="night"');if(day<14)await b.click('#shelf-next');
}
check('actual completed true and all shelf gates passed',await b.read('shelfState.session.complete&&shelfState.session.passed&&shelfState.session.totalCost===6404.72'));await shot('desktop-before-submit');
await b.click('#shelf-chain-submit');await b.wait('!!shelfState.session.chain.job');await shot('desktop-chain-queued');
let status=null;for(let i=0;i<360;i++){
status=await b.read('shelfState.session.chain.job');save('live-transaction-progress',status);
if(status.status==='readback-confirmed'||status.status==='rejected')break;
if(i%10===0)await shot('desktop-chain-progress');await delay(2500);
}
check('new transaction actually confirmed and same-block read back',status.status==='readback-confirmed');check('new transaction belongs to this run and not old static proof',status.receipt.label==='shelf-'+run&&status.receipt.txHash!=='0x8aa5a99bdaf3f78a05f7267cfa2716a33b85910bd3102f40b80a245e58f3bc22');await b.click('#shelf-chain-panel');await shot('desktop-confirmed-chain');save('actual-chain-result',await b.read('shelfState.session.chain'));
await b.send('Page.reload');await delay(300);await b.wait('!!document.getElementById("shelf-chain-panel")&&!!shelfState.session.chain.job');check('chain receipt survives refresh',await b.read('shelfState.session.chain.job.status==="readback-confirmed"&&shelfState.session.id==='+JSON.stringify(run)));
await b.viewport(390,844,true);await b.click('#shelf-chain-panel');await shot('mobile-confirmed-chain');check('phone confirmed receipt has no horizontal overflow',await b.read('document.documentElement.scrollWidth<=innerWidth'));await b.click('#shelf-chain-refresh');await delay(300);check('refresh does not resubmit',await b.read('shelfState.session.chain.job.txHash==='+JSON.stringify(status.txHash)));
check('no browser exceptions',b.errors.length===0);save('browser-validation',{passed:checks.length,checks,errors:b.errors,runId:run});console.log(JSON.stringify({passed:checks.length,runId:run,txHash:status.txHash,block:status.receipt.finalizedBlock}));
}finally{await b.close()}})().catch(e=>{save('browser-validation',{checks,errors:b.errors,error:String(e)});console.error(e);process.exitCode=1});
