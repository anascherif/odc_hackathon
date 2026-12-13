"""Bedrock relay for the agent, run on an EC2 workspace (its role may call Bedrock; laptops may not).

    python agent_relay.py            # listens on 127.0.0.1:8765 only
    ssh -N -L 8765:127.0.0.1:8765 odc-hackathon-big     # on the laptop
    NV_BEDROCK_RELAY=http://127.0.0.1:8765 uvicorn backend.main:app ...

It forwards one Converse call at a time and nothing else: the agent loop, its tools and the data stay
on the machine that runs the backend. What goes through is what the agent sends to Bedrock anyway:
the question and tool results (aggregates and customer references, never msisdn or complaint text).
"""
import json
import os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import boto3

ALLOWED = {"modelId", "system", "messages", "toolConfig", "inferenceConfig"}
client = boto3.client("bedrock-runtime", region_name=os.environ.get("AWS_REGION", "eu-north-1"))


class Relay(BaseHTTPRequestHandler):
    def do_POST(self):
        if self.path != "/converse":
            self.send_error(404)
            return
        body = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))) or b"{}")
        try:
            out = client.converse(**{k: v for k, v in body.items() if k in ALLOWED})
            code, payload = 200, {"output": out["output"], "stopReason": out.get("stopReason")}
        except Exception as exc:  # report the Bedrock error to the caller, keep serving
            code, payload = 502, {"error": f"{type(exc).__name__}: {exc}"}
        data = json.dumps(payload, default=str).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def log_message(self, fmt, *args):  # one line per call, no payloads
        print(self.address_string(), fmt % args, flush=True)


if __name__ == "__main__":
    ThreadingHTTPServer(("127.0.0.1", int(os.environ.get("RELAY_PORT", 8765))), Relay).serve_forever()
