import concurrent.futures
import tempfile
import time
import unittest
from pathlib import Path
from worker.intelligence import (allowed, Blocked, change, choose, MAX_CALLS,
    provision, public_request, reserve, RESERVE, settings, totals, transaction)


class IntelligenceLimits(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name)/'limits.sqlite3'
        self.now = time.time()
        provision(self.path, 'test', 120000000, self.now + 200000, self.now)
        change(self.path, hosted_on=1, mode='Hybrid')

    def test_competing_reservations_and_crash(self):
        def attempt(_):
            try:
                return reserve(self.path, 'OpenAI', 'analysis', 'Hybrid')
            except Blocked:
                return None
        with concurrent.futures.ThreadPoolExecutor(max_workers=8) as pool:
            self.assertEqual(sum(bool(v) for v in pool.map(attempt, range(16))), 1)
        with transaction(self.path) as db:
            self.assertEqual(tuple(totals(db)), (1, RESERVE, 0))
        self.assertIsNone(attempt(None))

    def test_disconnect_and_mode_switch(self):
        change(self.path, hosted_on=0)
        with self.assertRaises(Blocked):
            reserve(self.path,'OpenAI','analysis','Hybrid')
        change(self.path, hosted_on=1, mode='Ollama')
        with self.assertRaises(Blocked):
            reserve(self.path,'OpenAI','analysis','Hybrid')
        with self.assertRaises(Blocked):
            reserve(self.path,'OpenAI','analysis','Ollama')

    def test_fail_closed(self):
        with transaction(self.path) as db:
            s = settings(db)
        self.assertTrue(allowed(s,0,0,self.now))
        self.assertFalse(allowed(s,0,0,self.now-1))
        self.assertTrue(allowed(s,0,0,self.now+86400))
        self.assertFalse(allowed(dict(s,expiry=self.now+120),0,0,self.now))
        self.assertFalse(allowed(dict(s,credit=RESERVE),0,0,self.now))
        self.assertFalse(allowed(s,MAX_CALLS,0,self.now))
        self.assertFalse(allowed(s,0,120000000-RESERVE+1,self.now))

    def test_persistent_route_and_settlement(self):
        for i in range(12):
            reserve(self.path, 'OpenAI','live-public','Hybrid',str(i))
            with transaction(self.path) as db:
                db.execute("UPDATE calls SET state='complete', cost=150")
        with transaction(self.path) as db:
            self.assertEqual(tuple(totals(db)), (12,1800,1800))

    def test_public_context(self):
        from worker.intelligence import public_payload
        msgs = [{'role':'system','content':'private'}, {'role':'user','content':'Explain gravity'},
                {'role':'assistant','content':'a private reply'}, {'role':'user','content':'Tell me more'}]
        self.assertNotIn('private',public_payload(msgs)[1]['content'])
        self.assertTrue(public_request([msgs[0],dict(msgs[1],content='Cómo funciona ChaseINGreen?')]))
        msgs[1]['content']='my account is private'
        self.assertFalse(public_request(msgs))

    def test_duplicate_turn_survives_restart(self):
        reserve(self.path,'OpenAI','analysis','Hybrid','one-turn')
        with transaction(self.path) as db:
            db.execute("UPDATE calls SET state='complete'")
        with self.assertRaises(Blocked):
            reserve(self.path,'OpenAI','analysis','Hybrid','one-turn')

    def test_private_context_never_exported(self):
        from worker.intelligence import public_payload
        messages = [{'role':'system','content':'private browser history'},
                    {'role':'user','content':'How does rain form?!'}]
        payload = public_payload(messages)
        self.assertNotIn('private browser history', str(payload))
        self.assertEqual(payload[-1]['content'],'how does rain form?')
        with self.assertRaises(Blocked):
            public_payload(messages + messages)

    def test_snapshot_cannot_replenish_or_change_project(self):
        from tools.eyeball_reconcile import reconcile
        with transaction(self.path) as db:
            db.execute('CREATE TABLE project_readings(at REAL PRIMARY KEY,requests INTEGER,tokens INTEGER,baseline_requests INTEGER,baseline_tokens INTEGER)')
            db.execute("INSERT INTO project_readings VALUES(1,10,200,10,200)")
        with self.assertRaises(ValueError):
            reconcile(self.path,'different',10,150,50,'120')
        with self.assertRaises(ValueError):
            reconcile(self.path,'test',9,150,50,'120')
        self.assertEqual(reconcile(self.path,'test',10,150,50,'10'), (0,0))
        reconcile(self.path,'test',11,160,50,'120')
        with transaction(self.path) as db:
            self.assertEqual(settings(db)['credit'],10000000)
        reconcile(self.path,'test',11,160,50,'0')
        with self.assertRaises(Blocked):
            reserve(self.path,'OpenAI','analysis','Hybrid')

    def test_local_privacy_boundary(self):
        public = [{'role':'system','content':'OES'}, {'role':'user','content':'How does rain form?'}]
        self.assertTrue(public_request(public))
        self.assertFalse(public_request(public + public))
        for prompt in ('my password', 'How does rain form? me@example.org', 'payment information'):
            self.assertFalse(public_request([public[0], dict(public[1],content=prompt)]))
        self.assertEqual(choose(public[1]['content'])[0],'OpenAI')
        self.assertEqual(choose('hi u quirky eyeball')[0],'OpenAI')
