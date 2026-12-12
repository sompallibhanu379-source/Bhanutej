import {DatabaseSync} from 'node:sqlite'
import {readFileSync} from 'node:fs'
import assert from 'node:assert/strict'
import app from './worker/index.js'
const db=new DatabaseSync(':memory:')
db.exec(readFileSync('drizzle/0000_bank.sql','utf8'))
const DB={
 prepare(sql){
  const stmt=db.prepare(sql)
  let args=[]
  return {
   bind(...a){args=a;return this},
   first(){return stmt.get(...args)},
   run(){return {meta:stmt.run(...args)}},
   execute(){return {results:stmt.all(...args)}}
  }
 },
 batch(stmts){
  db.exec('BEGIN')
  try{const out=stmts.map(s=>s.execute());db.exec('COMMIT');return out}
  catch(e){db.exec('ROLLBACK');throw e}
 }
}
function client(owner){
 let cookie=''
 return async(action,body={})=>{
  const r=await app.fetch(new Request('https://example.org/api',{method:'POST',headers:{'X-Bhanu':'web',cookie},body:JSON.stringify({action,owner,...body})}),{DB})
  if(r.headers.has('set-cookie'))cookie=r.headers.get('set-cookie').split(';')[0]
  const out=await r.json()
  assert.notEqual(r.status,500,JSON.stringify(out))
  return out
 }
}
const html=await (await app.fetch(new Request('https://example.org/'),{DB})).text()
new Function(html.split('<script>')[1].split('</script>')[0])
const a=client('one'),b=client('two'),c=client('three')
const password=crypto.randomUUID()
for(const [call,handle,opening] of [[a,'one','1000'],[b,'two','0'],[c,'three','']]){
 assert((await call('create',{name:'Test',handle,password,opening})).ok)
}
assert.deepEqual((await a('state')).others.map(x=>x.handle).sort(),['three','two'])
const t={to:'two',amount:'250.50',note:'Test',id:crypto.randomUUID()}
assert((await a('Transfer',t)).ok)
assert((await a('Transfer',t)).ok)
assert.equal((await b('state')).balance,25050)
assert.equal((await a('state')).balance,74950)
assert.equal((await c('state')).balance,0)
for(const bad of [{amount:'-1'},{amount:'5000'},{to:'one'},{to:'unknown'},{owner:'two'}]){
 assert((await a('Transfer',{...t,...bad,id:crypto.randomUUID()})).error)
}
assert.equal((await a('state')).rows.length,2)
assert((await b('Deposit',{amount:'50',id:crypto.randomUUID()})).ok)
assert((await b('Withdraw',{amount:'1.50',id:crypto.randomUUID()})).ok)
assert((await b('profile',{name:'Sai'})).ok)
await b('logout')
assert((await b('state')).signedOut)
assert((await b('login',{handle:'two',password:'incorrect'})).error)
assert((await b('login',{handle:'two',password})).ok)
assert.equal((await b('state')).balance,29900)
assert.equal((await b('state')).user.name,'Sai')
console.log('PASS • three sessions, balances, transfers, duplicate submission, invalid requests, profile and login')
