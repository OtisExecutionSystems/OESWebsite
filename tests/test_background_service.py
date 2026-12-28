"""No production tasks, desktop input or network changes during CI."""
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch


@unittest.skipUnless(sys.platform == 'win32', 'Windows owner service')
class ServiceTests(unittest.TestCase):
    def setUp(self):
        from oes_core_launcher import service
        self.service = service
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        root = Path(folder.name)
        patches = patch.multiple(service, ROOT=root, STATUS=root/'status.json',
                                 STOP=root/'stop', RESTART=root/'restart')
        patches.start()
        self.addCleanup(patches.stop)

    def test_close_and_reopen_only_observe(self):
        s=self.service
        ctrl=Mock(status=s.CoreStatus(core='Online',worker='Running',relay='Connected'))
        ctrl.process.pid=123
        s.report(ctrl)
        for _ in range(2):
            c=s.ServiceClient(Mock())
            self.assertEqual(c.status.worker, 'Running')
            c.close()
            self.assertFalse(s.STOP.exists() or s.RESTART.exists())
        self.assertEqual(json.loads(s.STATUS.read_text())['pid'],123)

    def test_only_explicit_stop_persists(self):
        s=self.service
        s.ServiceClient(Mock()).stop()
        with patch.object(s,'CoreController') as factory:
            factory.return_value.status=s.CoreStatus()
            factory.return_value.process=None
            s.run()
            factory.return_value.start.assert_not_called()
        with patch.object(s.subprocess,'run') as launch:
            s.ServiceClient(Mock()).start()
            launch.assert_called_once()
        self.assertFalse(s.STOP.exists())

    def test_stale_status_and_private_details(self):
        s=self.service
        ctrl=Mock(status=s.CoreStatus(core='Online',worker='Running',detail='private'))
        ctrl.process.pid=321
        s.report(ctrl)
        self.assertNotIn('private',s.STATUS.read_text())
        with patch.object(s.time,'time',return_value=s.time.time()+3600):
            self.assertNotEqual(s.read_status().worker,'Running')

    def test_host_lock_excludes_duplicate(self):
        s=self.service
        lock=s.SingleInstance(s.ROOT/'service.lock')
        self.assertTrue(lock.acquire())
        try:
            with patch.object(s,'CoreController') as controller:
                s.run()
                controller.assert_not_called()
        finally:
            lock.release()
