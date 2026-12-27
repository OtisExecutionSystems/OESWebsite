"""Customer entry and the durable referral collection boundary."""
import secrets
import tempfile
import unittest
from pathlib import Path

from app import app
from chat.worker_relay import WorkerRelay
from chat.service import ChatService
from oes_core_launcher.telemetry import TelemetryStore
from oes_core_launcher.visitor_report import visitor_report
from worker.client import OutboundWorker


class CustomerEntryTests(unittest.TestCase):
    def test_home_primary_routes_precede_film(self):
        page = app.test_client().get('/').get_data(as_text=True)
        top, film = page.split('<section class="inception-film"', 1)
        self.assertIn('<body id="top"', top)
        self.assertNotIn('<header id="top"', top)
        actions = top.split('class="trading-shortcuts__actions">')[1]
        self.assertEqual(actions.count('<a '), 5)
        for path in ('/trading-starter-guide', '/chaseingreen/onboarding/aquafunded',
                     '/affiliates', 'apps.apple.com', 'discord.gg'):
            self.assertIn(path, actions)
        for path in ('/trading-starter-guide', '/chaseingreen/onboarding/aquafunded', '/affiliates'):
            self.assertIn(path, film.split('<footer')[1])

    def test_clickable_help(self):
        for message, label in [('How do I set up AquaFunded?', 'AquaFunded step-by-step setup'),
                               ('I am new to trading', 'Trading Starter Guide'),
                               ('Trading Discord?', 'Join Trading Discord'),
                               ('Robinhood referral link?', 'Visit Robinhood')]:
            events = list(ChatService(None).stream(message, [], {}))
            links = [item for event in events for item in event.data.get('resources', [])]
            self.assertIn(label, [item['label'] for item in links])
            self.assertTrue(all(item['href'].startswith('https://') for item in links))

    def test_v3_delivery_ack_and_reopen(self):
        config = dict(OES_WORKER_ENABLED='true', OES_CHAT_PROVIDER='outbound_worker',
                      OES_WORKER_ID='test-worker', OES_WORKER_KEY_ID='test-key',
                      OES_WORKER_SHARED_KEY=secrets.token_hex(32), OES_WORKER_MODEL_DIGEST='ab'*32,
                      OES_WORKER_RELAY_URL='https://relay.example', OES_AI_CHAT_ENABLED='true',
                      OES_EYEBALL_ENABLED='true', OES_PROACTIVE_ENABLED='false')
        relay = WorkerRelay(config)
        dimensions = dict(product='oeswebsite', surface='web')
        relay.emit('guide_engagement', dimensions=dict(dimensions, guide_action='visit'))
        for slug in ['aquafunded', 'guide-aquafunded']:
            relay.emit('affiliate_link_activated',
                       dimensions=dict(dimensions, affiliate_target=slug, destination='affiliate'))
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'metrics.db'
            worker = OutboundWorker(config, telemetry_store=TelemetryStore(path))
            worker.rpc = relay.dispatch
            owner = worker._connect()
            self.assertEqual(relay.session['telemetry'], 3)
            self.assertEqual(len(worker.telemetry_ack), 3)
            self.assertEqual(len(relay.telemetry.batch(3)), 3)
            response = worker.rpc('heartbeat', worker._session_body(owner, job=None, ollama='ready'))
            self.assertEqual(response['telemetry'], [])
            counts = visitor_report(TelemetryStore(path), 'Lifetime')['totals']
            self.assertEqual(counts['guide_engagement:guide_action:visit'], 1)
            for slug in ['aquafunded', 'guide-aquafunded']:
                self.assertEqual(counts['affiliate_link_activated:affiliate_target:'+slug], 1)
