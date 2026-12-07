"""看板內嵌終端機：每個案子一個 pty。輸出留一段回捲，瀏覽器用 SSE 讀、用 POST 寫。"""
from __future__ import annotations

import fcntl
import os
import pty
import secrets
import signal
import struct
import termios
import threading

TOKEN = secrets.token_urlsafe(24)
KEEP = 256_000
WAIT = 15.0


class Session:
    def __init__(self, cwd: str, argv: list[str]) -> None:
        pid, fd = pty.fork()
        if pid == 0:
            try:
                os.chdir(cwd)
                os.execvpe(argv[0], argv, {**os.environ, "TERM": "xterm-256color"})
            finally:
                os._exit(127)
        self.pid, self.fd = pid, fd
        self.buf = bytearray()
        self.base = 0
        self.alive = True
        self.cond = threading.Condition()
        threading.Thread(target=self._pump, daemon=True).start()

    def _pump(self) -> None:
        while True:
            try:
                data = os.read(self.fd, 65536)
            except OSError:
                data = b""
            with self.cond:
                if not data:
                    self.alive = False
                    self.cond.notify_all()
                    break
                self.buf += data
                over = len(self.buf) - KEEP
                if over > 0:
                    del self.buf[:over]
                    self.base += over
                self.cond.notify_all()
        try:
            os.waitpid(self.pid, 0)
        except ChildProcessError:
            pass

    def read_from(self, pos: int) -> tuple[bytes, int, bool]:
        """回傳 pos 之後的輸出；沒有新輸出就最多等 WAIT 秒。"""
        with self.cond:
            if self.alive and pos >= self.base + len(self.buf):
                self.cond.wait(WAIT)
            start = max(pos, self.base)
            data = bytes(self.buf[start - self.base:])
            return data, start + len(data), self.alive

    def write(self, data: bytes) -> None:
        os.write(self.fd, data)

    def resize(self, cols: int, rows: int) -> None:
        fcntl.ioctl(self.fd, termios.TIOCSWINSZ, struct.pack("HHHH", rows, cols, 0, 0))

    def close(self) -> None:
        try:
            os.kill(self.pid, signal.SIGHUP)
        except ProcessLookupError:
            pass


class Terminals:
    def __init__(self) -> None:
        self._all: dict[str, Session] = {}
        self._lock = threading.Lock()

    def get(self, card_id: str) -> Session | None:
        session = self._all.get(card_id)
        return session if session and session.alive else None

    def open(self, card_id: str, cwd: str, argv: list[str]) -> Session:
        with self._lock:
            session = self.get(card_id)
            if not session:
                session = Session(cwd, argv)
                self._all[card_id] = session
            return session

    def close(self, card_id: str) -> None:
        with self._lock:
            session = self._all.pop(card_id, None)
        if session:
            session.close()
