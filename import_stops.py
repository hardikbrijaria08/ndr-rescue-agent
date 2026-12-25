"""One-way import of the old application's SHA-256 suppression keys. No TMS calls."""
import re,sqlite3,sys,os
from pathlib import Path
from engine import Store

def migrate(path,store):
    with sqlite3.connect(Path(path).resolve(strict=True).as_uri()+"?mode=ro",uri=True) as source:
        names={r[0] for r in source.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        if "opt_outs" not in names:
            raise ValueError("No opt_outs table. Inspect existing records before switching.")
        keys=[x[0] for x in source.execute("SELECT customer_key FROM opt_outs")]
    if any(not re.fullmatch("[0-9a-f]{64}",k) for k in keys): raise ValueError("Unexpected key format")
    import hashlib,json
    with store.tx() as c:
        c.executemany("INSERT OR IGNORE INTO legacy VALUES(?)",[(k,) for k in keys])
        for row in c.execute("SELECT id,phone,state FROM chats").fetchall():
            if hashlib.sha256(row['phone'].encode()).hexdigest() in keys:
                store.save(c,row['id'],dict(lang=json.loads(row['state'])['lang'],phase='blocked'))
    return len(keys)

if __name__=="__main__":
    from server import store,MODE,DB
    import fcntl
    lock=open(str(DB)+".lock","a")
    fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
    print("Suppression keys read for",MODE,migrate(sys.argv[1],store))
