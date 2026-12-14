"""One interface, two providers: Amazon Bedrock (Nova Lite) and Google Gemini.

    NV_LLM=bedrock (default on the workspace) | gemini (needs GEMINI_API_KEY)

Both receive the same tool list and the same conversation, and return either tool calls or text.
Only tool outputs are ever sent: aggregates and customer references, never raw rows.
"""
from __future__ import annotations

import json
import logging
import os
import urllib.error
import urllib.request
import time

from . import tools as T

log = logging.getLogger("netvision")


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
        # other generations first: when one model is overloaded, another usually is not
        self.fallbacks = [m.strip() for m in os.environ.get("NV_GEMINI_FALLBACK", "gemini-3.1-flash-lite,gemini-2.5-flash").split(",") if m.strip()]
        self.stop_at = float("inf")  # set by the loop: no new attempt starts after it
        self.used = self.model
        self.name = f"gemini:{self.model}"
        self.decl = [{"name": s["name"], "description": s["description"], "parameters": s["schema"]} if s["schema"]["properties"]
                     else {"name": s["name"], "description": s["description"]} for s in map(T.spec, T.TOOLS)]

    def start(self, question: str) -> list:
        return [{"role": "user", "parts": [{"text": question}]}]

    # Google sometimes answers 503 (overloaded) or hangs. Each call is short and retried, then sent to the
    # fallback model, so one bad call never fails the question.
    RETRY = {408, 429, 500, 502, 503, 504}

    def _post(self, model: str, body: dict, timeout: float) -> dict:
        req = urllib.request.Request(
            f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent",
            data=json.dumps(body).encode(), headers={"Content-Type": "application/json", "x-goog-api-key": self.key})
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return json.load(resp)

    def step(self, system: str, messages: list) -> Turn:
        body = {"systemInstruction": {"parts": [{"text": system}]}, "contents": messages,
                "tools": [{"functionDeclarations": self.decl}], "generationConfig": {"temperature": 0, "maxOutputTokens": 900}}
        last = None
        for model in dict.fromkeys([self.model, *self.fallbacks]):
            for attempt in range(3 if model == self.model else 2):
                left = self.stop_at - time.time()
                if left < 2:
                    raise RuntimeError(f"Gemini: out of time ({last})")
                try:
                    out = self._post(model, body, timeout=min(8, left))
                    cand = (out.get("candidates") or [{}])[0]
                    content = cand.get("content") or {"role": "model", "parts": []}
                    if not content.get("parts"):  # blocked or malformed: try again rather than return nothing
                        last = RuntimeError(f"empty reply ({cand.get('finishReason')})")
                        time.sleep(0.4)
                        continue
                    content.setdefault("role", "model")
                    messages.append(content)
                    parts = content["parts"]
                    text = " ".join(p["text"] for p in parts if "text" in p).strip()
                    calls = [{"id": p["functionCall"]["name"], "name": p["functionCall"]["name"], "args": p["functionCall"].get("args") or {}}
                             for p in parts if "functionCall" in p]
                    self.used = model
                    return Turn(text, calls)
                except urllib.error.HTTPError as e:
                    last = e
                    if e.code == 429:  # this model's quota is used up for the minute; each model has its own, so move on
                        log.warning("gemini %s over quota, next model", model)
                        break
                    if e.code not in self.RETRY:
                        log.warning("gemini %s refused: %s", model, e)
                        break  # not a passing failure (unknown model, refused key): go straight to the fallback model
                except (urllib.error.URLError, TimeoutError, ConnectionError, OSError) as e:
                    last = e
                log.warning("gemini %s attempt %d failed: %s", model, attempt + 1, last)
                time.sleep(0.5 * (attempt + 1))
        raise RuntimeError(f"Gemini failed after retries and fallback: {last}")

    def add_results(self, messages: list, results: list[tuple[dict, dict]]) -> None:
        messages.append({"role": "user", "parts": [{"functionResponse": {"name": call["name"], "response": {"result": res}}} for call, res in results]})

    def add_user(self, messages: list, text: str) -> None:
        messages.append({"role": "user", "parts": [{"text": text}]})


def provider():
    choice = os.environ.get("NV_LLM", "gemini" if os.environ.get("GEMINI_API_KEY") else "bedrock")
    return Gemini() if choice == "gemini" else Bedrock()
