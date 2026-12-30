"""The seasonal switch must never replace customer journeys or depend on host time."""
from datetime import datetime, timedelta, timezone
import os
import re
import unittest
from unittest.mock import patch

import app as site


class NewYearThemeTests(unittest.TestCase):
    def test_detroit_calendar_and_kill_switch(self):
        start = datetime(2026, 12, 30, 5, tzinfo=timezone.utc)
        end = datetime(2027, 1, 15, 5, tzinfo=timezone.utc)
        tick = timedelta(microseconds=1)
        with patch.dict(os.environ, OES_NEWYEAR_THEME='on'):
            self.assertIsNone(site.newyear_deadline(start - tick))
            for now in (start, end - tick):
                self.assertEqual(site.newyear_deadline(now), int(end.timestamp() * 1000))
            self.assertIsNone(site.newyear_deadline(end))
            self.assertIsNone(site.newyear_deadline(end + tick))
            for value in ('off', 'false', '0', 'unknown', ''):
                os.environ['OES_NEWYEAR_THEME'] = value
                self.assertIsNone(site.newyear_deadline(start))
            del os.environ['OES_NEWYEAR_THEME']
            self.assertIsNone(site.newyear_deadline(start))

    def test_both_shells_retain_all_destinations(self):
        with site.app.test_client() as client:
            for path in ('/', '/products', '/affiliates', '/chaseingreen/onboarding/aquafunded',
                         '/trading-starter-guide', '/rush-or-risk', '/privacy'):
                with self.subTest(path=path):
                    with patch.dict(os.environ, OES_NEWYEAR_THEME='0'):
                        off = client.get(path).get_data(as_text=True)
                    with patch.object(site, 'newyear_deadline', return_value=1800000000000):
                        on = client.get(path).get_data(as_text=True)
                    self.assertNotIn('newyear', off)
                    self.assertEqual(on.count('HAPPY NEW YEAR 2027'), 1)
                    self.assertEqual(on.count('data-ny-toggle'), 1)
                    self.assertLess(on.index("getItem('oes-newyear')"), on.index('<body'))
                    self.assertEqual(on.count('newyear-theme.js'), 1)
                    self.assertEqual(on.count('newyear-theme.css'), 1)
                    links = r'<a\s[^>]*href="([^"]*)"'
                    self.assertEqual(re.findall(links, off), re.findall(links, on))
                    if path == '/':
                        self.assertLess(on.index('JOIN OUR TRADING COMMUNITY'), on.index('data-ny-season'))
                    if path.endswith('aquafunded'):
                        self.assertIn('select Match-Trader only', on)
