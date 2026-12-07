#!/usr/bin/env python3
"""片場進度板的本機服務：讀各專案的案子資料夾算出走到第幾步，並在頁面裡替每個案子開一個終端機。

只聽 127.0.0.1，/api 只認本機的 Host。終端機的讀寫另外要帶這次啟動產生的權杖。
看板按鈕送進終端機的指令由這裡的範本產生，不送 Enter，由人在終端機按下才執行。
BOARD_TERM_CMD 可換掉終端機裡跑的指令（預設啟動 claude，離開後留在 shell）。
"""
from __future__ import annotations

import json
import os
import base64
import hmac
import re
import shlex
import subprocess
import sys
from datetime import date
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

import term

ROOT = Path(__file__).resolve().parent
PORT = int(os.environ.get("BOARD_PORT", "8765"))
CONFIG = Path(os.environ.get("BOARD_PROJECTS", ROOT / "projects.json"))
STATE = Path(os.environ.get("BOARD_STATE", ROOT / "state.json"))
TERM_CMD = shlex.split(os.environ.get("BOARD_TERM_CMD", "")) or ["/bin/zsh", "-lic", "claude; exec /bin/zsh -l"]
TERMS = term.Terminals()
HOSTS = (f"127.0.0.1:{PORT}", f"localhost:{PORT}")

PATHS = {
    "cxo": [1, 2, 13, 15],
    "fix": [1, 2, 4, 10, 11, 15, 16],
    "bug": [1, 2, 4, 7, 8, 9, 10, 11, 12, 15, 16],
    "mid": [1, 2, 3, 4, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16],
    "big": list(range(1, 17)),
}
FILE_STEPS = {3: "design.md", 5: "product-gate.json（continue）", 6: "grill-*.md", 7: "implementation_plan.md 與 task.md", 11: "ledger.md", 15: "walkthrough.md"}
ENT_STEPS = {2, 6, 7, 15}
RETAKE_FROM, RETAKE_TO = {11, 12, 14}, 10
PROMPTS = {
    2: "幕僚長：{need}",
    3: "用 superpowers:brainstorming 發想「{title}」。需求：{need}。設計稿寫到 {case}/design.md",
    4: "照 dispatch-round 零節替「{title}」分大小、定風險等級，有 REVIEW.md 就跑 risk-paths",
    5: "用 product-design-harness 審「{title}」，結果寫到 {case}/product-gate.json 並用 check_review.py 驗",
    6: "用 grill-me 質詢「{title}」，紀錄寫到 {case}/",
    7: "照 dispatch-round 六節寫「{title}」的 implementation_plan.md 與 task.md（放 {case}/），定稿前跑 ac-trace，再派設計對抗輪",
    8: "派測試代理照核准的測試清單替「{title}」寫紅燈，確認紅的原因是功能不存在",
    9: "跑 test-lock lock，封條留在主線",
    10: "派實作代理把「{title}」轉綠，派工單首行 TESTS=locked",
    11: "照 dispatch-round 四節複驗「{title}」，先 test-lock unlock <封條>，裁決寫進 {case}/ledger.md",
    12: "派全新 context 的審查代理審「{title}」，重要發現先重現再派修",
    13: "對「{title}」的新畫面與文字跑 AI 感檢查",
    14: "對「{title}」跑 ux-blackbox-trial",
    15: "「{title}」複驗通過：commit，寫 {case}/walkthrough.md，跑 ac-trace --walkthrough",
}
SLUG = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_-]{1,48}$")


class Refused(Exception):
    pass


def projects() -> list[dict]:
    return [{**p, "path": str(Path(p["path"]).expanduser())} for p in json.loads(CONFIG.read_text(encoding="utf-8"))]


def load_state() -> dict:
    return json.loads(STATE.read_text(encoding="utf-8")) if STATE.exists() else {"cases": {}}


def save_state(state: dict) -> None:
    STATE.write_text(json.dumps(state, ensure_ascii=False, indent=2), encoding="utf-8")


def locked(repo: Path) -> bool:
    try:
        out = subprocess.run(["git", "-C", str(repo), "rev-parse", "--git-common-dir"], capture_output=True, text=True, timeout=5)
    except (OSError, subprocess.TimeoutExpired):
        return False
    if out.returncode != 0:
        return False
    git_dir = Path(out.stdout.strip())
    return ((git_dir if git_dir.is_absolute() else repo / git_dir) / "test-lock.json").exists()


def gate_verdict(case_dir: Path) -> str | None:
    # 導演留下書面決定（product-gate-decision.json）就照導演的，視同放行。
    if any(case_dir.rglob("product-gate-decision.json")):
        return "continue"
    for gate in case_dir.rglob("product-gate.json"):
        try:
            return json.loads(gate.read_text(encoding="utf-8")).get("combined_verdict")
        except (OSError, ValueError):
            return "unreadable"
    return None


def derived(case_dir: Path, repo: Path) -> set[int]:
    names = {p.name for p in case_dir.rglob("*") if p.is_file() and len(p.relative_to(case_dir).parts) <= 3}
    done = set()
    if "design.md" in names:
        done.add(3)
    if gate_verdict(case_dir) == "continue":
        done.add(5)
    if any(n.startswith("grill-") for n in names):
        done.add(6)
    if ("implementation_plan.md" in names and "task.md" in names) or "spec_001.md" in names:
        done.add(7)
    if locked(repo):
        done.add(9)
    if "ledger.md" in names:
        done.add(11)
    if "walkthrough.md" in names:
        done.add(15)
    return done


def card(project: dict, case_dir: Path, meta: dict) -> dict:
    verdict = gate_verdict(case_dir)
    size = meta.get("size", "big" if verdict else "mid")
    path = PATHS[size]
    marks = derived(case_dir, Path(project["path"])) | set(meta.get("manual", []))
    reached = max(marks, default=1)
    done = {s for s in path if s < reached} | (marks & set(path)) | {1}
    # 產品關卡不是 continue，就停在綠燈會議，後面有什麼檔都不算。
    cap = meta.get("cap") or (5 if verdict and verdict != "continue" and 5 in path else None)
    if cap:
        done = {s for s in done if s < cap}
    at = next((s for s in path if s not in done), path[-1])
    return {
        "id": f"{project['name']}|{case_dir.name}", "prod": project["name"],
        "title": meta.get("title") or re.sub(r"^\d{8}-", "", case_dir.name),
        "size": size, "at": at, "done": sorted(done), "entDone": sorted(set(meta.get("ent", [])) | {s for s in ENT_STEPS if s < at and not meta.get("entStrict")}),
        "need": meta.get("need", ""), "workspace": bool(TERMS.get(f"{project['name']}|{case_dir.name}")), "case": str(case_dir),
    }


def all_cards() -> list[dict]:
    state = load_state()
    cards = []
    for project in projects():
        spec = Path(project["path"]) / "ai" / "spec"
        if not spec.is_dir():
            continue
        for case_dir in sorted(p for p in spec.iterdir() if p.is_dir()):
            cards.append(card(project, case_dir, state["cases"].get(f"{project['name']}|{case_dir.name}", {})))
    return cards


def find(card_id: str) -> tuple[dict, dict]:
    found = next((c for c in all_cards() if c["id"] == card_id), None)
    if not found:
        raise Refused("找不到這個案子")
    project = next(p for p in projects() if p["name"] == found["prod"])
    return found, project


def clean(text: str, limit: int = 400) -> str:
    return re.sub(r"[\x00-\x1f\x7f]+", " ", str(text)).strip()[:limit]


def update(card_id: str, change) -> None:
    state = load_state()
    meta = dict(state["cases"].get(card_id, {}))
    save_state({**state, "cases": {**state["cases"], card_id: change(meta)}})


def new_case(body: dict) -> dict:
    project = next((p for p in projects() if p["name"] == body.get("project")), None)
    slug, size = str(body.get("slug", "")), body.get("size", "mid")
    if not project:
        raise Refused("沒有這個專案")
    if not SLUG.match(slug):
        raise Refused("資料夾名稱只能用英數、- 與 _，2 到 49 個字")
    if size not in PATHS:
        raise Refused("沒有這個製作規模")
    title, need = clean(body.get("title", ""), 60), clean(body.get("need", ""))
    if not title or not need:
        raise Refused("案名與一句話需求都要填")
    case_dir = Path(project["path"]) / "ai" / "spec" / f"{date.today():%Y%m%d}-{slug}"
    if case_dir.exists():
        raise Refused("這個案子資料夾已經存在")
    case_dir.mkdir(parents=True)
    (case_dir / "需求.md").write_text(f"# {title}\n\n{need}\n", encoding="utf-8")
    card_id = f"{project['name']}|{case_dir.name}"
    update(card_id, lambda m: {**m, "title": title, "need": need, "size": size, "entStrict": True})
    return {"id": card_id}


def session_of(body: dict) -> term.Session:
    session = TERMS.get(str(body.get("id", "")))
    if not session:
        raise Refused("這個案子還沒開終端機")
    return session


def open_terminal(body: dict) -> dict:
    found, project = find(body.get("id", ""))
    TERMS.open(found["id"], project["path"], TERM_CMD)
    return {"ok": True}


def send(body: dict) -> dict:
    found, _ = find(body.get("id", ""))
    step = found["at"]
    if step not in PROMPTS:
        raise Refused("這一步沒有要送進終端機的指令")
    text = PROMPTS[step].format(title=found["title"], need=found["need"] or found["title"], case=found["case"])
    session_of(body).write(text.encode("utf-8"))
    return {"sent": text}


def term_input(body: dict) -> dict:
    session_of(body).write(str(body.get("data", "")).encode("utf-8")[:65536])
    return {}


def term_resize(body: dict) -> dict:
    cols, rows = int(body.get("cols", 0)), int(body.get("rows", 0))
    if not (20 <= cols <= 400 and 5 <= rows <= 200):
        raise Refused("終端機大小不合理")
    session_of(body).resize(cols, rows)
    return {}


def term_close(body: dict) -> dict:
    TERMS.close(str(body.get("id", "")))
    return {}


def mark(body: dict) -> dict:
    found, _ = find(body.get("id", ""))
    step, kind = found["at"], body.get("kind", "step")
    if kind == "ent":
        update(found["id"], lambda m: {**m, "ent": sorted(set(m.get("ent", [])) | {step})})
        return {"ok": True}
    if step in FILE_STEPS:
        raise Refused(f"第 {step} 步要有 {FILE_STEPS[step]} 才算完成，不能手動標")
    update(found["id"], lambda m: {**{k: v for k, v in m.items() if k != "cap"}, "manual": sorted(set(m.get("manual", [])) | {step})})
    return {"ok": True}


def retake(body: dict) -> dict:
    found, _ = find(body.get("id", ""))
    target = RETAKE_TO if found["at"] in RETAKE_FROM else 3 if found["at"] == 5 else None
    if target is None:
        raise Refused("只有看樣片、挑穿幫、試映沒過才回頭重拍")
    update(found["id"], lambda m: {**m, "cap": target, "manual": [s for s in m.get("manual", []) if s < target]})
    return {"ok": True}


def set_size(body: dict) -> dict:
    found, _ = find(body.get("id", ""))
    if body.get("size") not in PATHS:
        raise Refused("沒有這個製作規模")
    update(found["id"], lambda m: {**m, "size": body["size"]})
    return {"ok": True}


ROUTES = {"/api/case": new_case, "/api/mark": mark, "/api/retake": retake, "/api/size": set_size}
TERM_ROUTES = {"/api/open": open_terminal, "/api/send": send, "/api/term/input": term_input, "/api/term/resize": term_resize, "/api/term/close": term_close}


class Handler(SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(ROOT), **kwargs)

    def reply(self, code: int, payload: dict) -> None:
        data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def trusted(self, token: str | None) -> bool:
        return self.headers.get("Host") in HOSTS and (token is None or hmac.compare_digest(token, term.TOKEN))

    def stream(self, query: dict) -> None:
        session = TERMS.get(query.get("id", [""])[0])
        if not session:
            return self.reply(404, {"error": "這個案子還沒開終端機"})
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        pos, alive = 0, True
        try:
            while alive:
                data, pos, alive = session.read_from(pos)
                self.wfile.write(b"data: " + base64.b64encode(data) + b"\n\n" if data else b": idle\n\n")
                self.wfile.flush()
            self.wfile.write(b"event: exit\ndata: 0\n\n")
        except (BrokenPipeError, ConnectionResetError):
            pass

    def do_GET(self):
        url = urlsplit(self.path)
        if url.path.startswith("/api/") and not self.trusted(None):
            return self.reply(403, {"error": "只接受本機看板的請求"})
        if url.path == "/api/term/stream":
            query = parse_qs(url.query)
            if not self.trusted(self.headers.get("X-Board-Token", "")):
                return self.reply(403, {"error": "權杖不對"})
            return self.stream(query)
        if self.path == "/api/state":
            return self.reply(200, {"cards": all_cards(), "projects": [p["name"] for p in projects()], "fileSteps": FILE_STEPS, "token": term.TOKEN})
        if url.path in ("/state.json", "/projects.json") or url.path.endswith(".py"):
            return self.reply(404, {"error": "not found"})
        return super().do_GET()

    def do_POST(self):
        local = (f"http://127.0.0.1:{PORT}", f"http://localhost:{PORT}")
        if self.headers.get("X-Board") != "1" or self.headers.get("Origin", local[0]) not in local or not self.trusted(None):
            return self.reply(403, {"error": "只接受看板自己送出的請求"})
        if self.path in TERM_ROUTES and not self.trusted(self.headers.get("X-Board-Token", "")):
            return self.reply(403, {"error": "權杖不對"})
        handler = ROUTES.get(self.path) or TERM_ROUTES.get(self.path)
        if not handler:
            return self.reply(404, {"error": "not found"})
        try:
            body = json.loads(self.rfile.read(int(self.headers.get("Content-Length", "0"))) or b"{}")
            self.reply(200, handler(body))
        except Refused as err:
            self.reply(409, {"error": str(err)})
        except (ValueError, OSError, subprocess.TimeoutExpired) as err:
            self.reply(500, {"error": f"{type(err).__name__}: {err}"})

    def log_message(self, fmt, *args):
        pass


if __name__ == "__main__":
    if not CONFIG.exists():
        sys.exit(f"找不到專案設定檔 {CONFIG}")
    print(f"片場進度板：http://127.0.0.1:{PORT}")
    ThreadingHTTPServer(("127.0.0.1", PORT), Handler).serve_forever()
