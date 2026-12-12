import os
import json
import http.client


def chat(system, message, tools=None):
    model = os.getenv("AI_MODEL")
    if not model:
        return {}
    body = dict(model=model, stream=False, options={"temperature": 0},
                messages=[dict(role="system", content=system),
                          dict(role="user", content=message)])
    if tools:
        body["tools"] = tools
    client = http.client.HTTPConnection("127.0.0.1", 11434, timeout=60)
    try:
        client.request("POST", "/api/chat", json.dumps(body), {"Content-Type": "application/json"})
        response = json.loads(client.getresponse().read(1000000))
        result = response.get("message") if isinstance(response, dict) else None
        if not isinstance(result, dict):
            raise ValueError("Check AI_MODEL and tool support")
        return result
    except (OSError, ValueError, http.client.HTTPException) as error:
        print("Local model unavailable. Using offline mode.", error)
        return {}
    finally:
        client.close()
