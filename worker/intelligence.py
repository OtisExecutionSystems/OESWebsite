"""Owner-controlled inference on RAZER. Store counters, never prompts or responses."""
import json
import sqlite3
import time
from contextlib import closing, contextmanager
import threading
from uuid import uuid4

from oes_core_launcher.config import local_data_dir, LauncherConfig
from oes_core_launcher.credentials import EyeballCredentialStore

from tools.eyeball_hosted_provider import HostedEvaluation, MAX_INPUT, MAX_OUTPUT, MODEL
from tools.eyeball_hybrid_provider import DraftFlight
from chat.providers import ChatEvent

# USD millionths. Round up, charge uncached when cache accounting is unavailable.
RESERVE = (MAX_INPUT * 10 + MAX_OUTPUT * 50 + 99) // 100
MAX_CALLS = 32
MAX_USD_MICRO = 100000
MAX_AGE = 86400
MODES = ('Ollama', 'OpenAI', 'Hybrid')


class Blocked(Exception):
    pass


def default_path():
    return local_data_dir() / 'eyeball-intelligence.sqlite3'


@contextmanager
def transaction(path):
    with closing(sqlite3.connect(path, timeout=4)) as db:
        db.row_factory = sqlite3.Row
        with db:
            db.execute('BEGIN IMMEDIATE')
            yield db


def provision(path, project, credit, expiry, verified):
    """Explicit one-time enrollment. Never recreate a missing ledger on dispatch."""
    with transaction(path) as db:
        db.execute('''CREATE TABLE settings(id INTEGER PRIMARY KEY CHECK(id=1),
          project TEXT, credit INTEGER, expiry REAL, verified REAL, mode TEXT,
          local_on INTEGER, hosted_on INTEGER)''')
        db.execute("INSERT INTO settings VALUES(1,?,?,?,?,'Ollama',1,0)",
                   (project, credit, expiry, verified))
        db.execute('''CREATE TABLE calls(id INTEGER PRIMARY KEY, at REAL, provider TEXT,
          reason TEXT, state TEXT, reserved INTEGER, first REAL, elapsed REAL,
          input INTEGER, output INTEGER, cached INTEGER, cost REAL, visible REAL)''')


def settings(db):
    return dict(db.execute('SELECT * FROM settings WHERE id=1').fetchone())


def totals(db):
    return db.execute("""SELECT count(*),coalesce(sum(reserved),0),coalesce(sum(cost),0)
                         FROM calls WHERE provider='OpenAI'""").fetchone()


def change(path, **values):
    if not values.keys() <= {'mode', 'hosted_on', 'local_on'}:
        raise ValueError('Unknown control')
    if values.get('mode', 'Hybrid') not in MODES:
        raise ValueError('Unknown mode')
    with transaction(path) as db:
        for key, value in values.items():
            db.execute(f'UPDATE settings SET {key}=? WHERE id=1', (value,))


def allowed(s, count, held, now):
    return (s['hosted_on'] == 1 and s['verified'] <= now < min(
        s['expiry'] - 3600, s['verified'] + MAX_AGE) and count < MAX_CALLS
        and held + RESERVE <= min(s['credit'] - 1_000_000, MAX_USD_MICRO))


def reserve(path, provider, reason, mode, turn=None):
    with transaction(path) as db:
        s = settings(db)
        now = time.time()
        hosted = provider == 'OpenAI'
        if s['mode'] != mode or mode not in (provider, 'Hybrid'):
            raise Blocked('Routing changed')
        if hosted:
            if reason == 'live-public':
                if not canary_open(db):
                    raise Blocked('Canary closed')
                db.execute('UPDATE canary SET remaining=remaining-1')
            db.execute('CREATE TABLE IF NOT EXISTS hosted_turns(turn TEXT PRIMARY KEY)')
            if turn:
                if not db.execute('INSERT OR IGNORE INTO hosted_turns VALUES(?)', (turn,)).rowcount:
                    raise Blocked('Duplicate hosted turn')
            count, held, _ = totals(db)
            if db.execute("SELECT 1 FROM calls WHERE state='pending' AND provider='OpenAI'").fetchone():
                raise Blocked('Hosted request already in flight')
            if not allowed(s, count, held, now):
                raise Blocked('Hosted limit or connection gate')
        elif not s['local_on']:
            raise Blocked('Local provider disconnected')
        return db.execute("""INSERT INTO calls(at,provider,reason,state,reserved)
            VALUES(?,?,?,'pending',?)""", (now, provider, reason, RESERVE if hosted else 0)).lastrowid


def connect(path, provider, port=11435):
    """Read-only availability check, never generates tokens."""
    if provider == 'OpenAI':
        with transaction(path) as db:
            project = settings(db)['project']
        key = EyeballCredentialStore().read()
        if not key:
            raise Blocked('Credential unavailable')
        HostedEvaluation(key, project).verify_model()
    else:
        from urllib.request import build_opener, ProxyHandler
        from chat.providers import NoRedirect
        opener = build_opener(ProxyHandler({}), NoRedirect())
        with opener.open(f'http://127.0.0.1:{port}/api/version', timeout=3) as response:
            version = json.load(response)['version']
        from tools.eyeball_conversation_eval import verify_model
        verify_model(port, LauncherConfig.load().model_digest.removeprefix('sha256:'), version)


def choose(text):
    # Only the dispatch class is retained. Keep banter on the local GPU.
    if len(text) > 110 or any(w in text.lower() for w in (
            'compare', 'explain', 'why ', 'how does', 'plan ', 'reason', 'calculate',
            'how many', 'trade-off', 'what is oes', 'what does oes')):
        return 'OpenAI', 'analysis'
    return 'Ollama', 'conversation'


class RoutedProvider:
    def __init__(self, path=None, port=11435, *, public_only=False):
        self.path = path or default_path()
        self.port = port
        self.public_only = public_only
        self.calls = []
        self.canary = False
        self.turn = uuid4().hex
        self.cancelled = threading.Event()

    def cancel(self):
        self.cancelled.set()

    def set_trace(self, request_id, attempt):
        self.turn = request_id

    def mark_visible(self, seconds):
        if self.calls:
            try:
                with transaction(self.path) as db:
                    db.execute('UPDATE calls SET visible=? WHERE id=? AND state=?',
                               (seconds, self.calls[-1]['id'], 'complete'))
            except sqlite3.Error:
                pass

    def stream(self, messages):
        with transaction(self.path) as db:
            s = settings(db)
        mode = s['mode']
        target, reason = choose(messages[-1]['content']) if mode == 'Hybrid' else (mode, 'direct')
        if self.public_only and not public_request(messages):
            if mode == 'OpenAI':
                raise Blocked('Outside hosted privacy scope')
            target, reason = 'Ollama', 'private-local'
        elif mode == 'Hybrid' and not s['local_on']:
            target, reason = 'OpenAI', 'local-off'
        choices = [target]
        if self.canary:
            if target != 'OpenAI' or not eligible(messages):
                raise Blocked('Outside live scope')
            reason = 'live-public'
        if mode == 'Hybrid' and target == 'OpenAI' and not self.canary:
            choices.append('Ollama')
        for provider in choices:
            try:
                if self.cancelled.is_set():
                    raise Blocked('Cancelled')
                identity = reserve(self.path, provider, reason, mode, self.turn)
            except Blocked:
                if provider == 'OpenAI' and mode == 'Hybrid':
                    reason = 'budget-local'
                    continue
                raise
            call = {'provider': provider, 'id': identity, 'reason': reason}
            self.calls.append(call)
            started = time.monotonic()
            chunks = None
            state = 'failed'
            meta = {}
            try:
                if provider == 'OpenAI':
                    key = EyeballCredentialStore().read()
                    if not key:
                        raise Blocked('Credential unavailable')
                    engine = HostedEvaluation(key, s['project'])
                else:
                    from tools.eyeball_conversation_eval import EvaluationProvider
                    engine = EvaluationProvider(self.port, False)
                outgoing = messages
                if provider == 'OpenAI' and self.public_only:
                    outgoing = public_payload(messages)
                flight = DraftFlight(engine, outgoing, call)
                limit = 8 if self.canary else (20 if provider == 'OpenAI' else 90)
                while not flight.done.wait(.1):
                    if self.cancelled.is_set() or time.monotonic() - started >= limit:
                        break
                chunks, state = flight.wait(0)
                if self.cancelled.is_set():
                    chunks, state = None, 'cancelled'
                if engine.calls:
                    meta = engine.calls[-1].copy()
            finally:
                elapsed = time.monotonic() - started
                n = meta.get('input_tokens', meta.get('prompt_eval_count'))
                out = meta.get('output_tokens', meta.get('eval_count'))
                cached = meta.get('cached_tokens', 0)
                cost = None
                if n is not None and out is not None:
                    cost = (n - cached)*.10 + cached*.01 + out*.50 if provider == 'OpenAI' else 0
                call.update(state=state, elapsed=elapsed, input=n, output=out, cached=cached,
                            cost=cost, load_ns=meta.get('load_duration'))
                with transaction(self.path) as db:
                    db.execute("""UPDATE calls SET state=?, first=?, elapsed=?, input=?,output=?,
                               cached=?,cost=? WHERE id=?""",
                               (state, call.get('first_content_s'), elapsed,n,out,cached,cost,identity))
                    if provider == 'OpenAI' and (not chunks or cost is None or cost > RESERVE):
                        db.execute('UPDATE settings SET hosted_on=0')
            if chunks:
                yield ChatEvent('delta', {'text': ''.join(chunks)})
                yield ChatEvent('done', {})
                return
            reason = 'failure-local'
        raise Blocked('No qualified provider reply')


# Never export arbitrary visitor text, prior messages, or browser observations.
def public_request(messages):
    return (len(messages) == 2 and messages[0]['role'] == 'system'
            and messages[-1]['role'] == 'user'
            and messages[-1]['content'].lower().strip(' ?!.') in PUBLIC_QUESTIONS)


LIVE_TOPICS = frozenset({'how does rain form', 'why is the sky blue',
                         'explain how photosynthesis works', 'explain machine learning in simple terms'})


def eligible(messages):
    return public_request(messages) and messages[-1]['content'].lower().strip(' ?!.') in LIVE_TOPICS


def arm_canary(path):
    # Enrollment is single-use. Neither restart nor a dashboard toggle can refill it.
    with transaction(path) as db:
        s = settings(db)
        count, held, _ = totals(db)
        if not allowed(s, count, held, time.time()) or s['mode'] != 'Hybrid':
            raise Blocked('Verify credit and hybrid mode first')
        db.execute('CREATE TABLE canary(remaining INTEGER, until REAL)')
        db.execute('INSERT INTO canary VALUES(4,?)', (time.time()+3600,))


def canary_open(db):
    return (db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='canary'").fetchone()
            is not None and db.execute('SELECT 1 FROM canary WHERE remaining>0 AND until>?',
                                       (time.time(),)).fetchone() is not None)


def record_local(first, started, record):
    # Observe only numeric completion counters on a provisioned Windows worker.
    path = default_path()
    if not path.is_file():
        return
    elapsed = time.monotonic()-started
    with transaction(path) as db:
        if not db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='canary'").fetchone():
            return
        db.execute('''INSERT INTO calls(at,provider,reason,state,reserved,first,elapsed,input,
                     output,cached,cost) VALUES(?, 'Ollama','live-local','complete',0,?,?,?,?,0,0)''',
                   (time.time()-elapsed,first,elapsed,record.get('prompt_eval_count'),record.get('eval_count')))
        db.execute("DELETE FROM calls WHERE reason='live-local' AND id NOT IN "
                   "(SELECT id FROM calls WHERE reason='live-local' ORDER BY id DESC LIMIT 500)")


def live_draft(messages, turn, attempt, deadline, cancelled, stop):
    # No system prompt from the job, no transcript, no dynamic user data.
    if (attempt != 1 or not eligible(messages) or not default_path().is_file()
            or time.monotonic()+12 >= deadline or cancelled.is_set() or stop.is_set()):
        return None
    with transaction(default_path()) as db:
        if not canary_open(db) or settings(db)['mode'] == 'Ollama':
            return None
    provider = RoutedProvider(public_only=True)
    provider.canary = True
    provider.cancelled = cancelled
    provider.set_trace(turn, attempt)
    text = ''.join(event.data['text'] for event in provider.stream(messages) if event.kind == 'delta')
    if not text or stop.is_set() or cancelled.is_set() or time.monotonic() >= deadline:
        return None
    with transaction(default_path()) as db:
        s = settings(db)
        if not s['hosted_on'] or s['mode']=='Ollama':
            return None
    return text


def public_payload(messages):
    # Only constants and a canonical public question cross the network.
    # Never interpolate a system message, even from our own relay.
    from chat.policy import SYSTEM_IDENTITY, PUBLIC_CONTEXT, FACTUAL_DISCIPLINE
    if not public_request(messages):
        raise Blocked('Outside hosted privacy scope')
    question = messages[-1]['content'].lower().strip(' ?!.')
    return [{'role': 'system', 'content': '\n'.join((
        SYSTEM_IDENTITY, PUBLIC_CONTEXT, FACTUAL_DISCIPLINE,
        'Answer the public question briefly in English. Use only approved facts about OES.'))},
        {'role': 'user', 'content': question + '?'}]


# Exact, non-personal public intents for the initial controlled release. Production
# dispatches use canonical questions, never a visitor transcript or tracking fields.
PUBLIC_QUESTIONS = frozenset({
    'how does rain form', 'why is the sky blue', 'how do solar panels work',
    'explain how photosynthesis works', 'explain machine learning in simple terms',
    'what does oes build and where is the company based', 'what does oes do',
    'what is oes', 'what does oes build', 'who is eyeball', 'what is chaseingreen',
    'what is lottovate', 'tell me a lighthouse joke', 'hi u quirky eyeball',
    'imagine you woke up human tomorrow. what would you do first',
    'compare a waitlist with fixed time slots for a pottery studio. recommend a first experiment, a risk, and a measurable success criterion',
    'plan a two-week pilot for a bike rental shop to reduce double bookings. include a low-cost baseline, a decision rule, and one privacy safeguard',
    'we have 36 bookings and 4 instructors. each instructor handles 3 bookings per hour. how many hours are needed? explain in one sentence',
})
