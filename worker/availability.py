"""Read-only dispatch eligibility. Actual hosted calls must reserve again."""
import sqlite3
import time
from contextlib import closing


def routes(path=None):
    try:
        from .intelligence import allowed, default_path, settings, totals
        path = path or default_path()
        with closing(sqlite3.connect(path.resolve().as_uri() + '?mode=ro', uri=True, timeout=.5)) as db:
            db.row_factory = sqlite3.Row
            s = settings(db)
            local = bool(s['local_on'] and s['mode'] in ('Hybrid', 'Ollama'))
            count, held, _ = totals(db)
            return local, s['mode'] in ('Hybrid', 'OpenAI') and allowed(s, count, held, time.time())
    except (ImportError, OSError, ValueError, TypeError, KeyError, sqlite3.Error):
        # No hosted access on an unreadable budget. Preserve the local path.
        return True, False
