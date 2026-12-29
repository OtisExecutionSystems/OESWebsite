"""Native, bounded Windows notification-area lifecycle for OES Core."""
from dataclasses import dataclass
import ctypes
from ctypes import wintypes
import logging
from pathlib import Path
import threading


LOG = logging.getLogger(__name__)
TRAY_START_SECONDS = 2.0
TRAY_STOP_SECONDS = 2.0

WM_NULL = 0x0000
WM_NCCREATE = 0x0081
WM_CREATE = 0x0001
WM_CONTEXTMENU = 0x007B
WM_LBUTTONUP = 0x0202
WM_RBUTTONUP = 0x0205
WM_USER = 0x0400
WM_TRAY_CALLBACK = WM_USER + 11
WM_TRAY_STOP = WM_USER + 12
NIN_SELECT = WM_USER
NIN_KEYSELECT = WM_USER + 1

NIF_MESSAGE = 0x01
NIF_ICON = 0x02
NIF_TIP = 0x04
NIF_GUID = 0x20
NIM_ADD = 0
NIM_MODIFY = 1
NIM_DELETE = 2
NIM_SETVERSION = 4
NOTIFYICON_VERSION_4 = 4

IMAGE_ICON = 1
LR_LOADFROMFILE = 0x10
LR_DEFAULTSIZE = 0x40
WS_POPUP = 0x80000000
MF_STRING = 0x0000
MF_DEFAULT = 0x1000
TPM_RIGHTALIGN = 0x0008
TPM_BOTTOMALIGN = 0x0020
TPM_RETURNCMD = 0x0100


class GUID(ctypes.Structure):
    _fields_ = [
        ('Data1', wintypes.DWORD),
        ('Data2', wintypes.WORD),
        ('Data3', wintypes.WORD),
        ('Data4', wintypes.BYTE * 8),
    ]


class _VERSION_OR_TIMEOUT(ctypes.Union):
    _fields_ = [('uTimeout', wintypes.UINT), ('uVersion', wintypes.UINT)]


class NOTIFYICONDATAW(ctypes.Structure):
    _anonymous_ = ('version_or_timeout',)
    _fields_ = [
        ('cbSize', wintypes.DWORD),
        ('hWnd', wintypes.HWND),
        ('uID', wintypes.UINT),
        ('uFlags', wintypes.UINT),
        ('uCallbackMessage', wintypes.UINT),
        ('hIcon', wintypes.HICON),
        ('szTip', wintypes.WCHAR * 128),
        ('dwState', wintypes.DWORD),
        ('dwStateMask', wintypes.DWORD),
        ('szInfo', wintypes.WCHAR * 256),
        ('version_or_timeout', _VERSION_OR_TIMEOUT),
        ('szInfoTitle', wintypes.WCHAR * 64),
        ('dwInfoFlags', wintypes.DWORD),
        ('guidItem', GUID),
        ('hBalloonIcon', wintypes.HICON),
    ]


WNDPROC = ctypes.WINFUNCTYPE(
    ctypes.c_ssize_t,
    wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM,
)


class WNDCLASSEXW(ctypes.Structure):
    _fields_ = [
        ('cbSize', wintypes.UINT),
        ('style', wintypes.UINT),
        ('lpfnWndProc', WNDPROC),
        ('cbClsExtra', ctypes.c_int),
        ('cbWndExtra', ctypes.c_int),
        ('hInstance', wintypes.HINSTANCE),
        ('hIcon', wintypes.HICON),
        ('hCursor', wintypes.HANDLE),
        ('hbrBackground', wintypes.HBRUSH),
        ('lpszMenuName', wintypes.LPCWSTR),
        ('lpszClassName', wintypes.LPCWSTR),
        ('hIconSm', wintypes.HICON),
    ]


_user32 = ctypes.WinDLL('user32', use_last_error=True)
_shell32 = ctypes.WinDLL('shell32', use_last_error=True)
_kernel32 = ctypes.WinDLL('kernel32', use_last_error=True)


def _api(dll, name, argtypes, restype):
    function = getattr(dll, name)
    function.argtypes = argtypes
    function.restype = restype
    return function


RegisterClassExW = _api(_user32, 'RegisterClassExW',
                        (ctypes.POINTER(WNDCLASSEXW),), wintypes.ATOM)
UnregisterClassW = _api(_user32, 'UnregisterClassW',
                        (wintypes.LPCWSTR, wintypes.HINSTANCE), wintypes.BOOL)
CreateWindowExW = _api(
    _user32, 'CreateWindowExW',
    (wintypes.DWORD, wintypes.LPCWSTR, wintypes.LPCWSTR, wintypes.DWORD,
     ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int, wintypes.HWND,
     wintypes.HMENU, wintypes.HINSTANCE, wintypes.LPVOID), wintypes.HWND)
DestroyWindow = _api(_user32, 'DestroyWindow', (wintypes.HWND,), wintypes.BOOL)
DefWindowProcW = _api(
    _user32, 'DefWindowProcW',
    (wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM),
    ctypes.c_ssize_t)
GetMessageW = _api(
    _user32, 'GetMessageW',
    (ctypes.POINTER(wintypes.MSG), wintypes.HWND, wintypes.UINT, wintypes.UINT),
    ctypes.c_int)
TranslateMessage = _api(
    _user32, 'TranslateMessage', (ctypes.POINTER(wintypes.MSG),), wintypes.BOOL)
DispatchMessageW = _api(
    _user32, 'DispatchMessageW', (ctypes.POINTER(wintypes.MSG),), ctypes.c_ssize_t)
PostMessageW = _api(
    _user32, 'PostMessageW',
    (wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM), wintypes.BOOL)
PostQuitMessage = _api(_user32, 'PostQuitMessage', (ctypes.c_int,), None)
LoadImageW = _api(
    _user32, 'LoadImageW',
    (wintypes.HINSTANCE, wintypes.LPCWSTR, wintypes.UINT,
     ctypes.c_int, ctypes.c_int, wintypes.UINT), wintypes.HANDLE)
DestroyIcon = _api(_user32, 'DestroyIcon', (wintypes.HICON,), wintypes.BOOL)
CreatePopupMenu = _api(_user32, 'CreatePopupMenu', (), wintypes.HMENU)
AppendMenuW = _api(
    _user32, 'AppendMenuW',
    (wintypes.HMENU, wintypes.UINT, ctypes.c_size_t, wintypes.LPCWSTR),
    wintypes.BOOL)
DestroyMenu = _api(_user32, 'DestroyMenu', (wintypes.HMENU,), wintypes.BOOL)
SetForegroundWindow = _api(
    _user32, 'SetForegroundWindow', (wintypes.HWND,), wintypes.BOOL)
GetCursorPos = _api(
    _user32, 'GetCursorPos', (ctypes.POINTER(wintypes.POINT),), wintypes.BOOL)
TrackPopupMenuEx = _api(
    _user32, 'TrackPopupMenuEx',
    (wintypes.HMENU, wintypes.UINT, ctypes.c_int, ctypes.c_int,
     wintypes.HWND, wintypes.LPVOID), wintypes.UINT)
RegisterWindowMessageW = _api(
    _user32, 'RegisterWindowMessageW', (wintypes.LPCWSTR,), wintypes.UINT)
Shell_NotifyIconW = _api(
    _shell32, 'Shell_NotifyIconW',
    (wintypes.DWORD, ctypes.POINTER(NOTIFYICONDATAW)), wintypes.BOOL)
GetModuleHandleW = _api(
    _kernel32, 'GetModuleHandleW', (wintypes.LPCWSTR,), wintypes.HMODULE)

TASKBAR_CREATED = RegisterWindowMessageW('TaskbarCreated')
OES_TRAY_GUID = GUID(
    0x7D3D8838, 0x55F1, 0x4B3D,
    (wintypes.BYTE * 8)(0x91, 0xA4, 0x2F, 0x2A, 0xA9, 0xCD, 0xE7, 0x47))
_WINDOWS = {}


@dataclass(frozen=True)
class TrayAction:
    label: str
    callback: object
    default: bool = False


def _copy_guid(target):
    ctypes.memmove(ctypes.byref(target), ctypes.byref(OES_TRAY_GUID),
                   ctypes.sizeof(GUID))


@WNDPROC
def _window_proc(hwnd, message, wparam, lparam):
    if message == WM_NCCREATE:
        return 1
    if message == WM_CREATE:
        return 0
    backend = _WINDOWS.get(int(hwnd))
    if backend is None:
        return DefWindowProcW(hwnd, message, wparam, lparam)
    return backend.handle_message(message, wparam, lparam)


class NativeTrayBackend:
    """Owns one HWND, HICON and Win32 notification registration."""

    def __init__(self, icon_path, title, actions):
        self.icon_path = Path(icon_path)
        self.title = title
        self.actions = tuple(actions)
        self.hwnd = None
        self.hicon = None
        self.instance = None
        self.class_name = f'OESCoreTrayWindow{id(self):x}'
        self.registered = False
        self.failure_reason = None

    def _data(self, flags=0, icon=None, title=None):
        data = NOTIFYICONDATAW(
            cbSize=ctypes.sizeof(NOTIFYICONDATAW), hWnd=self.hwnd, uID=1,
            uFlags=flags, uCallbackMessage=WM_TRAY_CALLBACK, hIcon=icon,
            szTip=(title if title is not None else self.title)[:127])
        _copy_guid(data.guidItem)
        return data

    @staticmethod
    def _notify(code, data):
        return bool(Shell_NotifyIconW(code, ctypes.byref(data)))

    def register_icon(self):
        add = self._data(NIF_MESSAGE | NIF_ICON | NIF_TIP | NIF_GUID, self.hicon)
        if not self._notify(NIM_ADD, add):
            self.failure_reason = 'tray_registration_failed'
            return False
        version = self._data(NIF_GUID)
        version.uVersion = NOTIFYICON_VERSION_4
        if not self._notify(NIM_SETVERSION, version):
            self._notify(NIM_DELETE, self._data(NIF_GUID))
            self.failure_reason = 'tray_version_failed'
            return False
        self.registered = True
        return True

    def update_title(self, title):
        self.title = title
        if not self.registered:
            return True
        return self._notify(NIM_MODIFY, self._data(NIF_TIP | NIF_GUID, title=title))

    def _invoke(self, index):
        if 0 <= index < len(self.actions):
            try:
                self.actions[index].callback()
            except Exception:
                LOG.warning('OES Core tray callback failed category=tray_callback')

    def _show_menu(self):
        menu = CreatePopupMenu()
        if not menu:
            return
        try:
            for index, action in enumerate(self.actions, 1):
                flags = MF_STRING | (MF_DEFAULT if action.default else 0)
                if not AppendMenuW(menu, flags, index, action.label):
                    return
            point = wintypes.POINT()
            if not GetCursorPos(ctypes.byref(point)):
                return
            SetForegroundWindow(self.hwnd)
            command = TrackPopupMenuEx(
                menu, TPM_RIGHTALIGN | TPM_BOTTOMALIGN | TPM_RETURNCMD,
                point.x, point.y, self.hwnd, None)
            PostMessageW(self.hwnd, WM_NULL, 0, 0)
            if command:
                self._invoke(command - 1)
        finally:
            DestroyMenu(menu)

    def handle_message(self, message, wparam, lparam):
        if message == WM_TRAY_STOP:
            PostQuitMessage(0)
            return 0
        if message == TASKBAR_CREATED:
            self.registered = False
            if not self.register_icon():
                LOG.warning('OES Core tray failed category=tray_recovery_failed')
            return 0
        if message == WM_TRAY_CALLBACK:
            event = int(lparam) & 0xFFFF
            if event in (WM_LBUTTONUP, NIN_SELECT, NIN_KEYSELECT):
                default = next((i for i, action in enumerate(self.actions)
                                if action.default), 0)
                self._invoke(default)
            elif event in (WM_CONTEXTMENU, WM_RBUTTONUP):
                self._show_menu()
            return 0
        return DefWindowProcW(self.hwnd, message, wparam, lparam)

    def request_stop(self):
        if self.hwnd:
            PostMessageW(self.hwnd, WM_TRAY_STOP, 0, 0)

    def _create(self):
        self.instance = GetModuleHandleW(None)
        window_class = WNDCLASSEXW(
            cbSize=ctypes.sizeof(WNDCLASSEXW), style=0,
            lpfnWndProc=_window_proc, cbClsExtra=0, cbWndExtra=0,
            hInstance=self.instance, hIcon=None, hCursor=None,
            hbrBackground=None, lpszMenuName=None,
            lpszClassName=self.class_name, hIconSm=None)
        if not RegisterClassExW(ctypes.byref(window_class)):
            self.failure_reason = 'tray_window_class_failed'
            return False
        self.hwnd = CreateWindowExW(
            0, self.class_name, None, WS_POPUP, 0, 0, 0, 0,
            None, None, self.instance, None)
        if not self.hwnd:
            self.failure_reason = 'tray_window_failed'
            return False
        _WINDOWS[int(self.hwnd)] = self
        self.hicon = LoadImageW(
            None, str(self.icon_path), IMAGE_ICON, 0, 0,
            LR_LOADFROMFILE | LR_DEFAULTSIZE)
        if not self.hicon:
            self.failure_reason = 'tray_icon_failed'
            return False
        return self.register_icon()

    def _cleanup(self):
        if self.registered and self.hwnd:
            self._notify(NIM_DELETE, self._data(NIF_GUID))
            self.registered = False
        if self.hwnd:
            _WINDOWS.pop(int(self.hwnd), None)
            DestroyWindow(self.hwnd)
            self.hwnd = None
        if self.hicon:
            DestroyIcon(self.hicon)
            self.hicon = None
        if self.instance:
            UnregisterClassW(self.class_name, self.instance)
            self.instance = None

    def run(self, ready):
        try:
            if not self._create():
                return
            ready.set()
            message = wintypes.MSG()
            while True:
                result = GetMessageW(ctypes.byref(message), None, 0, 0)
                if result <= 0:
                    break
                TranslateMessage(ctypes.byref(message))
                DispatchMessageW(ctypes.byref(message))
        except Exception:
            self.failure_reason = self.failure_reason or 'tray_thread_failed'
        finally:
            ready.set()
            self._cleanup()


class TrayController:
    """Starts and stops exactly one native tray backend on a daemon thread."""

    def __init__(self, icon_path, actions, failure_callback=lambda reason: None,
                 backend_factory=NativeTrayBackend,
                 start_seconds=TRAY_START_SECONDS, stop_seconds=TRAY_STOP_SECONDS):
        self.icon_path = Path(icon_path)
        self.actions = tuple(actions)
        self.failure_callback = failure_callback
        self.backend_factory = backend_factory
        self.start_seconds = start_seconds
        self.stop_seconds = stop_seconds
        self.thread = None
        self.backend = None
        self.ready = threading.Event()
        self._title = 'OES Core'
        self._failure_reason = None

    @property
    def title(self):
        return self._title

    @title.setter
    def title(self, value):
        self._title = value
        if self.backend is not None and not self.backend.update_title(value):
            self._report('tray_update_failed')

    def _report(self, reason):
        if not reason or self._failure_reason == reason:
            return
        self._failure_reason = reason
        LOG.warning('OES Core tray failed category=%s', reason)
        try:
            self.failure_callback(reason)
        except Exception:
            pass

    def _run(self):
        backend = self.backend
        backend.run(self.ready)
        if backend.failure_reason:
            self._report(backend.failure_reason)

    def start(self):
        if self.thread is not None and self.thread.is_alive():
            return self.backend is not None and self.backend.registered
        self.ready.clear()
        self._failure_reason = None
        self.backend = self.backend_factory(self.icon_path, self._title, self.actions)
        self.thread = threading.Thread(
            target=self._run, daemon=True, name='oes-core-native-tray')
        self.thread.start()
        if not self.ready.wait(self.start_seconds):
            self._report('tray_start_timeout')
            return False
        if not self.backend.registered:
            self._report(self.backend.failure_reason or 'tray_registration_failed')
            return False
        return True

    def stop(self):
        if self.backend is not None:
            self.backend.request_stop()
        if self.thread is not None and self.thread is not threading.current_thread():
            self.thread.join(timeout=self.stop_seconds)
            if self.thread.is_alive():
                self._report('tray_stop_timeout')
