#!/usr/bin/env python3
"""Probe: does the gateway's Anthropic-format /v1/messages route work with a local model + a tool (what Claude Code sends)?
Reads the hx-claudecode key from the 0600 keys file; prints no key."""
import json, os, re, sys, time, urllib.request, urllib.error
K = dict(re.findall(r"^(HX_\w+)=(.+)$", open(os.path.expanduser("~/.hermes/secrets/harness-keys.env")).read(), re.M))
model = sys.argv[1] if len(sys.argv) > 1 else "harness-qwen"
body = {"model": model, "max_tokens": 400,
        "tools": [{"name": "list_files", "description": "List files in a folder", "input_schema": {
            "type": "object", "properties": {"path": {"type": "string"}}, "required": ["path"]}}],
        "messages": [{"role": "user", "content": "What files are in /tmp/demo? Use the tool."}]}
req = urllib.request.Request("http://localhost:4000/v1/messages", data=json.dumps(body).encode(), method="POST",
                             headers={"x-api-key": K["HX_CLAUDECODE"], "anthropic-version": "2023-06-01", "content-type": "application/json"})
t = time.time()
try:
    r = json.loads(urllib.request.urlopen(req, timeout=300).read())
    print(model, f"{time.time() - t:.1f}s stop_reason={r.get('stop_reason')}",
          [(b["type"], b.get("name"), b.get("input")) if b["type"] == "tool_use" else (b["type"], (b.get("text") or "")[:80]) for b in r["content"]],
          "usage", r.get("usage"))
except urllib.error.HTTPError as e:
    print(model, e.code, e.read()[:300])
