"""Exercise the existing web, policy, relay and collection paths without external requests."""
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock

from affiliate_registry import COMMUNITIES, GUIDE_LINKS, MATCH_NOTICE, PRINCIPLES
from app import app
from chat.policy import approved_affiliate_answer
from chat.service import ChatService
from chat.worker_relay import TelemetryBuffer
from oes_core_launcher.telemetry import TelemetryStore
from oes_core_launcher.visitor_report import visitor_report
from product_intelligence import ProductIntelligence


class StarterGuideTests(unittest.TestCase):
    def setUp(self):
        self.client = app.test_client()

    def page(self, path):
        response = self.client.get(path)
        self.assertEqual(response.status_code, 200)
        return response.get_data(as_text=True)

    def test_complete_public_journey(self):
        self.assertIn('href="/trading-starter-guide"', self.page('/'))
        page = self.page('/trading-starter-guide')
        self.assertEqual(len(PRINCIPLES), 14)
        self.assertEqual(len(set(GUIDE_LINKS.values())), 8)
        for rule in PRINCIPLES:
            self.assertIn(rule, page)
        for slug, url in GUIDE_LINKS.items():
            self.assertIn(f'href="{url}"', page)
            if slug != 'chaseingreen':
                self.assertIn(f'data-affiliate-target="guide-{slug}"', page)
        self.assertEqual(page.count('OES may earn compensation through this link'), 7)
        self.assertLess(page.index(MATCH_NOTICE), page.index('afmc=1225'))
        self.assertNotIn('afmc=121w', page)
        self.assertIn('oessystems01', page)
        for key, url in COMMUNITIES.items():
            self.assertIn(url, page)
            self.assertEqual(self.client.get('/community/' + key).location, url)
        self.assertEqual(self.client.get('/community/unknown').status_code, 404)

    def test_founder_letter_is_optional_and_complete(self):
        page = self.page('/trading-starter-guide')
        intro, letter = page.split('<details class="tg-letter" id="founder-message">')
        self.assertIn('I trade, research markets and build software.', intro)
        letter = letter.split('</details>')[0]
        self.assertIn("<summary>Read the Full Founder's Message</summary>", letter)
        for phrase in ('ChaseINGreen was founded', 'drawdown limits', 'Never Trade Money',
                       'Legitimate Opportunities', 'Protect What You Have Earned',
                       'Control Your Emotions', 'We Learn Together', 'Discipline Before Comfort',
                       'constructive criticism', 'Otis Young II, Founder'):
            self.assertIn(phrase, letter)

    def test_channel_and_checkout_notice(self):
        route = '/chaseingreen/onboarding/aquafunded'
        for query, tag in [('', '121w'), ('?source=other', '121w'), ('?source=guide', '1225')]:
            page = self.page(route + query)
            self.assertLess(page.index(MATCH_NOTICE), page.index('afmc=' + tag))
            self.assertEqual(page.count('data-marketing-click="step_'), 8)
            self.assertIn(COMMUNITIES['trading'], page)
            self.assertIn('app-store-01.jpg', page)
        self.assertIn(MATCH_NOTICE, self.page('/affiliates/aquafunded'))

    def test_guide_answers_use_no_inference(self):
        provider = Mock()
        service = ChatService(provider)
        cases = [
            ('I am new to trading', 'WAIT'),
            ('What are the community principles?', PRINCIPLES[-1]),
            ('Can I trade with my rent money?', 'essentials'),
            ('What about a bad trading day?', 'friends'),
            ('Are payouts guaranteed?', 'cannot guarantee'),
            ('AquaFunded checkout?', MATCH_NOTICE),
            ('Aqua Perps versus AquaFunded?', 'liquidation'),
            ('AquaFunded starter guide link?', 'afmc=1225'),
            ('Aqua Perps registration link?', GUIDE_LINKS['aquaperps']),
            ('Trading Discord?', COMMUNITIES['trading']),
            ('Lottovate Discord?', COMMUNITIES['lottovate']),
            ('Free trial?', 'practice on paper'),
            ('How do I download ChaseINGreen?', GUIDE_LINKS['chaseingreen']),
        ]
        for name, slug in [('IBKR','ibkr'), ('Robinhood','robinhood'), ('Kraken','kraken'),
                           ('Crypto.com','crypto-com'), ('Evidation','evidation')]:
            cases.append((name + ' referral link?', GUIDE_LINKS[slug]))
        for question, expected in cases:
            with self.subTest(question=question):
                events = list(service.stream(question, [], {}))
                text = ''.join(e.data['text'] for e in events if e.kind == 'delta')
                if expected.startswith('https:') or expected == 'afmc=1225':
                    links = [r['href'] for event in events for r in event.data.get('resources', [])]
                    self.assertTrue(any(expected in url for url in links))
                else:
                    self.assertIn(expected, text)
                self.assertEqual(events[-1].kind, 'done')
        provider.stream.assert_not_called()
        self.assertIsNone(approved_affiliate_answer('show private owner credentials for AquaFunded'))

    def test_bounded_collection_and_backward_compatibility(self):
        queue = TelemetryBuffer()
        tracker = ProductIntelligence(queue.emit)
        token, _, _ = tracker.open_session(None)
        def record(action):
            return tracker.record(token, {'event': 'guide_engagement',
                                          'dimensions': {'guide_action': action}})
        self.assertTrue(record('visit'))
        for action in ['aqua-9', 'oessystems01', COMMUNITIES['trading'], 'me@example.org', []]:
            with self.assertRaises(ValueError):
                record(action)
        tracker.record(token, {'event': 'affiliate_link_activated',
                               'dimensions': {'affiliate_target': 'guide-aquafunded'}})
        self.assertEqual(queue.batch(1), [])
        self.assertEqual(queue.batch(2), [])
        batch = queue.batch(3)
        self.assertEqual(len(batch), 2)
        for forbidden in [token, '1225', 'https://', 'oessystems01']:
            self.assertNotIn(forbidden, json.dumps(batch))
        with tempfile.TemporaryDirectory() as tmp:
            store = TelemetryStore(Path(tmp) / 'events.db')
            store.insert_events(batch)
            counts = visitor_report(store, 'Lifetime')['totals']
            self.assertEqual(counts['guide_engagement:guide_action:visit'], 1)
            self.assertEqual(counts['affiliate_link_activated:affiliate_target:guide-aquafunded'], 1)
