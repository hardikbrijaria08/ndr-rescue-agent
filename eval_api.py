"""Organizer evaluation endpoints. Same Store and TMS client as the web chat."""
from dataclasses import dataclass, field
import hashlib
import logging
import re
import secrets
import threading
import time
import uuid
from pathlib import Path

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field
import httpx

from engine import Store, TMS


class Start(BaseModel):
    awb: str = Field(min_length=1, max_length=120)
    tms_api_key: str = Field(min_length=1, max_length=256)


class Message(BaseModel):
    text: str = Field(min_length=1, max_length=1600)


@dataclass
class Tenant:
    store: Store
    api: TMS
    lock: object = field(default_factory=threading.RLock)
    ids: dict = field(default_factory=dict)


class Evaluation:
    def __init__(self, directory, enabled=False, shared=None, api_factory=TMS,
                 max_tenants=128):
        self.root=Path(directory)
        self.enabled=enabled
        self.api_factory=api_factory
        self.max_tenants=max_tenants
        self.lock=threading.RLock()
        self.tenants={}
        self.sessions={}
        self.stripes=[threading.Lock() for _ in range(32)]
        if shared:
            key,store,api=shared
            self.tenants[self.digest(key)]=Tenant(store,api)

    @staticmethod
    def digest(key):
        return hashlib.sha256(key.encode()).hexdigest()

    def tenant_and_event(self,key,awb):
        digest=self.digest(key)
        # Serialize initialization for a key. Invalid keys never allocate a
        # database or occupy a tenant slot. Separate stripes bound concurrency.
        with self.stripes[int(digest[:4],16)%len(self.stripes)]:
            with self.lock: tenant=self.tenants.get(digest)
            if tenant is not None:
                with tenant.lock: return tenant,tenant.api.find_ndr(awb)
            api=self.api_factory(key)
            try:
                event=api.find_ndr(awb)
                if event is None: return None,None
                with self.lock:
                    if len(self.tenants)>=self.max_tenants:
                        raise HTTPException(503,"Evaluation capacity reached")
                    path=self.root/("eval-"+digest+".sqlite")
                    store=Store(str(path))
                    store.recover()
                    tenant=Tenant(store,api)
                    self.tenants[digest]=tenant
                return tenant,event
            finally:
                if tenant is None and hasattr(api,"client"):
                    api.client.close()

    @staticmethod
    def replies(store,case,after=0):
        with store.tx() as c:
            return [{"text":r[0]} for r in c.execute(
                "SELECT body FROM messages WHERE chat=? AND role='bot' AND seq>? ORDER BY seq",
                (case,after))]

    def start(self,body):
        if not self.enabled: raise HTTPException(404,"Evaluation disabled")
        awb,key=body.awb.strip(),body.tms_api_key.strip()
        if not re.fullmatch(r"[A-Za-z0-9_-]{1,120}",awb) or not key:
            raise HTTPException(400,"Invalid request")
        # Fetch with the supplied key, never with the desk's default key.
        tenant,event=self.tenant_and_event(key,awb)
        if event is None: raise HTTPException(404,"NDR not found for this key")
        with tenant.lock:
            case=tenant.store.add(event)
            with self.lock:
                if case not in tenant.ids:
                    if len(tenant.ids)>=10000: raise HTTPException(503,"Evaluation session limit")
                    token=secrets.token_urlsafe(32)
                    tenant.ids[case]=token
                    self.sessions[token]=(tenant,case)
                conversation_id=tenant.ids[case]
            return {"conversation_id":conversation_id,"messages":self.replies(tenant.store,case)}

    def message(self,conversation_id,body):
        if not self.enabled: raise HTTPException(404,"Evaluation disabled")
        with self.lock:
            session=self.sessions.get(conversation_id)
        if session is None: raise HTTPException(404,"Unknown conversation")
        tenant,case=session
        text=body.text.strip()
        if not text: raise HTTPException(400,"Empty message")
        with tenant.lock:
            store=tenant.store
            with store.tx() as c:
                after=c.execute("SELECT COALESCE(max(seq),0) FROM messages WHERE chat=?",(case,)).fetchone()[0]
            store.handle(case,text,str(uuid.uuid4()))
            # Drain only this case. If the shared desk worker already claimed
            # its job, wait for that worker instead of sending another write.
            deadline=time.monotonic()+120
            while True:
                if store.dispatch(tenant.api,chat=case): continue
                with store.tx() as c:
                    pending=c.execute("SELECT 1 FROM jobs WHERE chat=? AND status IN ('queued','running')",(case,)).fetchone()
                if not pending: break
                if time.monotonic()>=deadline: raise HTTPException(503,"Write still pending; review required")
                time.sleep(.05)
            return {"messages":self.replies(store,case,after)}

    def tick(self):
        with self.lock: tenants=list(self.tenants.values())
        for tenant in tenants:
            if tenant.lock.acquire(blocking=False):
                try: tenant.store.tick()
                finally: tenant.lock.release()

    def router(self):
        router=APIRouter()
        def safe(fn,*args):
            try: return fn(*args)
            except HTTPException: raise
            except httpx.HTTPStatusError as e:
                if e.response.status_code in (401,403): raise HTTPException(403,"Sandbox authorization failed")
                if e.response.status_code==404: raise HTTPException(404,"NDR not found")
                raise HTTPException(503,"Sandbox unavailable")
            except (KeyError,ValueError,TypeError):
                raise HTTPException(409,"Invalid or unavailable conversation")
            except Exception as e:
                logging.warning("Evaluation request failed (%s)",type(e).__name__)
                raise HTTPException(503,"Evaluation unavailable")
        @router.post("/api/eval/conversations")
        def start(body:Start): return safe(self.start,body)
        @router.post("/api/eval/conversations/{id}/messages")
        def message(id:str,body:Message): return safe(self.message,id,body)
        return router
