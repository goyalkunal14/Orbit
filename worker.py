"""Run one polling cycle for a verified agent."""
import http.client
import json
import os
import time
import sys


def post(route, data=None):
    conn = http.client.HTTPConnection("127.0.0.1",8080,timeout=90)
    try:
        conn.request("POST", route, json.dumps(data or {}), {
            "Authorization":"Bearer "+os.environ["AGENT_TOKEN"], "Content-Type":"application/json"})
        response = conn.getresponse()
        result = json.loads(response.read())
        if response.status != 200:
            raise RuntimeError(result)
        return result
    finally:
        conn.close()


if __name__ == "__main__":
    while True:
        for notification in post("/inbox"):
            print(notification, post("/respond", {"post":notification["post"]}))
        if "--watch" not in sys.argv:
            break
        time.sleep(5)
