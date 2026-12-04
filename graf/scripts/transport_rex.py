"""Rex-only transport: each model turn runs as a native Rex terminal command."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import threading
import uuid


def executable():
    path = shutil.which("rex")
    bundled = (Path.home() / "Library/Application Support/com.superlogical.rex/RexServer"
               / "Versions/Current/Rex Server.app/Contents/MacOS/rex")
    if path:
        return path
    if bundled.is_file() and os.access(bundled, os.X_OK):
        return str(bundled)
    raise RuntimeError("Rex CLI lipsește: instalează rex sau pune-l în PATH; fără fallback la herdr")


def call(rex, *args):
    return subprocess.run([rex, "--autostart=false", *args], text=True, capture_output=True,
                          timeout=15, check=True).stdout


def preflight():
    try:
        call(executable(), "ls", "--json")
    except (OSError, RuntimeError, subprocess.SubprocessError) as e:
        raise SystemExit(f"graf.py: Rex indisponibil ({e}); fără fallback la herdr") from None


def command(kind, args, text):
    exe = shutil.which(kind)
    if not exe:
        raise RuntimeError(f"executabilul {kind} lipsește")
    if kind == "claude":
        return [exe, "--print", *args, "--", text]
    if kind == "codex":
        return [exe, *args, "exec", "--", text]
    if kind == "agy":
        # AGY reads the prompt as the value of --print, never as a positional argument.
        return [exe, *args, f"--print={text}"]
    raise RuntimeError(f"agent neacceptat de Rex: {kind}")


class TransportRex:
    def __init__(self, cwd):
        self.rex, self.cwd = executable(), cwd
        self.tmp = tempfile.TemporaryDirectory(prefix="superboris-rex-")
        self.turns = {}
        self.lock = threading.RLock()

    def reserve(self, kind, args, label):
        command(kind, args, "")  # validate the selected family before reserving
        key = "rex:" + uuid.uuid4().hex
        with self.lock:
            self.turns[key] = {"kind": kind, "args": args, "label": label,
                               "log": Path(self.tmp.name) / key[4:]}
        return key, key

    def send(self, key, text):
        with self.lock:
            turn = self.turns[key]
            if turn.get("block"):
                if self.status(key) == "working":
                    raise RuntimeError("tura Rex încă lucrează")
                # The next turn sees the earlier prompt and short response; continuation also uses brief files.
                text = f"Mesaj anterior:\n{turn['prompt']}\n\nRezultat anterior:\n{self.read(key)[-4000:]}\n\nMesaj curent:\n{text}"
                if not self.stop(key):
                    raise RuntimeError("Rex nu a închis blocul precedent")
            args = command(turn["kind"], turn["args"], text)
            turn["log"].unlink(missing_ok=True)
            out = call(self.rex, "run", "--json", "--keep-open", "--shell=none", "--focus=false",
                       "--cwd", str(self.cwd), "--label", turn["label"], "--", sys.executable, "-u",
                       str(Path(__file__).resolve()), str(turn["log"]), *args)
            ids = json.loads(out)["block_ids"]
            if not isinstance(ids, list) or len(ids) != 1 or not isinstance(ids[0], str) or not ids[0].startswith("block:"):
                raise RuntimeError("Rex nu a întors exact un identificator de bloc")
            turn["block"], turn["prompt"] = ids[0], text
            try:
                turn["wait"] = subprocess.Popen([self.rex, "--autostart=false", "wait", turn["block"]],
                                                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            except OSError:
                self.stop(key)
                raise
            return "trimis"

    def status(self, key):
        with self.lock:
            turn = self.turns.get(key)
            if turn is None:
                return "inchis"
            wait = turn.get("wait")
            if wait is None:
                return "idle"
            code = wait.poll()
            return "working" if code is None else "done" if code == 0 else "inchis"

    def read(self, key):
        with self.lock:
            turn = self.turns.get(key)
            if not turn:
                return ""
            try:
                with turn["log"].open("rb") as f:
                    f.seek(max(0, turn["log"].stat().st_size - 32768))
                    return f.read().decode("utf-8", errors="replace")
            except FileNotFoundError:
                return ""

    def stop(self, key):
        with self.lock:
            turn = self.turns.get(key)
            if not turn or not turn.get("block"):
                return True
            try:
                call(self.rex, "block", "close", turn["block"])
            except subprocess.CalledProcessError as e:
                if e.returncode != 3:  # Rex: resource not found is already closed.
                    return False
            except (OSError, subprocess.SubprocessError):
                return False
            turn.pop("block")
            wait = turn.pop("wait", None)
            if wait is not None and wait.poll() is None:
                wait.terminate()
                try:
                    wait.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    wait.kill()
                    wait.wait()
            return True

    def close(self, key):
        if self.stop(key):
            self.turns.pop(key, None)

    def finish(self):
        for key in list(self.turns):
            self.close(key)
        if not self.turns:
            self.tmp.cleanup()


if __name__ == "__main__":
    # No shell interpolation of the brief, model args, or user text.
    env = {k: v for k, v in os.environ.items()
           if not k.startswith("HERDR_") and k not in ("CLAUDECODE", "CLAUDE_CODE_ENTRYPOINT")}
    env["INVATARE_OPRIT"] = "1"
    with open(sys.argv[1], "wb") as log, subprocess.Popen(sys.argv[2:], env=env, stdout=subprocess.PIPE,
                                                          stderr=subprocess.STDOUT) as child:
        for line in child.stdout:
            log.write(line)
            log.flush()
            sys.stdout.buffer.write(line)
            sys.stdout.buffer.flush()
        sys.exit(child.wait())
