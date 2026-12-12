const encode = s => new TextEncoder().encode(s)
const hex = bytes => Array.from(new Uint8Array(bytes), b => b.toString(16).padStart(2,'0')).join('')
const hash = async s => hex(await crypto.subtle.digest('SHA-256', encode(s)))
async function derive(password,salt){
  const key=await crypto.subtle.importKey('raw',encode(password),'PBKDF2',false,['deriveBits'])
  return hex(await crypto.subtle.deriveBits({name:'PBKDF2',hash:'SHA-256',salt:encode(salt),iterations:100000},key,256))
}
class Invalid extends Error {}
function requireThat(ok,msg){ if(!ok) throw new Invalid(msg) }
function paise(value){
  const m=/^(\d{1,7})(?:\.(\d{1,2}))?$/.exec(String(value))
  const amount=m && Number(m[1])*100+Number((m[2]||'').padEnd(2,'0'))
  requireThat(amount>0 && amount<=100000000,'Enter ₹0.01 to ₹10,00,000 with up to two decimal places.')
  return amount
}
const balanceSQL='SELECT COALESCE(SUM(CASE WHEN recipient=? THEN amount ELSE -amount END),0) AS funds FROM ledger WHERE sender=? OR recipient=?'
const headers={'Cache-Control':'no-store','X-Content-Type-Options':'nosniff','Referrer-Policy':'no-referrer'}
async function api(req,db){
  const now=Date.now()
  const q=(sql,...args)=>args.length?db.prepare(sql).bind(...args):db.prepare(sql)
  const reply=(data,options={})=>Response.json(data,{headers:{...headers,...options}})
  requireThat(req.method==='POST' && req.headers.get('X-Bhanu')==='web' && (!req.headers.get('Origin') || req.headers.get('Origin')===new URL(req.url).origin),'Invalid request.')
  const raw=await req.text()
  requireThat(raw.length<4096,'Request too long.')
  const b=JSON.parse(raw)
  const action=b.action
  const token=(req.headers.get('Cookie')||'').match(/(?:^|;\s*)__Host-bhanu=([a-f0-9-]+)/)?.[1]||''
  const key=await hash(token)
  const cookie=(v,age)=>({'Set-Cookie':'__Host-bhanu='+v+'; Max-Age='+age+'; Path=/; HttpOnly; Secure; SameSite=Lax'})
  if(action==='logout'){
    await q('DELETE FROM sessions WHERE token=?',key).run()
    return reply({},cookie('',0))
  }
  if(action==='create'||action==='login'){
    const h=String(b.handle||'').trim().replace(/^@/,'').toLowerCase()
    const name=String(b.name||'').trim()
    requireThat(/^[a-z0-9_]{3,24}$/.test(h),'Use 3–24 letters, numbers or underscores for your username.')
    requireThat(typeof b.password==='string' && b.password.length>=8 && b.password.length<=100,'Use a practice password of 8–100 characters.')
    const user=await q('SELECT * FROM people WHERE handle=?',h).first()
    const batch=[]
    if(action==='create'){
      requireThat(!user,'Username taken. Choose another or sign in.')
      requireThat(name.length && name.length<=32,'Enter a display name up to 32 characters.')
      const salt=crypto.randomUUID()
      batch.push(q('INSERT INTO people(handle,name,salt,digest) VALUES(?,?,?,?)',h,name,salt,await derive(b.password,salt)))
      if(b.opening && !/^0+(\.0{1,2})?$/.test(b.opening)) batch.push(q('INSERT INTO ledger VALUES(?,NULL,?,?,?,?)',crypto.randomUUID(),h,paise(b.opening),'Opening deposit',now))
    }else{
      requireThat(user && user.retry<=now,user?'Try again in one minute.':'Check your username and password.')
      if(await derive(b.password,user.salt)!==user.digest){
        await q('UPDATE people SET failures=(failures+1)%5,retry=CASE WHEN failures>=4 THEN ? ELSE retry END WHERE handle=?',now+60000,h).run()
        throw new Invalid('Check your username and password.')
      }
      batch.push(q('UPDATE people SET failures=0,retry=0 WHERE handle=?',h))
    }
    const fresh=crypto.randomUUID()
    batch.push(q('DELETE FROM sessions WHERE expires<=? OR token=?',now,key),q('INSERT INTO sessions VALUES(?,?,?)',await hash(fresh),h,now+86400000))
    await db.batch(batch)
    return reply({ok:true},cookie(fresh,86400))
  }
  const user=await q('SELECT handle,name FROM people JOIN sessions ON owner=handle WHERE token=? AND expires>?',key,now).first()
  if(!user) return reply({signedOut:true})
  const me=user.handle
  if(action!=='state') requireThat(b.owner===me,'Account changed. Refresh before continuing.')
  if(action==='profile'){
    const name=String(b.name||'').trim()
    requireThat(name.length && name.length<=32,'Enter a display name.')
    await q('UPDATE people SET name=? WHERE handle=?',name,me).run()
    return reply({ok:true})
  }
  if(action==='state'){
    const [funds,rows,others]=await db.batch([
      q(balanceSQL,me,me,me),
      q('SELECT * FROM ledger WHERE sender=? OR recipient=? ORDER BY stamp DESC,rowid DESC',me,me),
      q('SELECT handle,name FROM people WHERE handle<>? ORDER BY name COLLATE NOCASE',me)
    ])
    return reply({user,balance:funds.results[0].funds,rows:rows.results,others:others.results})
  }
  requireThat(['Deposit','Withdraw','Transfer'].includes(action),'Unknown operation.')
  const amount=paise(b.amount),note=String(b.note||'').trim()
  requireThat(note.length<=80 && /^[a-f0-9-]{36}$/.test(b.id),'Check the note and try again.')
  const from=action==='Deposit'?null:me
  const to=action==='Withdraw'?null:action==='Transfer'?String(b.to||''):me
  if(action==='Transfer') requireThat(to!==me && await q('SELECT handle FROM people WHERE handle=?',to).first(),'Choose another registered practice account.')
  // The funds check and ledger entry share one atomic SQL statement.
  const result=await q('INSERT INTO ledger SELECT ?,?,?,?,?,? WHERE ?=1 OR ('+balanceSQL+')>=? ON CONFLICT(id) DO NOTHING',
    b.id,from,to,amount,note,now,from===null?1:0,me,me,me,amount).run()
  if(!result.meta.changes){
    const prev=await q('SELECT * FROM ledger WHERE id=?',b.id).first()
    requireThat(prev && prev.sender===from && prev.recipient===to && prev.amount===amount && prev.note===note,'Insufficient balance or duplicate request. Refresh and try again.')
  }
  return reply({ok:true})
}
export default {
  async fetch(req,env){
    if(new URL(req.url).pathname==='/api'){
      try{return await api(req,env.DB)}
      catch(e){return Response.json({error:e instanceof Invalid?e.message:'Could not complete this request. Refresh to check your account.'},{status:e instanceof Invalid?400:500,headers})}
    }
    return new Response(page,{headers:{...headers,'Content-Type':'text/html; charset=utf-8','Content-Security-Policy':"default-src 'self'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; object-src 'none'; base-uri 'none'; form-action 'self'"}})
  }
}
const page=String.raw`<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Bhanu Bank • Practice banking</title>
<style>
*{box-sizing:border-box}body{margin:0;background:#f4f7f6;color:#102c30;font:16px/1.5 -apple-system,BlinkMacSystemFont,"Segoe UI",Arial,sans-serif}h1,h2,p{margin:0}h1{font-size:clamp(32px,4vw,50px);letter-spacing:-.055em;line-height:1.1}h2{font-size:22px;letter-spacing:-.04em}small,.muted{color:#526969;font-size:14px}button,input,select{font:inherit;color:inherit;border-radius:12px;padding:13px 16px;min-width:0}button{cursor:pointer;border:0;background:#e8f2ee;font-weight:600}button:hover{filter:brightness(.95)}button:disabled{opacity:.6;cursor:wait}input,select{border:1px solid #cad7d4;width:100%;background:white;margin-top:6px}label{display:block;font-weight:550;font-size:14px;margin-top:17px}input,select{font-size:16px;font-weight:400}*:focus-visible{outline:3px solid #20ac8c;outline-offset:2px}.primary{background:#005b50;color:white}.wide{width:100%;margin-top:22px}.row,header,.brand,.line,.actions{display:flex;align-items:center;gap:12px}.row,header,.line{justify-content:space-between}.brand{font-size:23px;font-weight:750;letter-spacing:-1px;gap:9px}.mark{display:inline-grid;place-items:center;background:#bdf87f;color:#063b33;border-radius:11px;width:39px;height:39px}.tag{font-size:12px;letter-spacing:1.6px;text-transform:uppercase;font-weight:700}.login{display:grid;grid-template-columns:1.04fr 1fr;min-height:100svh;background:white}.hero,.funds{background:radial-gradient(ellipse at 95% 88%,#127963,transparent 60%),#062f32;color:white;position:relative;overflow:hidden}.hero{display:flex;flex-direction:column;justify-content:space-between;padding:clamp(32px,5vw,88px);gap:32px}.hero h1{font-size:clamp(44px,4.7vw,78px);max-width:620px;margin:20px 0}.lime{color:#c4fc89}.hero p{color:#c1dbd5;max-width:400px;font-size:18px}.art{position:relative;display:grid;place-items:center;min-height:295px}.wave{position:absolute;width:160%;height:150%;pointer-events:none}.card{width:min(94%,365px);aspect-ratio:1.65;position:relative;border-radius:22px;padding:25px;background:linear-gradient(115deg,#defbae,#a4e4af 70%,#7fd7bd);color:#103930;transform:rotate(-9deg);box-shadow:0 28px 45px #031d2560;overflow:hidden;display:flex;flex-direction:column;justify-content:space-between}.card:before,.funds:before{content:"";position:absolute;width:420px;height:420px;right:-270px;top:-90px;border-radius:50%;background:repeating-radial-gradient(circle,transparent 0 7px,#0c634448 7px 8px)}.chip{width:46px;height:34px;border-radius:8px;border:1px solid #386040;background:linear-gradient(90deg,transparent 28%,#547047 29% 31%,transparent 32% 68%,#547047 69% 71%,transparent 72%),linear-gradient(0deg,transparent 47%,#547047 48% 51%,transparent 52%),#e2ecad}.card b{font-size:21px;letter-spacing:-1px}.card .row{z-index:1}.formside{display:grid;place-items:center;padding:38px 7%}.auth{width:min(100%,410px)}.auth h1{margin:12px 0;font-size:38px}.tabs{margin:26px 0 20px;display:flex;background:#f0f4f3;padding:5px;border-radius:14px}.tabs button{flex:1;background:transparent;font-size:15px;padding:11px 6px}.tabs .on{background:white;box-shadow:0 2px 6px #102c3014}.error{color:#a52a31;font-size:14px;margin-top:10px}.error:empty{display:none}.fine{font-size:13px;color:#5b7171;margin-top:20px;text-align:center}.shell{width:min(1060px,92%);margin:auto;padding-bottom:56px}header{padding:22px 0;border-bottom:1px solid #dce5e1;margin-bottom:35px}.plain{background:transparent;padding:10px;font-size:14px}.grid{display:grid;grid-template-columns:1.25fr 1fr;gap:20px;margin:24px 0}.panel,.funds,dialog{padding:28px;border-radius:24px;border:1px solid #dfe9e5;background-color:white;min-width:0}.funds{background-color:#062f32;display:flex;flex-direction:column;justify-content:space-between;gap:24px}.funds:before{background:repeating-radial-gradient(circle,transparent 0 7px,#c8ffe945 7px 8px);right:-210px}.funds>*{z-index:1}.total{font-size:clamp(28px,4vw,48px);letter-spacing:-.05em;overflow-wrap:anywhere}.actions{margin-top:20px}.actions button{flex:1;padding:14px 3px;font-size:14px}.actions span{font-size:25px;display:block}.tools{display:flex;gap:10px;margin:20px 0}.tools select{max-width:160px}.line{border-top:1px solid #e3ece8;width:100%;border-radius:0;background:transparent;text-align:left;padding:17px 0;font-size:15px}.line small{display:block;font-weight:400}.line div{flex:1;overflow-wrap:anywhere}.positive{color:#007657}.neg{color:#293c40}.empty{text-align:center;padding:38px 0}.empty h2{margin-bottom:8px}.break{overflow-wrap:anywhere}.detail{margin-top:18px;padding:16px;background:#eff6f3;border-radius:14px}.detail .row{align-items:start;padding:8px 0;flex-wrap:wrap}.detail b{overflow-wrap:anywhere;max-width:100%}dialog{width:min(440px,94%);color:inherit}dialog::backdrop{background:#09292785;backdrop-filter:blur(4px)}.print{display:none}
@media(max-width:850px){.login,.grid{grid-template-columns:1fr}.hero{padding:22px 6%;gap:0}.hero .art,.hero p,.hero h1,.hero .tag{display:none}.login{display:block}.formside{padding:32px 6%}.auth h1{font-size:33px}.panel,.funds{padding:20px}.shell .brand{font-size:18px}.shell header{gap:3px;margin-bottom:22px}.shell .plain{padding:8px 3px}.line{font-size:14px;gap:7px}.line small{font-size:12px}.tools select{max-width:115px}.actions{gap:6px}.brand .mark{width:32px;height:32px}.shell .tag{font-size:11px}.line .mark{display:none}.wrap{flex-wrap:wrap}}
@media print{header,.tools,.actions,.grid,button:not(.line),.noPrint,body:has(dialog[open]) main{display:none!important}.print{display:block}.panel{border:none;padding:0}.line{break-inside:avoid}dialog[open]{position:static;margin:auto;max-height:none}body{background:white}dialog::backdrop{background:white}}
</style></head><body><main id="main"></main><dialog id="modal"></dialog>
<script>
const $=s=>document.querySelector(s), main=$('#main'), modal=$('#modal')
const esc=v=>String(v??'').replace(/[&<>"']/g,c=>'&#'+c.charCodeAt(0)+';')
const money=n=>new Intl.NumberFormat('en-IN',{style:'currency',currency:'INR'}).format(n/100)
const date=t=>new Date(t).toLocaleString('en-IN',{dateStyle:'medium',timeStyle:'short'})
const brand='<div class="brand"><span class="mark"><svg width="26" height="26" viewBox="0 0 30 30" fill="currentColor"><path d="M4 5h13q11 0 5 9 9 11-6 11H4l5-8h7l-2 3h3q5 0 2-4H4l5-7h7l-2 3h3q4 0 2-3H2z"/></svg></span>Bhanu Bank</div>'
let data, busy=false, revision=0
async function call(action,body={}){
 const res=await fetch('/api',{method:'POST',headers:{'Content-Type':'application/json','X-Bhanu':'web'},body:JSON.stringify({owner:data?.user.handle,...body,action})})
 const json=await res.json()
 if(json.error)throw Error(json.error)
 return json
}
function error(e){const box=modal.open?modal:main;const msg=box.querySelector('.error'); if(msg)msg.textContent=e.message;else alert(e.message)}
async function run(fn){
 if(busy)return
 busy=true
 const btn=document.activeElement
 if(btn?.tagName==='BUTTON')btn.disabled=true
 try{await fn()}catch(e){error(e)}finally{busy=false;if(btn)btn.disabled=false}
}
function field(title,name,type='text',attrs=''){return '<label>'+title+'<input name="'+name+'" type="'+type+'" '+attrs+'></label>'}
function auth(create=false){
 data=null;modal.close()
 const waves=Array.from({length:38},(_,i)=>'<path d="M-20 '+(30+i*6)+' C200 '+(410+i*4)+' 430 '+(-180+i*10)+' 840 '+(190+i*6)+'"/>').join('')
 main.innerHTML='<div class="login"><section class="hero">'+brand+'<div><div class="tag lime">Banking simulator</div><h1>Practice banking.<br><span class="lime">Risk-free.</span></h1><p>Send practice rupees, track your balance and explore statements across devices.</p></div><div class="art"><svg class="wave" viewBox="0 0 800 440" fill="none" stroke="#8ed9b7" stroke-width=".85" opacity=".53">'+waves+'</svg><div class="card"><div class="row"><b>Bhanu Bank</b><span class="tag">Practice</span></div><div class="chip"></div><div class="row"><strong>••••　 ••••　 ••••　 2026</strong><b>)))</b></div></div></div></section><section class="formside"><div class="auth"><div class="tag positive">Bhanu Bank · Simulator</div><h1>'+(create?'Create account':'Welcome back')+'</h1><p class="muted">'+(create?'Choose a fictional name and a new practice password.':'Sign in to your online practice account.')+'</p><div class="tabs"><button id="login" class="'+(!create?'on':'')+'">Sign in</button><button id="join" class="'+(create?'on':'')+'">Create account</button></div><form>'+(create?field('Display name','name','text','required maxlength="32" placeholder="Your nickname"'):'')+field('Username','handle','text','autocomplete="username" autocapitalize="none" required placeholder="e.g. bhanu_01" maxlength="24"')+field('Practice password','password','password','required minlength="8" maxlength="100" placeholder="At least 8 characters" autocomplete="'+(create?'new':'current')+'-password"')+(create?field('Confirm password','confirm','password','autocomplete="new-password" required')+field('Opening balance in ₹ (optional)','opening','text','inputmode="decimal" placeholder="0.00"'):'')+'<div class="error" role="alert"></div><button class="primary wide">'+(create?'Create account':'Sign in')+'</button></form><p class="fine">Simulation only. No real money or bank credentials.<br>Desktop accounts stay on your computer.</p></div></section></div>'
 $('#join').onclick=()=>auth(true);$('#login').onclick=()=>auth(false)
 $('form').onsubmit=e=>{e.preventDefault();const b=Object.fromEntries(new FormData(e.target));run(async()=>{
 if(create&&b.password!==b.confirm)throw Error('Passwords do not match.')
 delete b.confirm
 await call(create?'create':'login',b);await refresh()
 })}
}
function describe(r){
 const incoming=r.recipient===data.user.handle
 const type=!r.sender?'Deposit':!r.recipient?'Withdrawal':incoming?'Received':'Sent'
 const other=incoming?r.sender:r.recipient
 return {type,who:other?' @'+other:'',sum:(incoming?'+':'−')+money(r.amount),incoming}
}
function showRows(){
 const term=$('#search').value.toLowerCase(),filter=$('#filter').value
 const visible=data.rows.filter(r=>{const a=describe(r);return (!filter||a.type===filter)&&[a.type,a.who,r.note,r.id,date(r.stamp),r.amount/100].join(' ').toLowerCase().includes(term)})
 $('#rows').innerHTML=visible.map(r=>{
 const a=describe(r)
 return '<button class="line" data-id="'+esc(r.id)+'"><span class="mark">'+(a.incoming?'↙':'↗')+'</span><div>'+esc(a.type+a.who)+'<small>'+esc(date(r.stamp))+(r.note?' · '+esc(r.note):'')+'</small></div><b class="'+(a.incoming?'positive':'neg')+'">'+a.sum+'</b></button>'
 }).join('')||'<div class="empty"><h2>'+(data.rows.length?'No matching transactions':'Your history starts here')+'</h2><p class="muted">'+(data.rows.length?'Try another search or filter.':'Make a practice deposit to get started.')+'</p></div>'
 $('#rows').querySelectorAll('button').forEach(btn=>btn.onclick=()=>receipt(data.rows.find(r=>r.id===btn.dataset.id)))
}
function render(){
 const u=data.user
 main.innerHTML='<div class="shell"><header>'+brand+'<div><button class="plain" id="profile">Profile</button> <button class="plain" id="out">Sign out</button></div></header><div class="row wrap"><h1 class="break">Hi, '+esc(u.name)+'</h1><span class="tag positive">Practice account</span></div><div class="grid"><section class="funds"><span class="lime">Available balance</span><strong class="total">'+money(data.balance)+'</strong><div class="row wrap"><span>@'+esc(u.handle)+'</span><small class="lime">Simulated INR</small></div></section><section class="panel"><h2>Quick actions</h2><div class="actions">'+['Transfer','Deposit','Withdraw'].map((a,i)=>'<button class="'+(!i?'primary':'')+'" data-action="'+a+'"><span>'+['↗','＋','−'][i]+'</span>'+a+'</button>').join('')+'</div></section></div><section class="panel"><p class="print">Bhanu Bank · Practice statement for @'+esc(u.handle)+' · Balance '+money(data.balance)+'</p><div class="row wrap"><h2>Transactions</h2><div><button class="plain" id="reload">Refresh</button><button class="plain positive" onclick="window.print()">Print / PDF</button></div></div><div class="tools"><input type="search" id="search" aria-label="Search transactions" placeholder="Search transactions"><select id="filter" aria-label="Filter by type"><option value="">All types</option><option>Sent</option><option>Received</option><option>Deposit</option><option>Withdrawal</option></select></div><div id="rows"></div></section><p class="fine">Practice money only · Select any transaction to view its receipt.</p></div>'
 $('#out').onclick=()=>run(async()=>{await call('logout');auth()})
 $('#profile').onclick=profile
 $('#reload').onclick=()=>run(()=>refresh(true))
 $('#search').oninput=$('#filter').onchange=showRows
 document.querySelectorAll('[data-action]').forEach(btn=>btn.onclick=()=>transaction(btn.dataset.action))
 showRows()
}
async function refresh(keep=false){
 const id=++revision, next=await call('state')
 if(id!==revision)return
 if(next.signedOut){auth();return}
 if(keep&&modal.open)return
 if(keep&&data&&next.user.handle!==data.user.handle){modal.close();keep=false}
 if(keep&&data&&next.user.name===data.user.name){
 const changed=data.rows.length!==next.rows.length
 data=next
 if(changed){$('.total').textContent=money(data.balance);showRows()}
 return
 }
 data=next;render()
}
function dialog(title,content){
 modal.innerHTML='<div class="row"><h2>'+title+'</h2><button class="plain" aria-label="Close" id="close">✕</button></div>'+content+'<div class="error" role="alert"></div>'
 $('#close').onclick=()=>modal.close()
 if(!modal.open)modal.showModal()
}
function details(entries){return '<div class="detail">'+entries.map(([k,v])=>'<div class="row"><span>'+k+'</span><b>'+esc(v)+'</b></div>').join('')+'</div>'}
function profile(){
 dialog('Your profile','<p class="muted">@'+esc(data.user.handle)+' · Visible in the recipient list</p><form>'+field('Display name','name','text','required maxlength="32" value="'+esc(data.user.name)+'"')+'<button class="primary wide">Save changes</button></form>')
 $('dialog form').onsubmit=e=>{e.preventDefault();const name=e.target.elements.namedItem('name').value;run(async()=>{await call('profile',{name});modal.close();await refresh()})}
}
function receipt(r){
 const a=describe(r)
 dialog('Practice receipt','<p class="positive">Completed · '+esc(a.type)+'</p>'+details([['Amount',a.sum],['From',r.sender?'@'+r.sender:'Practice deposit'],['To',r.recipient?'@'+r.recipient:'Practice withdrawal'],['Date',date(r.stamp)],['Note',r.note||'—'],['Reference',r.id]])+'<button class="wide primary" onclick="window.print()">Print / Save PDF</button>')
}
function transaction(action){
 const send=action==='Transfer'
 if(send&&!data.others.length){
 dialog('Transfer','<p class="detail">No other practice accounts yet. Sign out and create a second account, or open this site in another browser and register there.</p><button id="again" class="wide primary">Refresh recipients</button>')
 $('#again').onclick=()=>run(async()=>{modal.close();await refresh(true);if(data)transaction(action)})
 return
 }
 const picker=send?'<label>Recipient<select name="to" required><option value="">Choose a recipient</option>'+data.others.map(o=>'<option value="'+esc(o.handle)+'">'+esc(o.name)+' (@'+esc(o.handle)+')</option>').join('')+'</select></label>':''
 dialog(action,'<p class="muted">Available '+money(data.balance)+'</p><form>'+picker+field('Amount in ₹','amount','text','inputmode="decimal" required placeholder="0.00"')+field('Note (optional)','note','text','maxlength="80"')+'<button class="wide primary">Review '+action.toLowerCase()+'</button></form>')
 $('dialog form').onsubmit=e=>{
 e.preventDefault()
 const b=Object.fromEntries(new FormData(e.target))
 if(!/^\d{1,7}(\.\d{1,2})?$/.test(b.amount)||+b.amount<=0||+b.amount>1000000)return error(Error('Enter ₹0.01 to ₹10,00,000 with up to two decimal places.'))
 const cents=Math.round(Number(b.amount)*100)
 if(action!=='Deposit' && cents>data.balance)return error(Error('Insufficient balance.'))
 b.id=crypto.randomUUID()
 const items=[['Account','@'+data.user.handle],['Amount',money(cents)]]
 if(send)items.push(['Recipient',data.others.find(o=>o.handle===b.to).name+' (@'+b.to+')'])
 if(b.note)items.push(['Note',b.note])
 dialog('Review '+action.toLowerCase(),details(items)+'<button id="confirm" class="wide primary">Confirm '+action.toLowerCase()+'</button><button class="wide" id="cancel">Cancel</button>')
 $('#cancel').onclick=()=>modal.close()
 $('#confirm').onclick=()=>run(async()=>{
 const result=await call(action,b)
 if(result.signedOut)return auth()
 modal.close()
 await refresh()
 const row=data?.rows.find(r=>r.id===b.id)
 if(row)receipt(row)
 })
 }
}
main.innerHTML='<div class="formside">Opening Bhanu Bank…</div>'
refresh().catch(()=>{main.innerHTML='<div class="formside"><p>Could not open the simulator.</p><button onclick="location.reload()">Try again</button></div>'})
setInterval(()=>{if(data&&!busy&&!modal.open&&!document.hidden)refresh(true).catch(()=>{})},12000)
</script></body></html>`
