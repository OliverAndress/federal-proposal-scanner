"""30-second check that your API key works and the two API features we rely on behave as expected.
Costs well under one cent.   Usage:  python scripts/check_api.py
"""
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
os.environ["FPS_CACHE"] = "0"

from fps import config, llm  # noqa: E402

print(f"Model: {config.MODEL}")

# 1) Tool use (structured extraction)
# Sonnet 5.5 rejects forced tool use (tool_choice "tool"/"any" -> 400), so the app uses "auto" via llm.call_tool.
# max_tokens is generous because adaptive thinking counts toward it.
n = llm.call_tool(task="check", system="Call the report tool.", max_tokens=2000, messages=[{"role": "user", "content": "Report the number 42."}],
                  tool={"name": "report", "description": "Report a number", "input_schema": {"type": "object", "properties": {"n": {"type": "integer"}}, "required": ["n"]}})
print("Tool use:", "OK" if n.get("n") in (42, "42") else f"unexpected {n}")

# 2) Citations
r = llm.create(task="check", system="Answer using the document.", max_tokens=2000, messages=[{"role": "user", "content": [
    {"type": "document", "source": {"type": "text", "media_type": "text/plain", "data": "Platform availability was 99.95% in June. The team closed 312 tickets."},
     "title": "status.md", "citations": {"enabled": True}},
    {"type": "text", "text": "What was availability in June?"}]}])
cites = [c for b in r["content"] if b.get("type") == "text" for c in (b.get("citations") or [])]
print("Citations:", "OK" if cites and "99.95" in cites[0]["cited_text"] else f"no citations returned: {r['content']}")
print(f"Spent about ${llm.usage_summary()['cost_usd']:.4f}")
