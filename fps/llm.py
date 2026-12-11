"""Thin wrapper around the Claude Messages API.

* Replay cache: the exact same request is answered from .cache/ (saves credits, makes demos repeatable).
* Usage log: every call's tokens and cost go to .state/usage.jsonl, which feeds the cost panel and
  backs up the "~$0.60 per RFP" number in the pitch with measured data.
* FPS_LLM=fake swaps in an offline stub (fps/fake_llm.py) for UI work. It is NOT a real inference.
"""
from __future__ import annotations

import hashlib
import json
import threading
import time
from typing import Any

from . import config

_lock = threading.Lock()
_client = None


class LLMError(RuntimeError):
    pass


def _get_client():
    global _client
    if _client is None:
        try:
            import anthropic
        except ImportError as e:  # pragma: no cover
            raise LLMError("pip install anthropic") from e
        import os
        if not os.environ.get("ANTHROPIC_API_KEY"):
            raise LLMError("ANTHROPIC_API_KEY is not set. Copy .env.example to .env and add your key, "
                           "or run with FPS_LLM=fake for offline UI work.")
        _client = anthropic.Anthropic()
    return _client


def mode() -> str:
    return config.LLM_MODE


def _cache_key(payload: dict) -> str:
    blob = json.dumps(payload, sort_keys=True, ensure_ascii=False)
    return hashlib.sha256(blob.encode()).hexdigest()


def _log_usage(task: str, usage: dict, cached: bool, seconds: float, project_id: str | None) -> None:
    inp = int(usage.get("input_tokens") or 0) + int(usage.get("cache_read_input_tokens") or 0) \
        + int(usage.get("cache_creation_input_tokens") or 0)
    out = int(usage.get("output_tokens") or 0)
    cost = inp / 1e6 * config.PRICE_IN_PER_MTOK + out / 1e6 * config.PRICE_OUT_PER_MTOK
    rec = {"ts": time.time(), "task": task, "project_id": project_id, "model": config.MODEL,
           "input_tokens": inp, "output_tokens": out, "cost_usd": round(cost, 5),
           "replayed_from_cache": cached, "seconds": round(seconds, 2), "mode": mode()}
    config.STATE_DIR.mkdir(parents=True, exist_ok=True)
    with _lock, open(config.STATE_DIR / "usage.jsonl", "a") as f:
        f.write(json.dumps(rec) + "\n")


def create(*, task: str, system: str, messages: list[dict], max_tokens: int = 16000,
           tools: list[dict] | None = None, tool_choice: dict | None = None,
           project_id: str | None = None) -> dict:
    """Call Claude and return the response as a plain dict (same shape as the API JSON)."""
    payload: dict[str, Any] = {"model": config.MODEL, "system": system, "messages": messages,
                               "max_tokens": max_tokens}
    if tools:
        payload["tools"] = tools
    if tool_choice:
        payload["tool_choice"] = tool_choice

    if mode() == "fake":
        from . import fake_llm
        t0 = time.time()
        resp = fake_llm.respond(task, payload)
        _log_usage(task, resp.get("usage") or {}, False, time.time() - t0, project_id)
        return resp

    key = _cache_key({"task": task, **payload})
    cache_file = config.CACHE_DIR / "llm" / f"{key}.json"
    if config.USE_CACHE and cache_file.exists():
        resp = json.loads(cache_file.read_text())
        _log_usage(task, resp.get("usage") or {}, True, 0.0, project_id)
        return resp

    client = _get_client()
    t0 = time.time()
    last_err = None
    for attempt in range(3):
        try:
            msg = client.messages.create(**payload)
            resp = msg.model_dump(mode="json")
            break
        except Exception as e:  # retry transient errors
            last_err = e
            status = getattr(e, "status_code", None)
            if status and int(status) < 500 and int(status) != 429:
                raise LLMError(f"Claude API error: {e}") from e
            import anthropic
            if not isinstance(e, anthropic.APIError):  # a bug in the request we built; retrying won't help
                raise LLMError(f"Could not call Claude: {type(e).__name__}: {e}") from e
            time.sleep(2 * (attempt + 1))
    else:
        raise LLMError(f"Claude API failed after retries: {last_err}")

    _log_usage(task, resp.get("usage") or {}, False, time.time() - t0, project_id)
    # Never cache or use a cut-off or declined answer: a truncated tool call or half a draft would be
    # replayed forever and could slip through as if it were complete.
    stop = resp.get("stop_reason")
    if stop in ("max_tokens", "model_context_window_exceeded"):
        raise LLMError(f"The model's answer was cut off ({stop}, max_tokens={max_tokens}). Try again or raise max_tokens.")
    if stop == "refusal":
        raise LLMError("The model declined this request (stop_reason=refusal).")
    if config.USE_CACHE:
        cache_file.parent.mkdir(parents=True, exist_ok=True)
        cache_file.write_text(json.dumps(resp))
    return resp


def clean_blocks(blocks: list[dict]) -> list[dict]:
    """Assistant content to send back: only fields the API accepts (the SDK dump adds null fields
    like 'caller' and 'citations'). Thinking blocks are passed back unmodified, as the API requires."""
    out = []
    for b in blocks or []:
        t = b.get("type")
        if t == "text" and b.get("text"):
            out.append({"type": "text", "text": b["text"]})
        elif t == "tool_use":
            out.append({"type": "tool_use", "id": b["id"], "name": b["name"], "input": b.get("input") or {}})
        elif t in ("thinking", "redacted_thinking"):
            out.append({k: v for k, v in b.items() if v is not None})
    return out


def call_tool(*, task: str, system: str, messages: list[dict], tool: dict, max_tokens: int = 16000,
              project_id: str | None = None) -> dict:
    """Get the input of one call to `tool`.

    Claude Sonnet 5.5 rejects forced tool use (tool_choice "tool"/"any" return a 400), so the tool is
    offered with tool_choice auto and, if the model answers in prose instead, it is asked once more."""
    name = tool["name"]
    msgs = list(messages)
    for attempt in range(2):
        resp = create(task=task, system=system, messages=msgs, tools=[tool], tool_choice={"type": "auto"},
                      max_tokens=max_tokens, project_id=project_id)
        for block in resp.get("content") or []:
            if block.get("type") == "tool_use" and block.get("name") == name and isinstance(block.get("input"), dict) \
                    and block["input"]:
                return block["input"]
        prev = clean_blocks(resp.get("content") or [])
        results = [{"type": "tool_result", "tool_use_id": b["id"], "is_error": True,
                    "content": f"Empty or invalid input. Call {name} again with every required field."}
                   for b in prev if b["type"] == "tool_use"]
        if prev:
            msgs.append({"role": "assistant", "content": prev})
        msgs.append({"role": "user", "content": results + [{"type": "text", "text":
                     f"Do not answer in text. Call the {name} tool now with the complete result."}]})
    raise LLMError(f"model did not call {name}")


def tool_input(resp: dict, tool_name: str) -> dict:
    for block in resp.get("content", []):
        if block.get("type") == "tool_use" and block.get("name") == tool_name:
            return block.get("input") or {}
    raise LLMError(f"model did not call {tool_name}")


def text_of(resp: dict) -> str:
    return "".join(b.get("text") or "" for b in resp.get("content") or [] if b.get("type") == "text")


def usage_summary(project_id: str | None = None) -> dict:
    p = config.STATE_DIR / "usage.jsonl"
    rows = []
    if p.exists():
        for line in p.read_text().splitlines():
            try:
                r = json.loads(line)
            except json.JSONDecodeError:
                continue
            if project_id is None or r.get("project_id") == project_id:
                rows.append(r)
    live = [r for r in rows if not r.get("replayed_from_cache")]
    tot_in = sum(r["input_tokens"] for r in rows)
    tot_out = sum(r["output_tokens"] for r in rows)
    by_task: dict[str, dict] = {}
    for r in rows:
        t = by_task.setdefault(r["task"], {"calls": 0, "input_tokens": 0, "output_tokens": 0, "cost_usd": 0.0})
        t["calls"] += 1
        t["input_tokens"] += r["input_tokens"]
        t["output_tokens"] += r["output_tokens"]
        t["cost_usd"] = round(t["cost_usd"] + r["cost_usd"], 5)
    return {"model": config.MODEL, "mode": mode(), "calls": len(rows), "live_calls": len(live),
            "input_tokens": tot_in, "output_tokens": tot_out,
            "cost_usd": round(sum(r["cost_usd"] for r in rows), 4), "by_task": by_task}
