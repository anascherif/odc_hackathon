"""One interface, two providers: Amazon Bedrock (Nova Lite) and Google Gemini.

    NV_LLM=bedrock (default on the workspace) | gemini (needs GEMINI_API_KEY)

Both receive the same tool list and the same conversation, and return either tool calls or text.
Only tool outputs are ever sent: aggregates and customer references, never raw rows.
"""
from __future__ import annotations

import json
import os
import urllib.error
import urllib.request

from . import tools as T


import re

_THINK = re.compile(r"<thinking>.*?</thinking>", re.S)


class Turn:
    def __init__(self, text: str = "", calls: list[dict] | None = None, raw=None):
        # some models write their reasoning between <thinking> tags: it is not part of the answer
        self.text, self.calls, self.raw = _THINK.sub("", text).strip(), calls or [], raw


# ---------------------------------------------------------------- Bedrock
class _Relay:
    """Same converse() call, sent to scripts/agent_relay.py on a workspace whose role may call Bedrock."""

    def __init__(self, url: str):
        self.url = url.rstrip("/") + "/converse"

    def converse(self, **kw):
        req = urllib.request.Request(self.url, data=json.dumps(kw).encode(), headers={"Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=60) as r:
                return json.loads(r.read())
        except urllib.error.HTTPError as e:
            raise RuntimeError(json.loads(e.read() or b"{}").get("error", str(e))) from None



class Bedrock:
    name = "bedrock:amazon.nova-lite-v1:0"

    def __init__(self):
        relay = os.environ.get("NV_BEDROCK_RELAY")  # e.g. http://127.0.0.1:8765 through an SSH tunnel to a workspace
        if relay:
            self.client = _Relay(relay)
        else:
            import boto3
            self.client = boto3.client("bedrock-runtime", region_name=os.environ.get("AWS_REGION", "eu-north-1"))
        self.model = os.environ.get("NV_BEDROCK_MODEL", "amazon.nova-lite-v1:0")
        self.tool_config = {"tools": [{"toolSpec": {"name": s["name"], "description": s["description"], "inputSchema": {"json": s["schema"]}}}
                                      for s in map(T.spec, T.TOOLS)]}

    def start(self, question: str) -> list:
        return [{"role": "user", "content": [{"text": question}]}]

    def step(self, system: str, messages: list) -> Turn:
        r = self.client.converse(modelId=self.model, system=[{"text": system}], messages=messages, toolConfig=self.tool_config,
                                 inferenceConfig={"maxTokens": 900, "temperature": 0})
        msg = r["output"]["message"]
        messages.append(msg)
        text = " ".join(b["text"] for b in msg["content"] if "text" in b).strip()
        calls = [{"id": b["toolUse"]["toolUseId"], "name": b["toolUse"]["name"], "args": b["toolUse"].get("input") or {}}
                 for b in msg["content"] if "toolUse" in b]
        return Turn(text, calls)

    def add_results(self, messages: list, results: list[tuple[dict, dict]]) -> None:
        messages.append({"role": "user", "content": [
            {"toolResult": {"toolUseId": call["id"], "content": [{"json": {"result": res}}]}} for call, res in results]})

    def add_user(self, messages: list, text: str) -> None:
        messages.append({"role": "user", "content": [{"text": text}]})


# ---------------------------------------------------------------- Gemini
class Gemini:
    """REST calls, no SDK. Not exercised on the workspace yet: it needs GEMINI_API_KEY."""

    def __init__(self):
        self.key = os.environ["GEMINI_API_KEY"]
        self.model = os.environ.get("NV_GEMINI_MODEL", "gemini-3.5-flash-lite")
        self.name = f"gemini:{self.model}"
        self.decl = [{"name": s["name"], "description": s["description"], "parameters": s["schema"]} if s["schema"]["properties"]
                     else {"name": s["name"], "description": s["description"]} for s in map(T.spec, T.TOOLS)]

    def start(self, question: str) -> list:
        return [{"role": "user", "parts": [{"text": question}]}]

    def step(self, system: str, messages: list) -> Turn:
        body = {"systemInstruction": {"parts": [{"text": system}]}, "contents": messages,
                "tools": [{"functionDeclarations": self.decl}], "generationConfig": {"temperature": 0, "maxOutputTokens": 900}}
        req = urllib.request.Request(
            f"https://generativelanguage.googleapis.com/v1beta/models/{self.model}:generateContent",
            data=json.dumps(body).encode(), headers={"Content-Type": "application/json", "x-goog-api-key": self.key})
        with urllib.request.urlopen(req, timeout=40) as resp:
            out = json.load(resp)
        content = out["candidates"][0]["content"]
        messages.append(content)
        parts = content.get("parts", [])
        text = " ".join(p["text"] for p in parts if "text" in p).strip()
        calls = [{"id": p["functionCall"]["name"], "name": p["functionCall"]["name"], "args": p["functionCall"].get("args") or {}}
                 for p in parts if "functionCall" in p]
        return Turn(text, calls)

    def add_results(self, messages: list, results: list[tuple[dict, dict]]) -> None:
        messages.append({"role": "user", "parts": [{"functionResponse": {"name": call["name"], "response": {"result": res}}} for call, res in results]})

    def add_user(self, messages: list, text: str) -> None:
        messages.append({"role": "user", "parts": [{"text": text}]})


def provider():
    choice = os.environ.get("NV_LLM", "gemini" if os.environ.get("GEMINI_API_KEY") else "bedrock")
    return Gemini() if choice == "gemini" else Bedrock()
