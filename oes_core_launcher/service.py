"""Per-user Windows service host. No listener, UI, credential files or desktop input."""
import json
import os
import subprocess
import threading
import time
from dataclasses import asdict
from .config import local_data_dir
from .controller import CoreController, CoreStatus, start_ollama_application
from .credentials import WindowsCredentialStore
from .instance import SingleInstance

TASK = 'OES Eyeball Service'
ROOT = local_data_dir()
STATUS = ROOT / 'service-status.json'
STOP = ROOT / 'service-stopped'
RESTART = ROOT / 'service-restart'


def report(controller):
    status = asdict(controller.status)
    status['detail'] = 'Retrying service startup' if status['detail'] else ''
    status.update(at=time.time(), host=os.getpid(),
                  pid=getattr(controller.process, 'pid', None))
    tmp = STATUS.with_suffix('.tmp')
    tmp.write_text(json.dumps(status), encoding='utf8')
    tmp.replace(STATUS)


def read_status():
    try:
        data = json.loads(STATUS.read_text(encoding='utf8'))
        if 0 <= time.time()-data['at'] < 15:
            return CoreStatus(**{key:data[key] for key in CoreStatus.__dataclass_fields__})
    except (ValueError, KeyError, OSError, TypeError):
        pass
    return CoreStatus(detail='Service stopped' if STOP.exists() else 'Waiting for service')


def run():
    instance = SingleInstance(ROOT/'service.lock')
    if not instance.acquire():
        return
    controller = CoreController(secret_store=WindowsCredentialStore(), poll_seconds=5)
    controller.allow_hosted_start = True
    retry = 0
    # Give the native login startup entry time to bind before recovery.
    revive = time.monotonic() + 35
    delay = 2
    started = 0
    try:
        while not STOP.exists():
            now = time.monotonic()
            if RESTART.exists():
                RESTART.unlink(missing_ok=True)
                controller.stop()
                retry = 0
            if controller.process is None and now >= retry:
                if started and now-started > 60:
                    delay = 2
                started = now
                controller.start()
                retry = time.monotonic()+delay
                delay = min(60, delay*2)
            if controller.status.ollama == 'Unavailable' and controller.process and now >= revive:
                revive = now+60
                try:
                    start_ollama_application()
                except (ValueError, OSError):
                    pass
            try:
                report(controller)
            except OSError:
                pass
            time.sleep(1)
    finally:
        try:
            controller.close()
            report(controller)
        finally:
            instance.release()


class ServiceClient:
    """A dashboard owns only this observer. Close never sends a service command."""
    def __init__(self, callback):
        self.callback = callback
        self.status = read_status()
        self.closed = threading.Event()

    def observe(self):
        while not self.closed.is_set():
            self.status = read_status()
            self.callback(self.status)
            self.closed.wait(1)

    def close(self):
        self.closed.set()

    def start(self):
        if STOP.exists():
            # A deliberate stop may still be draining a long poll.
            for _ in range(45):
                if read_status().worker == 'Stopped':
                    break
                time.sleep(.5)
            STOP.unlink(missing_ok=True)
        subprocess.run([os.path.join(os.environ['SystemRoot'],'System32','schtasks.exe'),
                        '/Run','/TN',TASK], creationflags=subprocess.CREATE_NO_WINDOW,
                       capture_output=True, timeout=10, check=True)

    def stop(self):
        RESTART.unlink(missing_ok=True)
        STOP.touch()

    def restart(self):
        if self.status.worker == 'Running':
            RESTART.touch()
        else:
            self.start()


if __name__ == '__main__':
    run()
