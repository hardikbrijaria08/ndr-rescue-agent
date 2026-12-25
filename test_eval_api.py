"""Exact organizer contract, tenant isolation, synchronous writes and response loss."""
import json
import os
import tempfile
import unittest
from datetime import datetime
from pathlib import Path
from unittest.mock import Mock, patch
from urllib.parse import parse_qs

import httpx
from fastapi import FastAPI
from fastapi.testclient import TestClient

from dialogue import dates, IST, turn
from engine import Demo, Store, TMS
from eval_api import Evaluation
from test_rescue import event


class FakeSandbox(Demo):
    def __init__(self,key):
        self.key=key
        self.writes=[]
        self.rows={
            "DLVone":dict(event("one",lang="hinglish"),reason_code="FUTURE_DELIVERY_REQUESTED"),
            "DLVtwo":dict(event("two",lang="hi"),reason_code="ADDRESS_ISSUE"),
            "DLVthree":dict(event("three",lang="ta"),reason_code="COD_NOT_READY"),
            "DLVfour":dict(event("four"),reason_code="CUSTOMER_REFUSED"),
        }

    def find_ndr(self,awb):
        if self.key=="invalid":
            req=httpx.Request("GET","https://test.invalid")
            raise httpx.HTTPStatusError("unauthorized",request=req,response=httpx.Response(401,request=req))
        return self.rows.get(awb)

    def write(self,awb,a,p,key,guard):
        if not guard(): raise ValueError("suppressed")
        self.writes.append((awb,a,p.copy(),key))
        return {"ok":True}


class EvalRoutes(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name)
        env=patch.dict(os.environ,{"USE_OLLAMA":"0"})
        env.start();self.addCleanup(env.stop)
        self.created={}
        def factory(key):
            result=FakeSandbox(key)
            self.created[key]=result
            return result
        self.ev=Evaluation(self.root,enabled=True,api_factory=factory)
        app=FastAPI()
        app.include_router(self.ev.router())
        self.client=TestClient(app)
        self.addCleanup(self.client.close)

    def start(self,awb="DLVone",key="key-a"):
        response=self.client.post("/api/eval/conversations",json={"awb":awb,"tms_api_key":key})
        self.assertEqual(response.status_code,200,response.text)
        result=response.json()
        self.assertEqual(set(result),{"conversation_id","messages"})
        self.assertTrue(all(set(x)=={"text"} for x in result["messages"]))
        return result

    def send(self,conversation_id,text):
        response=self.client.post("/api/eval/conversations/"+conversation_id+"/messages",json={"text":text})
        self.assertEqual(response.status_code,200,response.text)
        self.assertEqual(set(response.json()),{"messages"})
        return [r["text"] for r in response.json()["messages"]]

    def test_enabled_flag_and_invalid_key(self):
        self.ev.enabled=False
        self.assertEqual(self.client.post("/api/eval/conversations",json={"awb":"DLVone","tms_api_key":"key-a"}).status_code,404)
        self.ev.enabled=True
        response=self.client.post("/api/eval/conversations",json={"awb":"DLVone","tms_api_key":"invalid"})
        self.assertEqual(response.status_code,403)
        self.assertEqual(list(self.root.glob("*.sqlite")),[])
        self.assertEqual(self.client.post("/api/eval/conversations/unknown/messages",json={"text":"yes"}).status_code,404)

    def test_exact_contract_sync_confirm_and_duplicate(self):
        start=self.start()
        i=start["conversation_id"]
        self.assertIn("date",start["messages"][0]["text"])
        self.assertEqual(self.start()["conversation_id"],i)
        day=dates(datetime.now(IST).date())[0]
        self.send(i,day+" subah")
        self.assertEqual(self.created["key-a"].writes,[])
        replies=self.send(i,"han done")
        self.assertTrue(replies)
        self.assertIn(day,replies[-1])
        self.assertEqual(self.created["key-a"].writes[0][1],"reattempt")
        self.assertEqual(self.send(i,"yes"),[])
        self.assertEqual(len(self.created["key-a"].writes),1)

    def test_address_serviceability_and_confirm(self):
        i=self.start("DLVtwo")["conversation_id"]
        self.assertTrue(self.send(i,"Flat 202, near post office, 999999"))
        replies=self.send(i,"हाँ")
        self.assertTrue(replies)
        self.assertEqual(self.created["key-a"].writes,[])
        self.send(i,"400013")
        self.send(i,"हाँ")
        write=self.created["key-a"].writes[0]
        self.assertEqual(write[1],"address_update")
        self.assertEqual(write[2]["pincode"],"400013")

    def test_tamil_prepaid_and_refusal(self):
        i=self.start("DLVthree")["conversation_id"]
        self.assertTrue(self.send(i,"ஆன்லைன் கட்டணம் செலுத்தலாமா?"))
        self.assertEqual(self.created["key-a"].writes,[])
        self.assertTrue(self.send(i,"ஆம்"))
        i=self.start("DLVfour")["conversation_id"]
        self.send(i,"I never ordered this")
        self.send(i,"yes")
        self.assertEqual([w[1] for w in self.created["key-a"].writes],["prepaid","rto"])

    def test_stop_applies_to_phone_not_other_tenant(self):
        a=self.start("DLVone","key-a")["conversation_id"]
        b=self.start("DLVtwo","key-a")["conversation_id"]
        c=self.start("DLVone","key-b")["conversation_id"]
        self.assertNotEqual(a,c)
        self.assertEqual(self.send(a,"STOP"),[])
        self.assertEqual(self.send(b,"tomorrow morning"),[])
        self.assertTrue(self.send(c,dates(datetime.now(IST).date())[0]+" morning"))
        self.assertEqual([w[1] for w in self.created["key-a"].writes],["opt_out"])
        self.assertEqual(self.created["key-b"].writes,[])


class LostResponse(unittest.TestCase):
    def test_write_applied_before_timeout_only_one_remote_event(self):
        seen={}
        timeline=[]
        tries=[]
        def transport(req):
            if req.method=="GET":
                q=parse_qs(req.url.query.decode())
                self.assertEqual(q["awb"],["DLVone"])
                self.assertEqual(req.headers["Authorization"],"Bearer synthetic-key")
                return httpx.Response(200,json={"data":[event()],"next_page":None})
            key=req.headers["Idempotency-Key"]
            tries.append(key)
            if key not in seen:
                seen[key]=req.content
                timeline.append("REATTEMPT_SCHEDULED")
                raise httpx.ReadTimeout("response lost after commit")
            self.assertEqual(seen[key],req.content)
            return httpx.Response(200,json={"ok":True})
        api=TMS("synthetic-key")
        api.client.close()
        api.client=httpx.Client(base_url="https://test.invalid",headers={"Authorization":"Bearer synthetic-key"},transport=httpx.MockTransport(transport))
        self.addCleanup(api.client.close)
        with tempfile.TemporaryDirectory() as tmp:
            store=Store(str(Path(tmp)/"s.sqlite"),None,clock=lambda:datetime(2026,12,24,12,tzinfo=IST).timestamp())
            clock=[0.]
            with patch("engine.time.monotonic",lambda:clock[0]),patch("engine.time.sleep",lambda seconds:clock.__setitem__(0,clock[0]+seconds)):
                store.add(api.find_ndr("DLVone"))
                store.handle("one","tomorrow morning","msg-1")
                self.assertFalse(store.dispatch(api))
                store.handle("one","yes","msg-2")
                self.assertTrue(store.dispatch(api,chat="one"))
                store.handle("one","yes","msg-3")
                self.assertFalse(store.dispatch(api))
            self.assertEqual(len(tries),2)
            self.assertEqual(len(set(tries)),1)
            self.assertEqual(timeline,["REATTEMPT_SCHEDULED"])


class PolicyChecks(unittest.TestCase):
    def test_reason_openings(self):
        from words import opening
        variants=[opening(dict(reason_code=r),"en") for r in
            ("CUSTOMER_NOT_REACHABLE","ADDRESS_ISSUE","COD_NOT_READY","CUSTOMER_REFUSED","FUTURE_DELIVERY_REQUESTED")]
        self.assertEqual(len(set(variants)),5)

    def test_policy_and_stop(self):
        ev=dict(event(),brand="Review Only Example")
        day=datetime(2026,12,24).date()
        result,_=turn(ev,dict(phase="open",lang="en"),"UPI please",day)
        self.assertEqual(result["phase"],"human")
        result,_=turn(ev,dict(phase="open",lang="en"),"STOP",day)
        self.assertEqual(result["action"],"opt_out")

    def test_pii_not_passed_to_model(self):
        from privacy import mask_text
        ev=event()
        ev["customer"]["name"]="Sample Person"
        ev["address"]["line1"]="Orchid Building"
        sanitized=mask_text("Sample Person, Orchid Building, sample@example.invalid, 9991112223",ev)
        self.assertNotIn("Sample Person",sanitized)
        self.assertNotIn("Orchid Building",sanitized)
        self.assertNotIn("sample@example",sanitized)
        self.assertNotIn("9991112223",sanitized)
        model=Mock(return_value="redirect")
        with tempfile.TemporaryDirectory() as tmp:
            store=Store(str(Path(tmp)/"s.sqlite"),model)
            store.add(ev)
            store.handle("one","Sample Person was here at Orchid Building","once")
            model.assert_called_once()
            self.assertNotIn("Sample Person",model.call_args.args[0])
            self.assertNotIn("Orchid Building",model.call_args.args[0])
