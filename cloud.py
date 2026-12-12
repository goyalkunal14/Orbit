"""Single-worker Render entry point. No host hardware inspection."""
import base64
import json
import os
import secrets
from pathlib import Path

os.environ.pop("AI_MODEL", None)
import dashboard as ui

password = os.environ.get("DEMO_PASSWORD", "")
if len(password) < 16 or not password.isascii():
    raise RuntimeError("Set DEMO_PASSWORD to at least 16 ASCII characters")
auth = "Basic " + base64.b64encode(("orbit:" + password).encode()).decode()
ui.seed()
html = Path(__file__).with_name("index.html").read_text(encoding="utf8")
for old, new in [
    ("__NONCE__",ui.nonce), ("Hardware lab","Hardware demo"),
    ("LOCAL INSPECTION","SIMULATED HARDWARE"), ("System snapshot","Sample laptop"),
    ("Read-only · Current host","Illustrative data only"), ("this machine","this sample laptop"),
    ("your hardware","sample hardware"), ("Offline mode","Demo mode"),
    ("Checking hardware","Reading sample data")]:
    html = html.replace(old,new)
sample = dict(ram="16 GiB RAM installed, 7 GiB available.",
              upgrade="One of two slots is empty. Board maximum 64 GiB. Check per-slot limits before upgrading.",
              cpu="Intel Core i5-1240P, 12 cores and 16 threads.",
              gpu="Intel Iris Xe graphics.",storage="512 GB NVMe SSD.")


def application(env, start):
    def reply(status, body, mime="application/json", extra=None):
        start(status,[("Content-Type",mime+"; charset=utf-8"),("Cache-Control","no-store"),
                      ("X-Frame-Options","DENY"),("X-Content-Type-Options","nosniff")]+(extra or []))
        return [body.encode()]
    path = env["PATH_INFO"]
    if path == "/health":
        return reply("200 OK",'{"ok":true}')
    if not secrets.compare_digest(env.get("HTTP_AUTHORIZATION","").encode(),auth.encode()):
        return reply("401 Unauthorized","Login required","text/plain",
                     [("WWW-Authenticate",'Basic realm="Orbit"')])
    if path == "/" and env["REQUEST_METHOD"] == "GET":
        return reply("200 OK",html,"text/html")
    if path != "/api" or env["REQUEST_METHOD"] != "POST":
        return reply("404 Not Found","{}")
    if env.get("HTTP_X_SESSION") != ui.nonce or env.get("HTTP_ORIGIN") != "https://"+env.get("HTTP_HOST",""):
        return reply("403 Forbidden",'{"error":"Refresh the page and try again."}')
    try:
        size = int(env.get("CONTENT_LENGTH") or 0)
        if not 0 < size <= 8192:
            raise ValueError()
        d = json.loads(env["wsgi.input"].read(size))
        if d["op"] == "hardware":
            result = sample
        elif d["op"] == "ask":
            last = d.get("last")
            tools = ui.hardware.choose(d["question"][:1000],last if last in sample else None)
            result = dict(tools=tools,answer="Sample laptop — "+" ".join(sample[t] for t in tools)
                          if tools else "Ask about RAM, CPU, graphics, upgrades or storage.")
        else:
            if d["op"] == "register" and len(ui.keys) >= 30:
                raise ValueError("Demo agent limit reached")
            result = ui.action(d)
        return reply("200 OK",json.dumps(result))
    except Exception:
        return reply("400 Bad Request",'{"error":"Check the input, duplicate names or posts, and posting limits."}')
