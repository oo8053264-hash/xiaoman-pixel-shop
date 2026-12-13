import crypto from 'node:crypto';
import {loadKeys,save,ROOT} from './chain.mjs';
const base=process.env.XIAOMAN_VALIDATOR_URL||'http://127.0.0.1:8877';
if(!/^http:\/\/127\.0\.0\.1:\d+$/.test(base))throw Error('Local data-plane URL only');
const keys=await loadKeys();let previous=0n;
function nonce(){const t=BigInt(Date.now())*1000000n;previous=t>previous?t:previous+1n;return String(previous)}
export function sign(key,target,bytes,receiver,number=nonce()){
const payload=['btauth/1','sr25519','POST',target,crypto.createHash('sha256').update(bytes).digest('hex'),number,key.address,receiver].join('\n');return {'Content-Type':'application/json','X-Bittensor-Version':'1','X-Bittensor-Hotkey':key.address,'X-Bittensor-Receiver':receiver,'X-Bittensor-Nonce':number,'X-Bittensor-Signature':'0x'+Buffer.from(key.sign(Buffer.from(payload))).toString('hex')};}
async function request(key,target,body,options={}){const bytes=Buffer.from(JSON.stringify(body));const headers=sign(key,target,bytes,keys.validator.address);const response=await fetch(base+target,{method:'POST',headers,body:bytes});const data=await response.json();if(!response.ok&&!options.allowFailure)throw Error(target+': '+JSON.stringify(data));return {status:response.status,data,headers,bytes};}
const roundId=process.argv[2]||'signed-replenishment-'+Date.now();
const audit=[];
for(const [role,quantity] of [['miner_steady',10],['miner_heavy',20]]){
 const task=await request(keys[role],'/v1/task',{roundId});
 if(task.data.state.submitted!==0)throw Error('Use a fresh round ID; never silently reuse an experiment');
 if(task.data.history.length!==7||JSON.stringify(task.data).includes('sourceRows'))throw Error('Unexpected challenge disclosure');
 for(let day=1;day<=14;day++){
  const qty=day<=12?quantity:0;const r=await request(keys[role],'/v1/order',{roundId,day,qty});
  if(r.data.state.rows.length!==day)throw Error('Hidden future data was returned');
  audit.push({role,hotkey:keys[role].address,day,qty,status:r.status,nonce:r.headers['X-Bittensor-Nonce'],payloadBodySha256:crypto.createHash('sha256').update(r.bytes).digest('hex'),revealed:r.data.state.rows.at(-1)});
 }
}
// The validator identity signs its own aggregate replay request.
const scored=await request(keys.validator,'/v1/score',{roundId});
const good=await request(keys.miner_steady,'/v1/task',{roundId});
const replay=await fetch(base+'/v1/task',{method:'POST',headers:good.headers,body:good.bytes});
const tampered=Buffer.from(JSON.stringify({roundId:roundId+'-tampered'}));const badBody=await fetch(base+'/v1/task',{method:'POST',headers:sign(keys.miner_steady,'/v1/task',good.bytes,keys.validator.address),body:tampered});
const wrongReceiver=await fetch(base+'/v1/task',{method:'POST',headers:sign(keys.miner_steady,'/v1/task',good.bytes,keys.miner_heavy.address),body:good.bytes});
const stale=await fetch(base+'/v1/task',{method:'POST',headers:sign(keys.miner_steady,'/v1/task',good.bytes,keys.validator.address,String(BigInt(Date.now()-20000)*1000000n)),body:good.bytes});
const tamperedCryptoHeaders=sign(keys.miner_steady,'/v1/task',good.bytes,keys.validator.address);tamperedCryptoHeaders['X-Bittensor-Crypto']='ed25519';const wrongScheme=await fetch(base+'/v1/task',{method:'POST',headers:tamperedCryptoHeaders,body:good.bytes});
const unauthorized=await request(keys.coldkey,'/v1/task',{roundId},{allowFailure:true});
const tests={replayedNonce:replay.status,tamperedBody:badBody.status,wrongReceiver:wrongReceiver.status,staleNonce:stale.status,untrustedScheme:wrongScheme.status,unregisteredApplicationIdentity:unauthorized.status};
if(Object.values(tests).some(x=>x!==401))throw Error('An authentication negative case was accepted');
const result={...scored.data,authentication:'btauth/1, ordinary Sr25519, JS signer to native Python verifier; persisted nonce replay store',chainIdentityStatus:'new public test addresses; UID membership checked separately on chain',negativeTests:tests,dailySubmissions:audit};
save('application-round.json',result);console.log(JSON.stringify({roundId,miners:result.miners.map(m=>({hotkey:m.hotkey,uid:m.uid,cost:m.result.totalCost,qualified:m.result.passed,fill:m.result.fillRate,normalizedWeight:m.normalizedWeight,relativeU16:m.relativeU16Weight})),negativeTests:tests,chainStatus:'not-submitted'}));
