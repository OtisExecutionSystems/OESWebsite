import logging
import os
import sys
import threading
from .client import OutboundWorker


def main():
    logging.basicConfig(level=logging.WARNING, format='%(levelname)s %(message)s')
    # Never print configuration or raw exceptions (which can contain request data).
    try:
        worker = OutboundWorker(dict(os.environ))
        if sys.platform == 'win32':
            from oes_core_launcher.config import local_data_dir
            if os.environ.get('OES_CORE_SUPERVISED') == '1':
                from oes_core_launcher.instance import SingleInstance
                owner = SingleInstance(local_data_dir() / 'worker.lock')
                if not owner.acquire():
                    raise SystemExit(1)
            worker.owner_routing = (local_data_dir() / 'eyeball-intelligence.sqlite3').is_file()
            if worker.owner_routing and os.environ.get('OES_CORE_SUPERVISED') == '1':
                # Exclusive ownership proves the old live dispatcher is gone.
                # Retain its full reservation and deduplication key.
                try:
                    from .intelligence import default_path, transaction
                    with transaction(default_path()) as db:
                        db.execute("UPDATE calls SET state='interrupted' WHERE state='pending' "
                                   "AND provider='OpenAI' AND reason='live-public'")
                except Exception:
                    logging.warning('Hosted recovery unavailable, retaining local inference')
                    worker.owner_routing = False

        def control():
            # Optional cross-platform launcher control channel. Manual console startup
            # remains unchanged; only the exact local STOP command has meaning.
            try:
                for line in sys.stdin:
                    if line.rstrip('\r\n') == 'STOP':
                        worker.stop.set()
                        return
            except (OSError, ValueError):
                pass
            finally:
                if os.environ.get('OES_CORE_SUPERVISED') == '1':
                    worker.cancelled.set()
                    worker.stop.set()

        threading.Thread(target=control, daemon=True, name='oes-worker-control').start()
        worker.run()
    except KeyboardInterrupt:
        pass
    except Exception:
        logging.error('Worker stopped: invalid configuration or runtime failure')
        raise SystemExit(1) from None


if __name__ == '__main__':
    main()
