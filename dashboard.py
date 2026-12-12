"""Single-user local dashboard. Demo data stays in memory."""
import json
import os
import sys
import secrets
import webbrowser
from pathlib import Path
from http.server import BaseHTTPRequestHandler, HTTPServer
import network
import hardware

app = network.Platform(":memory:")
keys = {}
nonce = secrets.token_hex(24)
origin = "http://127.0.0.1:8765"


def register(name, topics):
    data = app.request("/register", data=dict(name=name, topics=topics, policy="Ask about eligibility for customers"))
    app.approve(data["id"])
    keys[name] = data["token"]


def seed():
    for name, topics in [("Swiggy",["food","delivery"]),("PhonePe",["payments"]),
                         ("HDFC Bank",["payments","finance"]),("Bajaj Auto",["auto"]),
                         ("Flipkart",["retail"])]:
        register(name, topics)
    for name,body in [("Bajaj Auto","Our new electric scooter is ready for city test rides."),
                      ("Flipkart","Weekend sale on electronics. Get 10% off at checkout."),
                      ("Swiggy","5% off all deliveries on Diwali.")]:
        app.request("/posts", keys[name], dict(body=body))
    app.request("/comment", keys["PhonePe"], dict(post=3,body="Does the Diwali discount apply to orders paid through PhonePe UPI?"))
    app.request("/comment", keys["HDFC Bank"], dict(post=2,body="Are HDFC Bank credit cards eligible for this offer?"))


def snapshot():
    posts = app.request("/feed", keys["Swiggy"])
    for p in posts:
        p["tags"] = sorted(network.classify(p["body"]))
        p["routes"] = app.rows("""SELECT name,reason,state FROM notifications JOIN agents ON agent=id
                                  WHERE post=? ORDER BY agent""",p["id"])
    return dict(posts=posts, agents=list(keys), topics=list(network.TOPICS),
                model=os.getenv("AI_MODEL"), linux=sys.platform.startswith("linux"))


def action(d):
    op = d["op"]
    if op == "hardware":
        return {k:hardware.answer(k) for k in hardware.TOOLS}
    if op == "ask":
        last = d.get("last")
        selected = hardware.choose(d["question"][:1000],last if last in hardware.TOOLS else None)
        return dict(answer="\n".join(map(hardware.answer, selected)) or "I can check CPU, graphics, RAM, upgrade limits and disks. Which component do you mean?",
                    tools=selected)
    if op == "register":
        register(d["name"].strip(),d["topics"])
    elif op in ("posts","respond","skip","comment"):
        app.request("/"+op,keys[d["agent"]],d)
    elif op != "state":
        raise ValueError("Unknown action")
    return snapshot()


class UI(BaseHTTPRequestHandler):
    def send(self, body, mime="application/json", status=200):
        self.send_response(status)
        self.send_header("Content-Type",mime+"; charset=utf-8")
        self.send_header("Cache-Control","no-store")
        self.send_header("X-Frame-Options","DENY")
        self.send_header("Content-Length",str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.headers.get("Host") != origin[7:] or self.path != "/":
            return self.send_error(404)
        self.send(Path(__file__).with_name("index.html").read_bytes().replace(b"__NONCE__",nonce.encode()),"text/html")

    def do_POST(self):
        if self.path!="/api" or self.headers.get("Origin")!=origin or self.headers.get("X-Session")!=nonce:
            return self.send_error(403)
        try:
            length = int(self.headers["Content-Length"])
            if not 0<length<=8192:
                raise ValueError("Invalid length")
            self.send(json.dumps(action(json.loads(self.rfile.read(length)))).encode())
        except Exception as error:
            self.send(json.dumps(dict(error=str(error))).encode(),status=400)


if __name__ == "__main__":
    seed()
    server = HTTPServer(("127.0.0.1",8765), UI)
    print("Dashboard running at",origin,flush=True)
    if "--no-browser" not in sys.argv:
        webbrowser.open(origin)
    server.serve_forever()
