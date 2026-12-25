"""Read-only operator timeline, review classification and cost reporting."""
import importlib.util
import os
import tempfile
import unittest
import uuid
from pathlib import Path
from unittest.mock import Mock,patch

from fastapi.testclient import TestClient

from dialogue import dates
from engine import Demo


class DashboardTests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        config=patch.dict(os.environ,{'RESCUE_SANDBOX':'0','RESCUE_DATA':tmp.name,
                         'NO_BROWSER':'1','HIDE_LINK':'1','USE_OLLAMA':'0','PORT':'8519'})
        config.start()
        self.addCleanup(config.stop)
        spec=importlib.util.spec_from_file_location('dashboard_test_server',Path(__file__).with_name('server.py'))
        self.server=importlib.util.module_from_spec(spec)
        spec.loader.exec_module(self.server)
        self.store=self.server.store
        self.client=TestClient(self.server.app,base_url=self.server.ORIGIN)
        self.addCleanup(self.client.close)
        self.add('one')

    def add(self,i):
        # Synthetic identities only; use a unique number for each case.
        phone=str(9000000000+len(i)+sum(ord(c) for c in i))
        self.store.add(dict(ndr_id=i,awb='DLV'+i,brand='Test',address={'city':'Mumbai'},
                            customer={'phone':phone,'preferred_language':'en'},payment_mode='COD'))

    def run_op(self,op,i='one',key=None):
        return self.client.post('/run',json={'op':op,'i':i},headers={'Authorization':'Bearer '+(key or self.server.OPS)})

    def overview(self):
        response=self.client.get('/desk',headers={'Authorization':'Bearer '+self.server.OPS})
        self.assertEqual(response.status_code,200)
        return response.json()

    def book(self):
        for msg in (dates(self.store.today())[0]+' morning','yes'):
            self.store.handle('one',msg,str(uuid.uuid4()))
        self.assertTrue(self.store.dispatch(Demo()))

    def test_demo_timeline_is_operator_only_and_offline(self):
        self.server.api=Mock()
        customer_key=self.server.token('one')
        self.assertEqual(self.run_op('timeline',key=customer_key).status_code,403)
        response=self.run_op('timeline')
        self.assertEqual(response.status_code,200)
        self.assertEqual(response.json()['mode'],'demo')
        self.server.api.request.assert_not_called()

    def test_sandbox_timeline_is_read_only_and_sanitized(self):
        self.book()
        self.server.LIVE=True
        fake=Mock()
        fake.request.return_value={'status':'REATTEMPT_SCHEDULED','customer':{'phone':'PRIVATE_PHONE'},
           'timeline':[{'event':'DELIVERY_FAILED','address':'PRIVATE_ADDRESS','at':'2026-12-24T10:00:00+05:30'},
                       {'event':'REATTEMPT_SCHEDULED','details':{'phone':'PRIVATE_PHONE'}},
                       {'event':'Some private description'}]}
        self.server.api=fake
        with self.store.tx() as c: before=c.execute('SELECT count(*) FROM jobs').fetchone()[0]
        response=self.run_op('timeline')
        self.assertEqual(response.status_code,200)
        data=response.json()
        fake.request.assert_called_once_with('/v1/shipments/DLVone')
        self.assertEqual(data['events'],['DELIVERY_FAILED','REATTEMPT_SCHEDULED','UNRECOGNIZED'])
        self.assertTrue(data['matches'][0]['present'])
        self.assertEqual(data['event_details'][0]['timestamp'],'2026-12-24T10:00:00+05:30')
        self.assertNotIn('PRIVATE',response.text)
        with self.store.tx() as c:
            self.assertEqual(c.execute('SELECT count(*) FROM jobs').fetchone()[0],before)
        fake.request.return_value['timeline']=[{'event':'DELIVERY_FAILED'}]
        self.assertFalse(self.run_op('timeline').json()['matches'][0]['present'])

    def test_review_categories_and_blocked_unknown_write(self):
        for i in ('two','three','four'):self.add(i)
        with self.store.tx() as c:
            self.store.save(c,'one',{'phase':'human','lang':'en'})
            c.execute("INSERT INTO audit VALUES(?,?,'no_reply')",('one',self.store.clock()))
            self.store.save(c,'two',{'phase':'human','lang':'en'})
            c.execute("INSERT INTO audit VALUES(?,?,'takeover')",('two',self.store.clock()))
            self.store.save(c,'three',{'phase':'human','lang':'en'})
            self.store.save(c,'four',{'phase':'blocked','lang':'en'})
            c.execute("INSERT INTO jobs VALUES(?,?,?,?,'unknown',?)",('unknown','four','opt_out','{}',self.store.clock()))
        rows={r['id']:r for r in self.overview()['items']}
        self.assertEqual(rows['one']['review_reason'],'no_reply')
        self.assertEqual(rows['two']['review_reason'],'takeover')
        self.assertEqual(rows['three']['review_reason'],'agent_review')
        self.assertEqual(rows['four']['review_reason'],'reconcile')
        self.assertEqual(rows['four']['phase'],'blocked')
        self.assertTrue(all('phone' not in r and 'address' not in r for r in rows.values()))

    def test_verified_cost_and_duration_are_distinct_from_booking(self):
        self.book()
        d=self.overview()
        self.assertEqual(d['verified'],0)
        self.assertIsNone(d['cost'])
        self.assertGreaterEqual(d['items'][0]['write_minutes'],0)
        self.assertEqual(self.run_op('delivered').status_code,200)
        with patch.dict(os.environ,{'PILOT_COST_INR':'5'}):
            d=self.overview()
            self.assertEqual(d['verified'],1)
            self.assertEqual(d['cost'],5.0)
        with patch.dict(os.environ,{'PILOT_COST_INR':'not-a-number'}):
            self.assertIsNone(self.overview()['cost'])

