"""Exercise the real application routes against a temporary local database."""
import tempfile,os,unittest,uuid,time
from unittest.mock import patch
from fastapi.testclient import TestClient

class Web(unittest.TestCase):
    def test_roles_and_language(self):
        with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ,{"RESCUE_DATA":tmp,"RESCUE_SANDBOX":"0","NO_BROWSER":"1","HIDE_LINK":"1","USE_OLLAMA":"0"}):
            import server
            with TestClient(server.app,base_url=server.ORIGIN) as client:
                def auth(key): return {"Authorization":"Bearer "+key}
                def run(op,i,key,msg="",v=0):
                    return client.post("/run",headers=auth(key),json=dict(op=op,i=i,msg=msg,version=v,nonce=str(uuid.uuid4())))
                self.assertEqual(client.get("/desk").status_code,403)
                op=server.OPS
                i=client.get("/desk",headers=auth(op)).json()["items"][0]["id"]
                key=run("inspect",i,op).json()["key"]
                self.assertEqual(client.get("/desk",headers=auth(key)).status_code,403)
                for name in ("create","reply","take","resume","inspect","delivered"):
                    self.assertEqual(run(name,i,key).status_code,403)
                self.assertEqual(run("read",i+"2",key).status_code,403)
                d=run("read",i,key).json()
                self.assertNotIn("key",d)
                self.assertNotIn("event",d)
                for msg,lang in [("kal kr do","hinglish"),("deliver tomorrow","en"),("afternoon","en"),("yes","en")]:
                    d=run("send",i,key,msg,d["version"]).json()
                    self.assertEqual(d["lang"],lang)
                    if lang=="hinglish": self.assertIn("dopahar",d["messages"][-1]["body"])
                for _ in range(40):
                    d=run("read",i,key).json()
                    if d["phase"]=="done": break
                    time.sleep(.1)
                self.assertEqual(d["phase"],"done")
                self.assertIn("afternoon",d["messages"][-1]["body"])
                self.assertEqual(len(run("inspect",i,op).json()["jobs"]),1)
                self.assertEqual(run("send",i,key,"STOP",0).json()["phase"],"blocked")
                self.assertEqual(run("take",i,op).status_code,409)
