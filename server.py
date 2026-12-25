"""One worker; loopback by default, HTTPS gateway for deployed mode."""
import os, secrets, time, threading, logging, hmac, hashlib, json, statistics, webbrowser, uuid, math, re
from contextlib import asynccontextmanager
from pathlib import Path
from datetime import datetime
from fastapi import FastAPI, Request, HTTPException, Header
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.exceptions import RequestValidationError
from urllib.parse import urlsplit
from eval_api import Evaluation
from pydantic import BaseModel, Field
from engine import Store, TMS, Demo, poll
from words import say, LANG
import uvicorn

os.umask(0o077)
LIVE=os.getenv("RESCUE_SANDBOX")=="1"
ROOT=Path(__file__).resolve().parent
DATA=Path(os.getenv("RESCUE_DATA",ROOT/"private"))
DATA.mkdir(mode=0o700,parents=True,exist_ok=True)
MODE="sandbox" if LIVE else "demo"
KEY=os.environ["TMS_API_KEY"].strip() if LIVE else "demo"
if LIVE and not KEY: raise ValueError("Missing TMS key")
DB=DATA/(MODE+"-"+hashlib.sha256(KEY.encode()).hexdigest()[:12]+".sqlite")
api=TMS(KEY) if LIVE else Demo()
store=Store(str(DB))
PUBLIC=os.getenv("RESCUE_PUBLIC")=="1"
PORT=int(os.getenv("PORT","8501"))
BIND="0.0.0.0" if PUBLIC else "127.0.0.1"
ORIGIN=os.getenv("PUBLIC_ORIGIN","").rstrip("/") if PUBLIC else f"http://127.0.0.1:{PORT}"
parsed=urlsplit(ORIGIN)
if PUBLIC and (parsed.scheme!="https" or not parsed.netloc or parsed.path or parsed.query or parsed.fragment or parsed.username or not parsed.hostname):
    raise ValueError("Set PUBLIC_ORIGIN to the public HTTPS origin")
OPS=os.getenv("RESCUE_OPERATOR_TOKEN","") if PUBLIC else secrets.token_urlsafe(32)
if PUBLIC and (len(OPS)<32 or not re.fullmatch(r"[A-Za-z0-9_-]+",OPS)):
    raise ValueError("Set a strong private RESCUE_OPERATOR_TOKEN")
SECRET=hmac.new(OPS.encode(),b"customer-capabilities",hashlib.sha256).digest() if PUBLIC else secrets.token_bytes(32)
EXIT=threading.Event()
EVALUATION=Evaluation(DATA,os.getenv("ENABLE_EVAL")=="1",shared=(KEY,store,api) if LIVE else None)
health={}
def token(i): return hmac.new(SECRET,i.encode(),hashlib.sha256).hexdigest()
def check(auth,i=None):
    if not secrets.compare_digest(auth.encode(),("Bearer "+(OPS if i is None else token(i))).encode()):
        raise HTTPException(403,"Invalid session")
def worker(name,task,wait):
    while not EXIT.is_set():
        try:
            more=task()
            health[name]="ok"
            EXIT.wait(0.15 if more else wait)
        except Exception as e:
            health[name]=type(e).__name__
            logging.error("%s: %s",name,type(e).__name__)
            EXIT.wait(12)

def create():
    if LIVE:
        event=api.request("/v1/sandbox/ndr",{"reason_code":"CUSTOMER_NOT_REACHABLE","customer_name":"Demo Customer","language":"en"},str(uuid.uuid4()))
    else:
        n=secrets.token_hex(4).upper()
        event=dict(brand="Demo Store",ndr_id="TEST"+n,awb="DLV"+n,payment_mode="COD",
                   attempted_at=datetime.now().astimezone().isoformat(),reason_code="CUSTOMER_NOT_REACHABLE",
                   customer=dict(phone="9"+"%09d"%secrets.randbelow(10**9),preferred_language="en"),address=dict(city="Delhi"))
    return store.add(event)

@asynccontextmanager
async def life(app):
    EXIT.clear()
    store.recover()
    if not LIVE:
        with store.tx() as c: empty=not c.execute("SELECT 1 FROM chats").fetchone()
        if empty: create()
    jobs=[("writes",lambda:store.dispatch(api),.4),("reminders",store.tick,15)]
    if LIVE: jobs.append(("feed",lambda:poll(store,api),60))
    if EVALUATION.enabled: jobs.append(("evaluation_reminders",EVALUATION.tick,15))
    for args in jobs: threading.Thread(target=worker,args=args,daemon=True).start()
    if not PUBLIC and os.getenv("HIDE_LINK")!="1": print("Private operator URL (keep secret) "+ORIGIN+"/#"+OPS,flush=True)
    if not PUBLIC and os.getenv("NO_BROWSER")!="1": threading.Timer(1,webbrowser.open,args=(ORIGIN+"/#"+OPS,)).start()
    yield
    EXIT.set()

app=FastAPI(lifespan=life,docs_url=None,redoc_url=None,openapi_url=None)
app.include_router(EVALUATION.router())

@app.exception_handler(RequestValidationError)
async def invalid_request(request,exc):
    # FastAPI's default validation response can echo an invalid secret/body.
    return JSONResponse({"detail":"Invalid request fields"},status_code=422)

@app.get("/health")
def healthcheck(): return {"status":"ok","mode":MODE,"evaluation_enabled":EVALUATION.enabled}


@app.middleware("http")
async def protect(request: Request,call_next):
    from fastapi.responses import Response
    host=request.headers.get("host","")
    expected_host=urlsplit(ORIGIN).netloc
    if (host!=expected_host and not (PUBLIC and request.url.path=="/health" and host=="127.0.0.1:"+str(PORT))) or request.headers.get("origin",ORIGIN)!=ORIGIN:
        return Response(status_code=403)
    if request.method=="POST" and (not request.headers.get("content-length","").isdigit() or int(request.headers["content-length"])>16384):
        return Response(status_code=413)
    response=await call_next(request)
    response.headers.update({"Cache-Control":"no-store","Referrer-Policy":"no-referrer","X-Content-Type-Options":"nosniff",
        "Content-Security-Policy":"default-src 'self'; frame-ancestors 'none'; object-src 'none'; base-uri 'none'; style-src 'self' 'unsafe-inline'; script-src 'self'"})
    return response

@app.get("/")
def home(): return HTMLResponse((ROOT/"index.html").read_text())
@app.get("/ui.js")
def script():
    from fastapi.responses import Response
    return Response((ROOT/"ui.js").read_text(),media_type="text/javascript")

@app.get("/desk")
def desk(authorization:str=Header("")):
    check(authorization)
    with store.tx() as c:
        rows=[]
        times=[]
        timely=0
        verified_cases={r[0] for r in c.execute("SELECT DISTINCT chat FROM audit WHERE kind='delivered'")}
        unknown_cases={r[0] for r in c.execute("SELECT DISTINCT chat FROM jobs WHERE status='unknown'")}
        first_bot={r[0]:r[1] for r in c.execute("SELECT chat,min(ts) FROM messages WHERE role='bot' GROUP BY chat")}
        responded={r[0] for r in c.execute("SELECT DISTINCT chat FROM messages WHERE role='customer'")}
        delivery_ts={r[0]:r[1] for r in c.execute("SELECT chat,min(ts) FROM audit WHERE kind='delivered' GROUP BY chat")}
        resolved_times=[]
        last_handoff={}
        for audit in c.execute("SELECT chat,kind FROM audit WHERE kind IN ('takeover','resume','no_reply') ORDER BY ts DESC,rowid DESC"):
            last_handoff.setdefault(audit['chat'],audit['kind'])
        for r in c.execute("SELECT id,awb,state,event,outcome,created,finished,updated FROM chats ORDER BY updated DESC"):
            s=json.loads(r["state"])
            ev=json.loads(r["event"])
            elapsed=(r["finished"]-r["created"])/60 if r["finished"] is not None else None
            if elapsed is not None and (not math.isfinite(elapsed) or elapsed<0): elapsed=None
            review=None
            if r['id'] in unknown_cases: review='reconcile'
            elif s['phase']=='human':
                review={'no_reply':'no_reply','takeover':'takeover'}.get(last_handoff.get(r['id']),'agent_review')
            rows.append(dict(id=r["id"],brand=ev.get("brand",""),awb=r["awb"],phase=s["phase"],outcome=r["outcome"],lang=s["lang"],reason=ev.get("reason_code"),write_minutes=elapsed,verified=r["id"] in verified_cases,created_at=r["created"],review_reason=review))
            if elapsed is not None: times.append(elapsed)
            try:
                attempted=datetime.fromisoformat(ev["attempted_at"].replace("Z","+00:00")).timestamp()
                final=delivery_ts.get(r["id"]) or (r["finished"] if r["outcome"]=="rto" else None)
                if final is not None and 0<=final-attempted:
                    resolved_times.append((final-attempted)/60)
                delta=r["created"]-attempted
                if 0<=delta<=1800 and s["phase"]!="blocked": timely+=1
            except (KeyError,ValueError,TypeError): pass
        issues=c.execute("SELECT count(*) FROM jobs WHERE status='unknown'").fetchone()[0]
        errors=c.execute("SELECT count(*) FROM audit WHERE kind LIKE 'invalid events%'").fetchone()[0]
        synced=c.execute("SELECT v FROM meta WHERE k='poll'").fetchone()
        verified=len(verified_cases)
        contacted=len(first_bot)
        resolved=len(verified_cases | {r["id"] for r in rows if r["outcome"]=="rto"})
    cost=None
    try:
        spend=float(os.environ["PILOT_COST_INR"])
        if math.isfinite(spend) and spend>=0 and verified: cost=round(spend/verified,2)
    except (KeyError,ValueError): pass
    return dict(items=rows,mode=MODE,workers=health.copy(),unknown=issues,invalid_batches=errors,
                sync_age=int(time.time()-float(synced[0])) if synced else None,
                median=round(statistics.median(times),1) if times else None,timely=timely,verified=verified,
                cost=cost, contact_started=contacted, customer_replied=len(responded),
                resolved=resolved, rescue_pct=round(100*verified/contacted,1) if contacted else None,
                median_final=round(statistics.median(resolved_times),1) if resolved_times else None)

class Command(BaseModel):
    op:str
    i:str=Field(default="",max_length=120)
    msg:str=Field(default="",max_length=1600)
    nonce:str=Field(default="",max_length=90)
    version:float=0

EXPECTED_EVENT={
    'reattempt':'REATTEMPT_SCHEDULED', 'address_update':'ADDRESS_UPDATED',
    'prepaid':'PAYMENT_LINK_SENT', 'rto':'RTO_CONFIRMED', 'opt_out':'CUSTOMER_OPTED_OUT'
}

def safe_tms_code(value):
    # Timeline fields are untrusted. Never expose descriptions, payloads or PII.
    return value if isinstance(value,str) and re.fullmatch(r'[A-Z][A-Z0-9_]{0,63}',value) else 'UNRECOGNIZED'

def safe_time(value):
    if not isinstance(value,str) or len(value)>48: return None
    try:
        result=datetime.fromisoformat(value.replace("Z","+00:00"))
        return result.isoformat()
    except ValueError: return None

def timeline_for(i):
    with store.tx() as c:
        row=store.row(c,i)
        awb=row['awb']
        accepted={j[0] for j in c.execute("SELECT action FROM jobs WHERE chat=? AND status='ok'",(i,))}
    if not LIVE:
        return dict(mode='demo',status=None,events=[],matches=[],checked_at=None)
    if not isinstance(awb,str) or not re.fullmatch(r'[A-Za-z0-9_-]{1,120}',awb):
        raise ValueError('Invalid shipment reference')
    # Explicit operator read, using the same paced TMS client as polling and writes.
    # No database lock is held during network I/O, and no action is replayed.
    result=api.request('/v1/shipments/'+awb)
    raw=result.get('timeline')
    if not isinstance(raw,list): raise ValueError('Unexpected timeline response')
    details=[dict(event=safe_tms_code(item.get("event")),timestamp=safe_time(
        item.get("timestamp") or item.get("at") or item.get("ts") or item.get("created_at") or item.get("time")))
        for item in raw if isinstance(item,dict)]
    all_events=[item["event"] for item in details]
    matches=[dict(action=a,event=EXPECTED_EVENT[a],present=EXPECTED_EVENT[a] in all_events)
             for a in sorted(accepted) if a in EXPECTED_EVENT]
    return dict(mode='sandbox',status=safe_tms_code(result.get('status')),
                events=all_events,event_details=details,total_events=len(all_events),matches=matches,checked_at=time.time())

@app.post("/run")
def command(b:Command,authorization:str=Header("")):
    customer=b.op in ("read","send")
    check(authorization,b.i if customer else None)
    try:
        if b.op=="timeline": return timeline_for(b.i)
        if b.op=="create": return {"id":create()}
        if b.op in ("send","reply"):
            if not b.msg.strip() or not b.nonce: raise ValueError()
            store.handle(b.i,b.msg.strip(),b.nonce,b.op=="reply",b.version)
        elif b.op in ("take","resume"): store.takeover(b.i,b.op=="resume")
        elif b.op=="delivered":
            with store.tx() as c:
                r=store.row(c,b.i)
                if r["outcome"] not in ("reattempt","address_update","prepaid"): raise ValueError()
                if not c.execute("SELECT 1 FROM audit WHERE chat=? AND kind='delivered'",(b.i,)).fetchone():
                    c.execute("INSERT INTO audit VALUES(?,?,?)",(b.i,time.time(),"delivered"))
        elif b.op not in ("read","inspect"): raise ValueError()
        with store.tx() as c:
            r=store.row(c,b.i)
            s=json.loads(r["state"])
            l=s["lang"]
            messages=[dict(x) for x in c.execute("SELECT role,body,ts FROM messages WHERE chat=? ORDER BY seq",(b.i,))]
            result=dict(phase=s["phase"],lang=l,version=r["updated"],brand=json.loads(r["event"]).get("brand"),
                mode=MODE,messages=messages,labels={k:say(l,k) for k in ("help","yes","no","send","busy","blocked","type","morning","afternoon","evening")},
                options=s.get("options") or [],prompt=s.get("prompt"))
            if not customer:
                result.update(key=token(b.i),jobs=[dict(x) for x in c.execute("SELECT action,status FROM jobs WHERE chat=?",(b.i,))],
                    audit=[x[0] for x in c.execute("SELECT kind FROM audit WHERE chat=?",(b.i,))],outcome=r["outcome"])
            return result
    except (ValueError,KeyError): raise HTTPException(409,"Refresh and review the current conversation")
    except Exception as e:
        logging.error("Request error %s",type(e).__name__)
        raise HTTPException(503,"Service unavailable")

if __name__=="__main__":
    import fcntl
    lock=open(str(DB)+".lock","a")
    fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
    uvicorn.run(app,host=BIND,port=PORT,access_log=False)
