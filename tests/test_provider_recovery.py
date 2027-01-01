"""Recovery boundaries. Tests never use the operator's database or provider keys."""
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch
from worker.availability import routes
from worker.client import OutboundWorker
from worker.intelligence import change, provision, public_request
from oes_core_launcher.intelligence import diagnostic


class RecoveryTests(unittest.TestCase):
    def test_routes_obey_expiry_modes_and_disconnect(self):
        with tempfile.TemporaryDirectory() as root:
            path = Path(root) / 'test.sqlite'
            self.assertEqual(routes(path), (True, False))
            now = time.time()
            provision(path, 'test', 120000000, now + 86400, now)
            change(path, mode='Hybrid', hosted_on=1)
            self.assertEqual(routes(path), (True, True))
            change(path, local_on=0)
            self.assertEqual(routes(path), (False, True))
            with patch('worker.availability.time.time', return_value=now+86400):
                self.assertEqual(routes(path), (False, False))
            change(path, local_on=1, hosted_on=0)
            self.assertEqual(routes(path), (True, False))

    def test_public_dispatch_does_not_depend_on_local_startup(self):
        worker = object.__new__(OutboundWorker)
        worker.owner_routing = True
        worker.model_ready = lambda: False
        with patch('worker.availability.routes', return_value=(True, True)):
            self.assertTrue(worker.dispatch_ready())
        with patch('worker.availability.routes', return_value=(True, False)):
            self.assertFalse(worker.dispatch_ready())
            worker.model_ready = lambda: True
            self.assertTrue(worker.dispatch_ready())
        self.assertFalse(public_request([dict(role='system', content='policy'),
                                         dict(role='user', content='My medical record is private')]))

    def test_error_detail_does_not_include_credentials(self):
        self.assertEqual(diagnostic(ConnectionRefusedError()), 'Connection refused')
        self.assertEqual(diagnostic(TimeoutError()), 'Timed out')
        self.assertNotIn('sensitive', diagnostic(ValueError('sensitive')))
