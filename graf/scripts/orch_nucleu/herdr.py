"""Client pentru API-ul pe socket al herdr (protocol 22): JSON pe linii, o cerere pe conexiune.

Windows: named pipe `\\\\.\\pipe\\<HERDR_SOCKET_PATH>`. Unix: socket AF_UNIX la HERDR_SOCKET_PATH.
"""
import itertools
import json
import os
import socket
import sys
import time

B = chr(92)  # backslash; construit explicit ca să nu depindă de escaping-ul shell-ului
_ids = itertools.count(1)


class HerdrError(RuntimeError):
    def __init__(self, method, error):
        self.method, self.error = method, error
        code = error.get("code") if isinstance(error, dict) else None
        self.code = code
        super().__init__(f"{method}: {error}")


def _open(path, tries=50):
    if sys.platform != "win32":
        s = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        s.connect(path)
        return s.makefile("rwb", buffering=0)
    for i in range(tries):
        try:
            return open(B + B + "." + B + "pipe" + B + path, "r+b", buffering=0)
        except OSError as e:  # ERROR_PIPE_BUSY (231): serverul încă recreează instanța pipe-ului
            if getattr(e, "winerror", None) != 231 or i == tries - 1:
                raise
            time.sleep(0.02)
    raise OSError("pipe herdr indisponibil")


def _cancel_io(f):
    """Deblochează un readline() aflat în alt fir: CancelIoEx pe Windows, shutdown pe Unix."""
    try:
        if sys.platform == "win32":
            import ctypes
            import msvcrt
            ctypes.windll.kernel32.CancelIoEx(msvcrt.get_osfhandle(f.fileno()), None)
        else:
            socket.socket(fileno=os.dup(f.fileno())).shutdown(socket.SHUT_RDWR)
    except OSError:
        pass


class Subscription:
    """Abonare deschisă eager (evenimentele nu se pierd între subscribe și prima iterație).
    `close()` e sigur din alt fir; herdr NU trimite EOF când pane-ul abonat se închide."""

    def __init__(self, path, subscriptions):
        self.f = _open(path)
        self.closed = False
        self.f.write((json.dumps({"id": "sub", "method": "events.subscribe",
                                  "params": {"subscriptions": subscriptions}}) + "\n").encode())
        first = json.loads(self.f.readline() or b"{}")
        if "error" in first:
            self.f.close()
            raise HerdrError("events.subscribe", first["error"])

    def __iter__(self):
        try:
            for line in iter(self.f.readline, b""):
                yield json.loads(line)
        except OSError:
            if not self.closed:
                raise

    def close(self):
        if self.closed:
            return
        self.closed = True
        _cancel_io(self.f)
        try:
            self.f.close()
        except OSError:
            pass


class Herdr:
    def __init__(self, socket_path=None):
        self.path = socket_path or os.environ.get("HERDR_SOCKET_PATH")
        if not self.path:
            raise RuntimeError("HERDR_SOCKET_PATH lipsește: rulează din interiorul herdr")

    def call(self, method, **params):
        rid = str(next(_ids))
        with _open(self.path) as f:
            f.write((json.dumps({"id": rid, "method": method, "params": params}) + "\n").encode())
            line = f.readline()
        if not line:
            raise HerdrError(method, {"code": "eof", "message": "conexiune închisă fără răspuns"})
        msg = json.loads(line)
        if "error" in msg:
            raise HerdrError(method, msg["error"])
        return msg.get("result", {})

    def subscribe(self, subscriptions):
        """Iterabil de evenimente `{"event", "data"}`; `.close()` oprește abonarea (sigur din alt fir)."""
        return Subscription(self.path, subscriptions)

    def watch(self, pane_id, name=None):
        """Starea agentului din pane, pe evenimente (aceeași interfață ca RemoteHerdr.watch)."""
        return self.subscribe([{"type": "pane.agent_status_changed", "pane_id": pane_id}])

    # ---- scurtături folosite de spawner ------------------------------------
    def snapshot(self):
        return self.call("session.snapshot")["snapshot"]

    def workspace_create(self, label, cwd):
        return self.call("workspace.create", label=label, cwd=cwd, focus=False)

    def tab_create(self, workspace_id, label, cwd, env=None):
        return self.call("tab.create", workspace_id=workspace_id, label=label, cwd=cwd, env=env or {}, focus=False)

    def agent_start(self, name, kind, pane_id, args=(), timeout_ms=60000):
        return self.call("agent.start", name=name, kind=kind, pane_id=pane_id, args=list(args), timeout_ms=timeout_ms)

    def agent_prompt(self, target, text, timeout_ms=None):
        wait = {"timeout_ms": timeout_ms} if timeout_ms is not None else None
        return self.call("agent.prompt", target=target, text=text, wait=wait)

    def agent_wait(self, target, until, timeout_ms):
        return self.call("agent.wait", target=target, until=list(until), timeout_ms=timeout_ms)

    def agent_get(self, target):
        return self.call("agent.get", target=target)

    def send_keys(self, target, keys):
        return self.call("agent.send_keys", target=target, keys=list(keys))

    def agent_read(self, target, lines=120, source="recent_unwrapped"):
        return self.call("agent.read", target=target, source=source, lines=lines, format="text")

    def pane_read(self, pane_id, lines=120, source="recent_unwrapped"):
        return self.call("pane.read", pane_id=pane_id, source=source, lines=lines, format="text")

    def report(self, pane_id, title=None, tokens=None):
        """Metadate doar pentru afișaj în UI-ul herdr; o eroare aici nu trebuie să oprească nodul."""
        try:
            return self.call("pane.report_metadata", pane_id=pane_id, source="orch", title=title,
                             tokens=tokens or {})
        except HerdrError:
            return None

    def notify(self, title, body=None):
        return self.call("notification.show", title=title, body=body)

    def pane_close(self, pane_id):
        return self.call("pane.close", pane_id=pane_id)

    def tab_close(self, tab_id):
        return self.call("tab.close", tab_id=tab_id)

    def workspace_close(self, workspace_id):
        return self.call("workspace.close", workspace_id=workspace_id)
