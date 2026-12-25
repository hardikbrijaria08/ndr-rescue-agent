"""Verify hosted origin, evaluator flag and private desk without network calls."""
import importlib.util
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient


class HostedMode(unittest.TestCase):
    def test_https_origin_capabilities_and_validation_privacy(self):
        with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ,{
            "RESCUE_PUBLIC":"1","PUBLIC_ORIGIN":"https://rescue.example",
            "RESCUE_OPERATOR_TOKEN":"synthetic_operator_token_only_for_tests_0123456789",
            "RESCUE_SANDBOX":"0","RESCUE_DATA":tmp,"ENABLE_EVAL":"1",
            "USE_OLLAMA":"0","NO_BROWSER":"1","HIDE_LINK":"1"}):
            spec=importlib.util.spec_from_file_location("host_test_server",Path(__file__).with_name("server.py"))
            module=importlib.util.module_from_spec(spec)
            spec.loader.exec_module(module)
            with TestClient(module.app,base_url=module.ORIGIN) as client:
                self.assertEqual(client.get("/health").json()["evaluation_enabled"],True)
                self.assertEqual(client.get("/desk").status_code,403)
                self.assertEqual(client.get("/health",headers={"Host":"evil.example"}).status_code,403)
                auth={"Authorization":"Bearer "+module.OPS}
                resp=client.get("/desk",headers=auth)
                self.assertEqual(resp.status_code,200)
                self.assertIn("contact_started",resp.json())
                self.assertIn("rescue_pct",resp.json())
                self.assertIn("median_final",resp.json())
                self.assertEqual(client.get("/desk",headers={**auth,"Origin":"https://evil.example"}).status_code,403)
                bad="PRIVATE_INPUT_"+"x"*300
                response=client.post("/api/eval/conversations",json={"awb":"abc","tms_api_key":bad})
                self.assertEqual(response.status_code,422)
                self.assertNotIn("PRIVATE_INPUT",response.text)
