import json
import tempfile
import unittest
from datetime import date, datetime, timedelta
from pathlib import Path
from unittest.mock import Mock
from dialogue import turn
from engine import Store, Demo, IST
from test_rescue import event


class HandoffChecks(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.clock=datetime(2026,12,25,9,tzinfo=IST).timestamp()
        self.model=Mock(return_value="handoff")
        self.store=Store(str(Path(tmp.name)/"test.sqlite"),self.model,lambda:self.clock)
        self.store.add(event())
        self.api=Mock(wraps=Demo())

    def state(self):
        with self.store.tx() as c:
            return json.loads(self.store.row(c,"one")["state"])

    def send(self,text,token):
        self.store.handle("one",text,token)
        return self.state()

    def offer_dates(self):
        self.store.takeover("one")
        self.store.handle("one","day","desk1",True)

    def test_screenshot_handoff(self):
        self.offer_dates()
        self.assertEqual(self.send("26","one")["phase"],"human")
        self.assertFalse(self.store.dispatch(self.api))
        self.store.takeover("one",True)
        self.assertEqual(self.state()["options"],["2026-12-25","2026-12-26","2026-12-28"])
        self.assertEqual(self.send("26","two")["p"],{"date":"2026-12-26"})
        self.assertEqual(self.state()["prompt"],"slot")
        self.assertEqual(self.send("morning","three")["phase"],"confirm")
        self.assertFalse(self.store.dispatch(self.api))
        self.send("hanji","four")
        self.assertTrue(self.store.dispatch(self.api))
        self.api.write.assert_called_once()
        self.assertEqual(self.state()["phase"],"done")
        self.model.assert_not_called()

    def test_refresh_offered_dates_at_resume(self):
        self.offer_dates()
        self.clock+=86400
        self.store.takeover("one",True)
        self.assertNotIn("2026-12-25",self.state()["options"])
        self.assertEqual(self.send("25","one")["prompt"],"range")
        self.assertEqual(self.send("27","two")["prompt"],"range")
        self.assertFalse(self.store.dispatch(self.api))

    def test_never_reinstate_old_consent(self):
        self.assertEqual(self.send("tomorrow morning","one")["phase"],"confirm")
        self.offer_dates()
        self.store.takeover("one",True)
        s=self.send("yes","two")
        self.assertEqual(s["phase"],"collect")
        self.assertNotIn("id",s)
        self.assertFalse(self.store.dispatch(self.api))

    def test_short_date_only_after_offered_dates(self):
        d=date(2026,12,31)
        initial=dict(phase="open",lang="en")
        s,_=turn(event(),initial,"1",d)
        self.assertNotIn("date",s.get("p",{}))
        s,_=turn(event(),initial,"next month",d)
        for answer in ("1", "1st", "1 morning"):
            result,_=turn(event(),s,answer,d)
            self.assertEqual(result["p"]["date"],"2027-01-01")
            self.assertIn(result["phase"],("collect","confirm"))

    def test_other_desk_prompt_replaces_date_context(self):
        self.offer_dates()
        self.store.handle("one","address","desk2",True)
        self.store.takeover("one",True)
        self.assertEqual(self.state()["action"],"address_update")
        self.assertEqual(self.send("26","one")["phase"],"collect")
        self.assertFalse(self.store.dispatch(self.api))

    def test_confirm_variants_require_pending_proposal(self):
        d=date(2026,12,25)
        initial=dict(phase="open",lang="hinglish")
        for msg in ("hanji","haanji","ha ji","जी हाँ","हाँजी"):
            standalone,_=turn(event(),initial,msg,d)
            self.assertNotEqual(standalone["phase"],"sending")
            for request in ("kal subah","Flat 202, near post office, 400013","UPI se pay kar sakta hoon?","Please return it"):
                s,_=turn(event(),initial,request,d)
                approved,_=turn(event(),s,msg,d)
                self.assertEqual(approved["phase"],"sending")
                self.assertEqual(approved["id"],s["id"])
                ambiguous,_=turn(event(),s,msg+" but not sure",d)
                self.assertNotEqual(ambiguous["phase"],"sending")
