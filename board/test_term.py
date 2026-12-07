"""內嵌終端機的整合測試：python3 test_term.py（起一個用 /bin/sh 的臨時服務，不碰真專案）。"""
from __future__ import annotations

import base64
import http.client
import json
import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from urllib.parse import quote

PORT = 8791
HOST = f"127.0.0.1:{PORT}"
BASE = {"Content-Type": "application/json", "X-Board": "1", "Origin": f"http://{HOST}"}


def call(method: str, path: str, body: dict | None = None, headers: dict | None = None, host: str = HOST) -> tuple[int, dict]:
    conn = http.client.HTTPConnection("127.0.0.1", PORT, timeout=10)
    conn.putrequest(method, path, skip_host=True)
    for key, value in {"Host": host, **(headers or {})}.items():
        conn.putheader(key, value)
    data = json.dumps(body).encode() if body is not None else b""
    conn.putheader("Content-Length", str(len(data)))
    conn.endheaders(data)
    res = conn.getresponse()
    return res.status, json.loads(res.read() or b"{}")


def read_stream(card_id: str, token: str, until: str, seconds: float = 8) -> str:
    conn = http.client.HTTPConnection("127.0.0.1", PORT, timeout=seconds)
    conn.request("GET", f"/api/term/stream?id={quote(card_id)}", headers={"Host": HOST, "X-Board-Token": token})
    res = conn.getresponse()
    assert res.status == 200, res.status
    text, end = "", time.time() + seconds
    while until not in text and time.time() < end:
        line = res.fp.readline().decode()
        if line.startswith("data: "):
            text += base64.b64decode(line[6:]).decode("utf-8", "replace")
    conn.close()
    return text


def main() -> None:
    work = Path(tempfile.mkdtemp())
    (work / "repo" / "ai" / "spec").mkdir(parents=True)
    (work / "projects.json").write_text(json.dumps([{"name": "試片", "path": str(work / "repo")}]), encoding="utf-8")
    env = {**os.environ, "BOARD_PORT": str(PORT), "BOARD_PROJECTS": str(work / "projects.json"), "BOARD_STATE": str(work / "state.json"), "BOARD_TERM_CMD": "/bin/sh"}
    server = subprocess.Popen([sys.executable, "server.py"], cwd=Path(__file__).parent, env=env, stdout=subprocess.DEVNULL)
    try:
        time.sleep(1)
        status, state = call("GET", "/api/state")
        assert status == 200 and state["token"], "讀不到狀態"
        token = state["token"]
        auth = {**BASE, "X-Board-Token": token}

        assert call("GET", "/api/state", host="evil.example")[0] == 403, "別的 Host 要被擋"
        assert call("GET", "/term.py")[0] == 404 and call("GET", "/server.py")[0] == 404, "原始碼不外露"

        status, made = call("POST", "/api/case", {"project": "試片", "title": "回報表單", "slug": "report-form", "need": "讓使用者回報問題", "size": "mid"}, BASE)
        assert status == 200, made
        card = made["id"]

        assert call("POST", "/api/open", {"id": card}, BASE)[0] == 403, "沒帶權杖不能開終端機"
        assert call("POST", "/api/open", {"id": card}, {**BASE, "X-Board-Token": "x"})[0] == 403, "權杖錯要被擋"
        assert call("POST", "/api/term/input", {"id": card, "data": "x"}, auth)[0] == 409, "還沒開就不能寫"
        assert call("POST", "/api/open", {"id": card}, auth)[0] == 200
        assert call("POST", "/api/open", {"id": card}, {**auth, "Origin": "http://evil.example"})[0] == 403, "別的來源要被擋"
        assert call("GET", f"/api/term/stream?id={quote(card)}", headers={"X-Board-Token": "bad"})[0] == 403, "串流也要權杖"
        assert next(c for c in call("GET", "/api/state")[1]["cards"] if c["id"] == card)["workspace"] is True

        assert call("POST", "/api/term/resize", {"id": card, "cols": 100, "rows": 30}, auth)[0] == 200
        assert call("POST", "/api/term/resize", {"id": card, "cols": 9999, "rows": 30}, auth)[0] == 409
        call("POST", "/api/term/input", {"id": card, "data": "echo $((40+2)) && pwd && stty size\n"}, auth)
        out = read_stream(card, token, "30 100")
        assert "42" in out and str(work / "repo") in out and "30 100" in out, out

        # 看板送的指令只填進去、不送 Enter：補一個 Enter 之前不會被執行。
        status, sent = call("POST", "/api/send", {"id": card}, auth)
        assert status == 200 and "讓使用者回報問題" in sent["sent"] and "\n" not in sent["sent"], sent
        call("POST", "/api/term/input", {"id": card, "data": "\x15echo done-marker\n"}, auth)
        out = read_stream(card, token, "done-marker\r\n")
        assert "not found" not in out, f"範本指令被執行了：{out[-300:]}"

        assert call("POST", "/api/term/close", {"id": card}, auth)[0] == 200
        time.sleep(0.5)
        assert next(c for c in call("GET", "/api/state")[1]["cards"] if c["id"] == card)["workspace"] is False
        print("PASS 14 項")
    finally:
        server.terminate()


if __name__ == "__main__":
    main()
