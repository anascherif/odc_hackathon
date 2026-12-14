"""The agent: question -> tool calls -> answer, with a visible trace.

    from backend.agent.loop import ask
    ask("Pourquoi Kasserine est rouge ?")

Response: {answer, trace, ui_actions, pending_action, proof, provider, recorded, unsupported_numbers}
"""
from __future__ import annotations

import logging
import os
import time

from . import cache, guard, tools
from .llm import provider
from .prompts import SYSTEM

MAX_STEPS = 6
DEADLINE_S = 45  # a question never waits longer; past it, the tools' own sentences answer
log = logging.getLogger("netvision")


def ask(question: str, record: bool = False, use_cache_on_failure: bool = True) -> dict:
    t0 = time.time()
    trace, results, ui_actions, proofs, pending, says = [], [], [], [], None, []
    try:
        llm = provider()
        if hasattr(llm, "stop_at"):
            llm.stop_at = t0 + DEADLINE_S
        messages = llm.start(question)
        answer, retried = "", False
        for _ in range(MAX_STEPS):
            if time.time() - t0 > DEADLINE_S:
                break
            turn = llm.step(SYSTEM, messages)
            if turn.calls:
                batch = []
                for call in turn.calls:
                    s = time.time()
                    call["args"], dropped = guard.ground_args(question, call["args"])
                    call["args"], added = guard.complete_args(question, call["name"], call["args"])
                    out = tools.call(call["name"], call["args"])
                    res = out.get("result") if "error" not in out else {"error": out["error"]}
                    batch.append((call, res))
                    results.append(res)
                    trace.append({"tool": call["name"], "args": call["args"], "dropped_args_not_in_question": dropped or None, "added_args_from_question": added or None, "ok": "error" not in out,
                                  "ms": int(1000 * (time.time() - s)), "error": out.get("error")})
                    ui_actions += out.get("ui_actions") or []
                    if out.get("proof"):
                        proofs.append({"tool": call["name"], **out["proof"]})
                    pending = out.get("pending_action") or pending
                    if out.get("say") and out["say"] not in says:
                        says.append(out["say"])
                llm.add_results(messages, batch)
                continue
            answer = turn.text
            blocked = (not answer) or "blocked by our content filters" in answer
            bad = [] if blocked else guard.unsupported_numbers(answer, results + says)
            if (blocked or bad) and not retried:
                retried = True
                llm.add_user(messages, ("Your last message was empty. " if blocked else "These numbers are not in the tool results: " + ", ".join(bad[:8]) + ". ")
                             + "Call the right tool if you have not, then answer in English using only figures the tools returned.")
                continue
            break
        # safety net: if the model still gives nothing usable, answer with the sentences the tools wrote themselves
        fallback = False
        # an approval request is always worded by the tool itself, so the preview on screen and the sentence cannot differ
        style = os.environ.get("NV_AGENT_STYLE", "template")
        distinct_tools = {t["tool"] for t in trace}
        if pending and says:
            answer, fallback = says[-1], True
        elif style == "template" and says:
            # default: the last tool's own sentence is the answer, the model only chose the tools and their arguments.
            # Set NV_AGENT_STYLE=model to let a stronger model write the answer (still checked by the number guard).
            answer, fallback = says[-1], True
        elif says and ((not answer) or "blocked by our content filters" in answer or guard.unsupported_numbers(answer, results + says)):
            answer, fallback = " ".join(says), True
        if not answer:
            raise RuntimeError("no answer from the model and no tool sentence")
        response = {"answer": answer, "trace": trace, "ui_actions": ui_actions, "pending_action": pending, "proof": proofs,
                    "provider": f"gemini:{llm.used}" if getattr(llm, "used", None) else llm.name, "recorded": False, "written_by": "tool templates" if fallback else "language model",
                    "unsupported_numbers": guard.unsupported_numbers(answer, results + says),
                    "seconds": round(time.time() - t0, 1)}
        if record:
            cache.save(question, response)
        return response
    except Exception:
        # provider messages can name the AWS account and server paths: log them, never return them
        log.exception("agent failed")
        if says:  # the tools already answered: give their sentences rather than an error
            return {"answer": " ".join(says), "trace": trace, "ui_actions": ui_actions, "pending_action": pending, "proof": proofs,
                    "provider": "tool templates", "recorded": False, "written_by": "tool templates",
                    "unsupported_numbers": [], "seconds": round(time.time() - t0, 1)}
        saved = cache.load(question) if use_cache_on_failure else None
        if saved:
            return saved
        return {"answer": "The assistant cannot reach its language model right now. The recorded demo questions still work.",
                "trace": trace, "ui_actions": ui_actions, "pending_action": pending, "proof": proofs,
                "provider": None, "recorded": False, "error": "the assistant failed; details are in the server log", "seconds": round(time.time() - t0, 1)}
