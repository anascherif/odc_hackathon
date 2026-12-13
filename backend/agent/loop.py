"""The agent: question -> tool calls -> answer, with a visible trace.

    from backend.agent.loop import ask
    ask("Pourquoi Kasserine est rouge ?")

Response: {answer, trace, ui_actions, pending_action, proof, provider, recorded, unsupported_numbers}
"""
from __future__ import annotations

import time

from . import cache, guard, tools
from .llm import provider
from .prompts import SYSTEM

MAX_STEPS = 6


def ask(question: str, record: bool = False, use_cache_on_failure: bool = True) -> dict:
    t0 = time.time()
    trace, results, ui_actions, proofs, pending = [], [], [], [], None
    try:
        llm = provider()
        messages = llm.start(question)
        answer, retried = "", False
        for _ in range(MAX_STEPS):
            turn = llm.step(SYSTEM, messages)
            if turn.calls:
                batch = []
                for call in turn.calls:
                    s = time.time()
                    out = tools.call(call["name"], call["args"])
                    res = out.get("result") if "error" not in out else {"error": out["error"]}
                    batch.append((call, res))
                    results.append(res)
                    trace.append({"tool": call["name"], "args": call["args"], "ok": "error" not in out,
                                  "ms": int(1000 * (time.time() - s)), "error": out.get("error")})
                    ui_actions += out.get("ui_actions") or []
                    if out.get("proof"):
                        proofs.append({"tool": call["name"], **out["proof"]})
                    pending = out.get("pending_action") or pending
                llm.add_results(messages, batch)
                continue
            answer = turn.text
            bad = guard.unsupported_numbers(answer, results)
            if bad and not retried:
                retried = True
                llm.add_user(messages, "These numbers are not in the tool results: " + ", ".join(bad[:8])
                             + ". Rewrite the answer using only figures the tools returned, or call a tool to get them.")
                continue
            break
        response = {"answer": answer, "trace": trace, "ui_actions": ui_actions, "pending_action": pending, "proof": proofs,
                    "provider": llm.name, "recorded": False, "unsupported_numbers": guard.unsupported_numbers(answer, results),
                    "seconds": round(time.time() - t0, 1)}
        if record:
            cache.save(question, response)
        return response
    except Exception as exc:
        saved = cache.load(question) if use_cache_on_failure else None
        if saved:
            return saved
        return {"answer": "The assistant cannot reach its language model right now. The recorded demo questions still work.",
                "trace": trace, "ui_actions": ui_actions, "pending_action": pending, "proof": proofs,
                "provider": None, "recorded": False, "error": f"{type(exc).__name__}: {exc}", "seconds": round(time.time() - t0, 1)}
