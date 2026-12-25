'use strict';

const $ = id => document.getElementById(id);
const [secret, ref] = location.hash.slice(1).split('/');
const customer = !!ref;
const locale = {en:'en-IN', hinglish:'en-IN', hi:'hi-IN', ta:'ta-IN'};
const langTitle = {en:'English', hinglish:'Hinglish', hi:'Hindi', ta:'Tamil'};
const phaseText = {
  open:'Open', active:'Active', collect:'Needs details', confirm:'Awaiting confirmation',
  sending:'Submitting', done:'Completed', human:'Human review', blocked:'Opted out', closed:'Closed'
};
const actionText = {
  reattempt:'Reattempt booked', address_update:'Address corrected',
  prepaid:'Prepaid requested', rto:'Return requested', opt_out:'Opt-out'
};
const jobText = {
  ok:'Accepted', queued:'Queued', running:'Submitting', unknown:'Needs reconciliation',
  unserved:'PIN not serviceable', suppressed:'Suppressed'
};
const auditText = {takeover:'Operator took over',resume:'Bot resumed',no_reply:'No reply · human review',delivered:'Delivery verification recorded'};
const reviewText = {reconcile:'Unknown TMS write',agent_review:'Agent review',takeover:'Operator takeover',no_reply:'No local reply'};
const acceptedActions = new Set(['reattempt','address_update','prepaid','rto']);
const activePhases = new Set(['open','active','collect','confirm']);
const clientStatus = {
  en:{human:'An operator is helping you.', done:'Your request has been recorded.', closed:'Conversation closed.'},
  hinglish:{human:'Hamari team aapki madad kar rahi hai.',done:'Aapki request record ho gayi hai.',closed:'Chat band ho gayi hai.'},
  hi:{human:'हमारी टीम आपकी मदद कर रही है।',done:'आपका अनुरोध दर्ज हो गया है।',closed:'बातचीत बंद हो गई है।'},
  ta:{human:'எங்கள் குழு உங்களுக்கு உதவுகிறது.',done:'உங்கள் கோரிக்கை பதிவு செய்யப்பட்டது.',closed:'உரையாடல் முடிந்தது.'}
};
const pageSize = 35;
let selected = ref ? decodeURIComponent(ref) : '';
let rows = [], version = 0, busy = false, refreshing = false, generation = 0;
let last = '', lastThread = '', previousQueue = '', page = 0, previousBrands = '';
let lastOverview = '', lastReview = '', initializedSelection = false, currentMode = '';
let timelinePending = '', timelineState = null;
document.body.className = customer ? 'chat' : 'deskview';
$('title').textContent = 'Dellivery';
if (customer) $('empty-view').querySelector('p').textContent = 'Connecting…';

const num = value => Number.isFinite(value) ? value.toLocaleString('en-IN') : '—';
const decimal = value => Number.isFinite(value) ? value.toLocaleString('en-IN',{maximumFractionDigits:1}) : '—';
function readable(value) {
  return String(value || '').toLowerCase().replace(/_/g,' ').replace(/^./, c=>c.toUpperCase());
}
function node(tag,text='',cls='') {
  const el=document.createElement(tag);
  el.textContent=text; el.className=cls; return el;
}
function button(parent,text,fn,cls='') {
  const el=node('button',text,cls); el.type='button'; el.onclick=fn; parent.append(el); return el;
}
function badge(phase) {
  const cls=activePhases.has(phase)?'active':phase==='human'?'review':phase;
  return node('span',phaseText[phase]||readable(phase),'badge '+cls);
}
function setConnection(status,text) {
  $('connection').dataset.state=status; $('connection').textContent=text;
}
async function api(path,body) {
  const response=await fetch(path,{
    method:body?'POST':'GET',
    headers:{Authorization:'Bearer '+secret,'Content-Type':'application/json'},
    body:body?JSON.stringify(body):undefined,cache:'no-store',credentials:'same-origin'
  });
  if(!response.ok) throw Error(response.status===403
    ? 'Open the latest private link from the server.'
    : response.status===409
      ? 'The conversation changed. Review the latest messages before retrying.'
      : 'Could not confirm the update. Review the conversation before retrying.');
  return response.json();
}
function switchCase(id) {
  if(busy||!id||id===selected)return;
  generation++; selected=id; version=0; last='';initializedSelection=true;timelineState=null;
  $('view').hidden=true; $('empty-view').hidden=false;
  queue(true); refresh();
}
function priority(x) {
  if(x.review_reason==='reconcile')return 0;
  if(x.review_reason==='agent_review')return 1;
  if(x.review_reason==='takeover')return 2;
  if(activePhases.has(x.phase)||x.phase==='sending')return 3;
  if(x.review_reason==='no_reply')return 4;
  return x.phase==='human'?2:5;
}
function sortedCases(items,sort) {
  if(sort==='oldest')return [...items].sort((a,b)=>(a.created_at||0)-(b.created_at||0));
  if(sort==='priority')return [...items].sort((a,b)=>priority(a)-priority(b)
    ||(priority(a)<5?(a.created_at||0)-(b.created_at||0):0));
  return items;
}
function intakeAge(x) {
  if(!Number.isFinite(x?.created_at))return '';
  const minutes=Math.max(0,Math.floor((Date.now()/1000-x.created_at)/60));
  return minutes<60?minutes+'m':minutes<1440?Math.floor(minutes/60)+'h':Math.floor(minutes/1440)+'d';
}
function scrollTo(id) {
  const el=$(id);if(typeof el.scrollIntoView==='function')el.scrollIntoView({block:'start'});
}
function jumpToCases({status='',outcome='',review=''}={}) {
  if(busy)return;
  resetFilters();$('filter').value=status;$('outcome-filter').value=outcome;$('review-filter').value=review;
  if(outcome)$('sort-filter').value='recent';
  const items=queue(true);
  if(items.length&&!items.slice(0,pageSize).some(x=>x.id===selected))switchCase(items[0].id);
  else if(!items.length){
    generation++;selected='';version=0;last='';timelineState=null;initializedSelection=true;
    $('view').hidden=true;$('empty-view').hidden=false;
  }
  renderReviewQuick();scrollTo('workspace-section');
}
function syncBrands() {
  const brands=[...new Set(rows.map(x=>x.brand).filter(Boolean))].sort((a,b)=>a.localeCompare(b));
  const signature=JSON.stringify(brands);
  if(signature===previousBrands)return;
  previousBrands=signature;
  const current=$('brand-filter').value;
  $('brand-filter').replaceChildren(new Option('All brands',''),...brands.map(x=>new Option(x,x)));
  if(brands.includes(current))$('brand-filter').value=current;
}
function queue(force=false) {
  const q=$('search').value.trim().toLowerCase(), filter=$('filter').value,
    lang=$('lang-filter').value, brand=$('brand-filter').value, outcome=$('outcome-filter').value,
    review=$('review-filter').value, sort=$('sort-filter').value;
  const matched=rows.filter(x=>{
    const statusOK=!filter||(filter==='open'?activePhases.has(x.phase):x.phase===filter);
    const outcomeOK=!outcome||(outcome==='verified'?x.verified===true:outcome==='accepted'?acceptedActions.has(x.outcome):outcome==='none'?!x.outcome:x.outcome===outcome);
    return statusOK&&outcomeOK&&(!lang||x.lang===lang)&&(!brand||x.brand===brand)&&(!review||x.review_reason===review)
      &&[x.brand,x.id,x.awb,x.reason].join(' ').toLowerCase().includes(q);
  });
  const items=sortedCases(matched,sort);
  const pages=Math.max(1,Math.ceil(items.length/pageSize));
  page=Math.max(0,Math.min(page,pages-1));
  const slice=items.slice(page*pageSize,(page+1)*pageSize);
  $('queue-count').textContent=num(items.length)+' matching';
  $('page-indicator').textContent=items.length?'Page '+(page+1)+' of '+pages:'0 cases';
  $('prev').disabled=page===0;
  $('next').disabled=page+1>=pages;
  const signature=JSON.stringify([selected,slice,page,q,filter,lang,brand,outcome,review,sort]);
  if(!force&&signature===previousQueue)return items;
  previousQueue=signature;
  const pos=force?0:$('queue').scrollTop;
  $('queue').replaceChildren();
  if(!slice.length)$('queue').append(node('p','No conversations match these filters.','empty-state'));
  for(const x of slice) {
    const b=button($('queue'),'',()=>switchCase(x.id),'case-row'+(selected===x.id?' focus':''));
    b.setAttribute('aria-pressed',String(selected===x.id));
    const top=node('div','','case-row-top');
    top.append(node('span',x.brand||'Unknown brand','case-brand'),badge(x.phase));
    const meta=node('div','','case-row-meta');
    meta.append(node('span',x.awb||x.id),node('span',langTitle[x.lang]||x.lang||'Language unknown'));
    b.append(top,meta);
    if(x.review_reason)b.append(node('div',reviewText[x.review_reason]||readable(x.review_reason),'review-label '+x.review_reason));
    if(x.reason)b.append(node('div',readable(x.reason),'case-reason'));
  }
  $('queue').scrollTop=pos;
  return items;
}
function resetFilters() {
  for(const id of ['search','filter','lang-filter','brand-filter','outcome-filter','review-filter'])$(id).value='';
  $('sort-filter').value='priority';
  page=0; previousQueue='';
}
function renderReviewQuick() {
  const counts=Object.entries(reviewText).map(([code,label])=>[code,label,rows.filter(x=>x.review_reason===code).length]);
  const chosen=$('review-filter').value, sig=JSON.stringify([counts,chosen]);
  if(sig===lastReview)return;
  lastReview=sig;
  $('review-quick').replaceChildren(node('span','Review categories'));
  for(const [code,label,n] of counts){
    const b=button($('review-quick'),'',()=>jumpToCases({review:code}),'review-chip '+code+(chosen===code?' is-selected':''));
    b.append(node('span',label),node('strong',num(n)));
    b.setAttribute('aria-pressed',String(chosen===code));
  }
}
function drawBars(id,items,{empty='No data yet.',colors=[]}={}) {
  const dest=$(id); dest.replaceChildren();
  if(!items.some(x=>x[1]>0)) {
    dest.append(node('p',empty,'muted'));
  }
  const max=Math.max(1,...items.map(x=>x[1]));
  items.forEach(([label,count],i)=>{
    const row=node('div','','bar-row'),track=node('div','','bar-track'),fill=node('span','','bar-fill');
    fill.style.width=(100*count/max)+'%';
    if(colors[i])fill.style.setProperty('--bar',colors[i]);
    track.append(fill);
    row.append(node('span',label,'bar-label'),track,node('span',num(count),'bar-count'));
    dest.append(row);
  });
}
function kpi(label,value,note='',cls='',filter={}) {
  const card=node('button','','kpi kpi-link '+cls);card.type='button';
  card.onclick=()=>jumpToCases(filter);card.title='View '+label.toLowerCase()+' in the queue';
  card.append(node('span',label,'kpi-label'),node('strong',num(value),'kpi-value'),node('span',note,'kpi-note'));
  return card;
}
function statKpi(label,value,note,cls='') {
  const card=node('div','','kpi '+cls);
  card.append(node('span',label,'kpi-label'),node('strong',value,'kpi-value'),node('span',note,'kpi-note'));
  return card;
}
function healthItem(label,value,cls='',dot='') {
  const item=node('div','','health-item '+cls);
  if(dot)item.append(node('span','','health-dot '+dot));
  item.append(node('span',label),node('strong',value));
  return item;
}
function overview(d) {
  rows=Array.isArray(d.items)?d.items:[];
  currentMode=d.mode;
  if(!initializedSelection&&rows.length){selected=selected||sortedCases(rows,'priority')[0].id;version=0;last='';initializedSelection=true;}
  $('mode').textContent=d.mode==='demo'?'Demo mode':'TMS sandbox';
  $('scope-note').textContent=d.mode==='demo'
    ? 'Simulated cases and writes · no live TMS activity'
    : 'Sandbox cases · TMS write acknowledgments, not real customer contact';
  syncBrands();
  const count=fn=>rows.filter(fn).length;
  const active=count(x=>activePhases.has(x.phase));
  const review=count(x=>x.phase==='human');
  const noReply=count(x=>x.phase==='human'&&x.review_reason==='no_reply');
  const accepted=count(x=>acceptedActions.has(x.outcome));
  const suppressed=count(x=>x.phase==='blocked');
  const actions=[
    ['Reattempt booked',count(x=>x.outcome==='reattempt')],
    ['Address corrected',count(x=>x.outcome==='address_update')],
    ['Prepaid requested',count(x=>x.outcome==='prepaid')],
    ['Return requested',count(x=>x.outcome==='rto')],
    ['Opted-out cases',suppressed]
  ];
  const languages=Object.entries(langTitle).map(([code,label])=>[label,count(x=>x.lang===code)]);
  const other=rows.length-languages.reduce((a,x)=>a+x[1],0);
  if(other)languages.push(['Other / unknown',other]);
  const reasons=new Map();
  for(const x of rows)if(x.reason)reasons.set(x.reason,(reasons.get(x.reason)||0)+1);
  const topReasons=[...reasons.entries()].sort((a,b)=>b[1]-a[1]).slice(0,3);
  const writeTimes=rows.map(x=>x.write_minutes).filter(v=>typeof v==='number'&&Number.isFinite(v)&&v>=0);
  const timing=[
    ['0–5 min',writeTimes.filter(t=>t<=5).length],
    ['>5–30 min',writeTimes.filter(t=>t>5&&t<=30).length],
    ['>30–120 min',writeTimes.filter(t=>t>30&&t<=120).length],
    ['Over 120 min',writeTimes.filter(t=>t>120).length]
  ];
  const sig=JSON.stringify([rows.length,active,review,noReply,accepted,d.verified,d.median,d.cost,d.contact_started,d.customer_replied,d.resolved,d.rescue_pct,d.median_final,actions,languages,topReasons,timing]);
  if(sig!==lastOverview){
    lastOverview=sig;
    $('metrics').replaceChildren(
      kpi('Total cases',rows.length,'All cases in this mode'),
      kpi('Active conversations',active,'Open or awaiting input','',{status:'open'}),
      kpi('Human review',review,num(noReply)+' no local reply · '+num(review-noReply)+' other','review',{status:'human'}),
      kpi('Accepted actions',accepted,'Rebook, address, prepaid or return','',{outcome:'accepted'}),
      kpi('Verified deliveries',Number.isFinite(d.verified)?d.verified:0,d.mode==='demo'?'Simulated verification':'Recorded after verification','tint',{outcome:'verified'}),
      statKpi('Contact initiated',num(d.contact_started),'Local chats started; not outbound receipts'),
      statKpi('Customers contacted',num(d.customer_replied),'Cases with a customer reply in chat'),
      statKpi('Resolved cases',num(d.resolved),'Verified delivery or TMS-confirmed return'),
      statKpi('Rescued %',Number.isFinite(d.rescue_pct)?decimal(d.rescue_pct)+'%':'—','Verified deliveries / chats started','tint'),
      statKpi('Median time to resolve',Number.isFinite(d.median_final)?decimal(d.median_final)+' min':'—','Failure to verified delivery / confirmed return')
    );
    drawBars('outcomes',actions,{empty:'No actions recorded yet.',colors:['#13826a','#41978a','#3e7292','#bb8152','#a86b75']});
    drawBars('language-chart',languages,{empty:'No conversations yet.',colors:['#147d68','#41978a','#588ba6','#7e88a5','#9aa8ad']});
    $('reason-list').replaceChildren(node('h3','Top reasons for failed delivery'));
    if(!topReasons.length)$('reason-list').append(node('p','No reason data available.','muted'));
    for(const [label,n] of topReasons) {
      const line=node('div','','reason-line');
      line.append(node('span',readable(label)),node('strong',num(n))); $('reason-list').append(line);
    }
    $('median').textContent=decimal(d.median);
    drawBars('timing-chart',timing,{empty:'No accepted-write durations available.',colors:['#13826a','#41978a','#d59b46','#b66a55']});
    $('timing-note').textContent=(writeTimes.length?num(writeTimes.length)+' accepted cases. ':'')+'Intake to accepted action, not final delivery resolution.';
    $('target-rto-status').textContent='Not measured · '+num(actions[3][1])+' returns requested';
    $('target-reattempt-status').textContent='Not measured · '+num(actions[0][1])+' booked';
    $('target-resolution-status').textContent=Number.isFinite(d.median)?'Not measured · '+decimal(d.median)+' min to accepted write':'Not measured';
    $('target-cost-status').textContent=Number.isFinite(d.cost)?'Recorded '+(d.mode==='demo'?'demo':'sandbox')+' cost: ₹'+decimal(d.cost):'Not measured';
  }
  const hp=$('health-panel');
  hp.replaceChildren();
  const workers=d.workers||{};
  const workerNames=d.mode==='demo'?['writes','reminders']:['feed','writes','reminders'];
  for(const k of workerNames){
    const v=workers[k];
    hp.append(healthItem(readable(k),v==='ok'?'OK':v?'Check':'Starting',v&&v!=='ok'?'bad':'',v==='ok'?'good':v?'bad':'warn'));
  }
  if(d.mode!=='demo'){
    const age=Number.isFinite(d.sync_age)?d.sync_age:null;
    hp.append(healthItem('Last feed update',age===null?'Syncing':num(age)+'s ago',age!==null&&age>180?'warn':''));
  }
  hp.append(healthItem('Unknown writes',num(d.unknown),d.unknown>0?'bad':''));
  hp.append(healthItem('Invalid batches',num(d.invalid_batches),d.invalid_batches>0?'warn':''));
  hp.append(healthItem('Chat created ≤30 min',num(d.timely)));
  hp.append(healthItem('₹ / verified delivery',Number.isFinite(d.cost)?d.cost.toLocaleString('en-IN',{maximumFractionDigits:2}):'—',d.cost>10?'warn':''));
  const note=node('p','Timeliness is local chat creation for non-blocked cases, not proven customer contact. Cost appears only when entered and a verified delivery is recorded.');
  note.id='health-note';hp.append(note);
  queue();renderReviewQuick();
}
function renderMessages(d) {
  const el=$('thread'),same=lastThread===selected;
  const oldTop=el.scrollTop, nearBottom=el.scrollHeight-el.clientHeight-oldTop<100;
  el.replaceChildren();
  if(!d.messages.length) {
    el.append(node('p',customer?(d.phase==='blocked'?d.labels.blocked:''):(d.phase==='blocked'?'No messages were sent to this opted-out contact.':'No messages recorded.'),'empty-state'));
  }
  for(const m of d.messages) {
    const mine=customer?m.role==='customer':m.role!=='customer';
    const div=node('div','','msg'+(mine?' mine':''));
    if(!customer)div.append(node('span',({customer:'Customer',bot:'Agent',desk:'Operator'})[m.role]||readable(m.role),'role-label'));
    div.append(document.createTextNode(m.body));
    const timestamp=new Date(m.ts*1000);
    div.append(node('small',timestamp.toLocaleString(locale[d.lang]||'en-IN',{day:'numeric',month:'short',hour:'2-digit',minute:'2-digit'})));
    el.append(div);
  }
  el.scrollTop=(!same||nearBottom)?el.scrollHeight:oldTop;
  lastThread=selected;
}
function renderTimeline() {
  const btn=$('timeline-button'),box=$('timeline-content');
  btn.disabled=currentMode!=='sandbox'||!selected||!!timelinePending;
  btn.textContent=timelinePending===selected?'Checking TMS…':'Check live timeline';
  box.replaceChildren();
  if(currentMode!=='sandbox'){
    box.append(node('p','Available in sandbox mode. Demo mode does not query the TMS.'));return;
  }
  if(timelinePending===selected){box.append(node('p','Fetching shipment status from TMS. No write is being performed.'));return;}
  if(timelinePending){box.append(node('p','Another shipment timeline check is in progress.'));return;}
  if(!timelineState||timelineState.id!==selected){
    box.append(node('p','Read-only shipment status and event history. No action is replayed.'));return;
  }
  if(timelineState.error){box.append(node('p',timelineState.error,'timeline-match missing'));return;}
  const d=timelineState.data;
  const stamp=Number.isFinite(d.checked_at)?new Date(d.checked_at*1000).toLocaleString('en-IN'):'—';
  box.append(node('div','TMS status: '+(d.status||'Unavailable'),'timeline-status'));
  const events=node('div','','timeline-events');
  const details=d.event_details|| (d.events||[]).map(event=>({event}));
  for(const item of details){
    const text=item.timestamp?item.event+' · '+new Date(item.timestamp).toLocaleString('en-IN'):item.event;
    events.append(node('span',text,'timeline-event'));
  }
  if(!events.children.length)events.append(node('p','No event codes returned.','muted'));
  box.append(events);
  if(!d.matches?.length)box.append(node('p','No accepted local action to compare.','muted'));
  else for(const m of d.matches){
    box.append(node('span',(m.present?'✓ Matched: ':'Not found — review before retrying: ')+(actionText[m.action]||readable(m.action))+' → '+m.event,'timeline-match'+(m.present?'':' missing')));
  }
  box.append(node('small',num(d.total_events)+' TMS events · checked '+stamp));
}
async function loadTimeline() {
  if(!selected||currentMode!=='sandbox'||timelinePending)return;
  const i=selected;timelinePending=i;timelineState=null;renderTimeline();
  try{
    const data=await api('/run',{op:'timeline',i});
    if(selected===i)timelineState={id:i,data};
  }catch(e){
    if(selected===i)timelineState={id:i,error:'Could not retrieve the TMS timeline. No shipment write was attempted. Review service health and try again.'};
  }finally{timelinePending='';if(!customer)renderTimeline();}
}
function show(d) {
  const l=d.labels;
  version=d.version;
  const row=customer?null:rows.find(x=>x.id===selected);
  const sig=JSON.stringify([selected,d,row]);
  if(last===sig)return;
  last=sig;
  $('view').hidden=false;$('empty-view').hidden=true;
  $('brand').textContent=d.brand||'Dellivery';
  const locked=d.phase==='blocked',sending=d.phase==='sending',closed=['done','closed'].includes(d.phase);
  if(customer) {
    $('mode').textContent=d.mode==='demo'?'Demo mode':'TMS sandbox';
    document.documentElement.lang=d.lang==='hinglish'?'hi-Latn':d.lang;
    const status=clientStatus[d.lang]||clientStatus.en;
    $('state').textContent=locked?l.blocked:sending?l.busy:status[d.phase]||'';
    $('state').className='';
    $('text').placeholder=l.type;$('text').setAttribute('aria-label',l.type);
    $('submit').textContent=l.send;
    $('composer').hidden=locked||sending||closed;
    $('quick').replaceChildren();$('languages').replaceChildren();
    const quick=(label,val=label,cls='')=>button($('quick'),label,()=>act('send',val),cls);
    if(!locked&&!sending) {
      if(!closed&&d.phase!=='human'){
        for(const [code,label] of [['en','English'],['hinglish','Hinglish'],['hi','हिन्दी'],['ta','தமிழ்']]){
          const b=button($('languages'),label,()=>act('send',label),code===d.lang?'current':'');
          b.setAttribute('aria-pressed',String(code===d.lang));
        }
      }
      if(d.phase==='confirm'){quick(l.yes);quick(l.no)}
      if(d.phase==='collect'&&d.prompt==='slot')for(const key of ['morning','afternoon','evening'])quick(l[key]);
      if(d.phase==='collect')for(const day of d.options||[])quick(day);
      if(d.phase!=='human')quick(l.help,'Help');
      quick('STOP','STOP','stop');
    }
  } else {
    currentMode=d.mode;
    $('state').replaceChildren(badge(d.phase));
    const age=intakeAge(row);
    $('case-meta').textContent=[row?.awb||'',langTitle[d.lang]||d.lang,row?.reason?readable(row.reason):'',row?.review_reason?reviewText[row.review_reason]:'',age?'Intake age '+age:''].filter(Boolean).join(' · ');
    $('link').href='/#'+d.key+'/'+encodeURIComponent(selected);
    $('log').replaceChildren();
    for(const j of d.jobs) {
      const item=node('span',(actionText[j.action]||readable(j.action))+' · '+(jobText[j.status]||readable(j.status)),'activity-item '+j.status);
      item.title=j.action+' / '+j.status;
      $('log').append(item);
    }
    for(const a of d.audit)$('log').append(node('span',auditText[a]||readable(a),'activity-item'));
    if(!d.jobs.length&&!d.audit.length)$('log').append(node('span','No action recorded yet.','muted'));
    renderTimeline();
    $('tools').replaceChildren();
    if(!locked&&!sending){
      if(d.phase!=='human')button($('tools'),'Take over',()=>act('take'),'secondary');
      else if(!d.outcome&&!d.jobs.some(j=>j.status==='unknown'))button($('tools'),'Resume bot',()=>act('resume'),'primary');
      if(['prepaid','address_update','reattempt'].includes(d.outcome)&&!d.audit.includes('delivered'))
        button($('tools'),'Record verified delivery',()=>{
          if(confirm(d.mode==='demo'?'Record a simulated delivery verification for this demo?':'Have you independently verified actual delivery with the courier?'))act('delivered');
        },'secondary');
    }
    $('deskReply').hidden=d.phase!=='human';$('templates').replaceChildren();
    for(const [k,v] of Object.entries({hello:'Offer help',day:'Offer dates',address:'Ask for address',pin:'Check PIN',prepaid_info:'Explain payment',return_info:'Explain return',no_promise:'Explain policy',redirect:'Delivery options'}))
      button($('templates'),v,()=>act('reply',k));
  }
  renderMessages(d);
}
async function refresh() {
  if(refreshing||busy)return;
  refreshing=true;
  const epoch=generation;
  try{
    if(!customer) {
      const d=await api('/desk');
      if(epoch!==generation||busy)return;
      overview(d);
      setConnection('ok','Updated '+new Date().toLocaleTimeString('en-IN',{hour:'2-digit',minute:'2-digit',second:'2-digit'}));
    }
    const i=selected;
    if(i){
      const d=await api('/run',{op:customer?'read':'inspect',i});
      if(epoch===generation&&!busy&&i===selected&&d.version>=version)show(d);
    }
  }catch(e){
    if(epoch===generation){
      setConnection('error','Connection issue');
      $('error').textContent=e.message;
    }
  }finally{refreshing=false}
}
async function act(op,msg='') {
  if(busy)return;
  generation++; busy=true; $('error').textContent='';
  $('submit').disabled=true;$('create').disabled=true;
  try{
    const data=await api('/run',{op,i:selected,msg,nonce:crypto.randomUUID(),version});
    if(op==='create'){
      selected=data.id; version=0; last=''; lastThread='';initializedSelection=true;timelineState=null;
      $('view').hidden=true;$('empty-view').hidden=false;
      resetFilters();$('sort-filter').value='recent';
    }else{
      show(data);
      if(op==='send')$('text').value='';
    }
  }catch(e){$('error').textContent=e.message}
  finally{busy=false;$('submit').disabled=false;$('create').disabled=false;refresh()}
}
function scenarioValues(volume,infra,chat,review,minutes,hourly,rescue) {
  if(![volume,infra,chat,review,minutes,hourly,rescue].every(Number.isFinite)||!Number.isInteger(volume)||volume<1||volume>100000000
    ||infra<0||infra>10000000000||chat<0||chat>1000000||review<0||review>100||rescue<0||rescue>100
    ||minutes<0||minutes>1440||hourly<0||hourly>1000000)return null;
  const messaging=volume*chat, labor=volume*(review/100)*minutes*hourly/60;
  const cost=infra+messaging+labor, deliveries=volume*rescue/100;
  return {infra,messaging,labor,cost,deliveries,per:deliveries>0?cost/deliveries:null};
}
const money = value => Number.isFinite(value)?'₹'+value.toLocaleString('en-IN',{maximumFractionDigits:2}):'—';
const estimateIds=['est-volume','est-infra','est-chat','est-review','est-minutes','est-hourly','est-rescue'];
function updateEstimate(){
  const args=estimateIds.map(id=>{const v=$(id).value.trim();return v===''?NaN:Number(v)});
  const d=scenarioValues(...args), compare=$('est-compare');
  if(!d){
    $('est-spend').textContent='—';$('est-deliveries').textContent='—';$('est-per-rescue').textContent='—';
    compare.textContent='Invalid assumptions';compare.className='estimate-compare warn';
    $('est-breakdown').textContent='Enter valid nonnegative values and percentages between 0 and 100.';return;
  }
  $('est-spend').textContent=money(d.cost);
  $('est-deliveries').textContent=decimal(d.deliveries);
  $('est-per-rescue').textContent=money(d.per);
  compare.textContent=d.per===null?'No rescues assumed':d.per<=10?'Within ₹10 target (scenario)':'Above ₹10 target (scenario)';
  compare.className='estimate-compare '+(d.per===null||d.per>10?'warn':'good');
  $('est-breakdown').textContent='Compute '+money(d.infra)+' + messaging '+money(d.messaging)+' + human handling '+money(d.labor)+'.';
}
$('create').onclick=()=>act('create');
for(const id of ['search','filter','lang-filter','brand-filter','outcome-filter','review-filter','sort-filter']){
  const f=()=>{page=0;queue(true);renderReviewQuick()};
  if(id==='search')$(id).oninput=f;else $(id).onchange=f;
}
$('prev').onclick=()=>{page--;queue(true)};
$('next').onclick=()=>{page++;queue(true)};
$('composer').onsubmit=e=>{e.preventDefault();if($('text').value.trim())act('send',$('text').value)};
$('timeline-button').onclick=loadTimeline;
$('nav-overview').onclick=()=>scrollTo('metrics');
$('nav-impact').onclick=()=>scrollTo('business-impact');
$('nav-cases').onclick=()=>scrollTo('workspace-section');
if(!customer){for(const id of estimateIds)$(id).oninput=updateEstimate;updateEstimate();}
refresh();
setInterval(refresh,customer?1600:2800);
