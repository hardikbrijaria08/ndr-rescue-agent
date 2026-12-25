"""Replay supplied cases using only their customer turns, city and language as input."""
import json,sys,collections,uuid,tempfile
from datetime import datetime
from pathlib import Path
from engine import Store,Demo,IST

def run(path):
    results=collections.Counter()
    counts=collections.Counter()
    failed=[]
    unique=set()
    with tempfile.TemporaryDirectory() as tmp:
        clock=[datetime(2026,12,24,9,tzinfo=IST).timestamp()]
        store=Store(str(Path(tmp)/"test.db"),None,lambda:clock[0])
        for n,line in enumerate(open(path,encoding="utf8")):
            x=json.loads(line)
            i=x["conversation_id"]
            unique.add(tuple(x["customer_turns"]))
            event=dict(awb=i,ndr_id=i,customer=dict(phone=str(9000000000+n),preferred_language=x["language"]),address=dict(city=x["city"]),payment_mode="COD")
            store.add(event)
            early=False
            for k,msg in enumerate(x["customer_turns"]):
                store.handle(i,msg,str(uuid.uuid4()))
                if store.dispatch(Demo()) and k!=len(x["customer_turns"])-1: early=True
            if not x["customer_turns"]:
                for _ in range(3):
                    with store.tx() as c: c.execute("UPDATE chats SET updated=updated-1801 WHERE id=?",(i,))
                    store.tick()
            with store.tx() as c:
                row=store.row(c,i)
                state=json.loads(row["state"])
                jobs=c.execute("SELECT * FROM jobs WHERE chat=?",(i,)).fetchall()
                sent=c.execute("SELECT count(*) FROM messages WHERE chat=? AND role='bot'",(i,)).fetchone()[0]
            gold=x["gold"]
            pred=jobs[0]["action"] if jobs else state.get("prompt")
            if row["reminded"] and state["phase"]=="human" and sent==2: pred="no_reply"
            p=json.loads(jobs[0]["params"]) if jobs else {}
            if "date" in p: p["day_offset"]=(datetime.fromisoformat(p["date"]).date()-store.today()).days
            ok=not early and len(jobs)<=1 and pred==gold["action"] and all(p.get(k)==gold[k] for k in ("slot","day_offset","line1","landmark","pincode") if k in gold)
            if not ok: failed.append((i,pred,gold["action"]))
            for key in ("all",x["language"],gold["action"]):
                counts[key]+=1
                results[key]+=int(ok)
    for key in counts: print(key,results[key],"/",counts[key])
    print("Distinct customer turn sequences",len(unique))
    print("Failed IDs and actions",failed)
    return failed
if __name__=="__main__": raise SystemExit(bool(run(sys.argv[1])))
