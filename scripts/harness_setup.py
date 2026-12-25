#!/usr/bin/env python3
"""Ex13 setup: team 'harness-lab' + one virtual key per harness. Keys go to a 0600 env file, never to stdout.
Idempotent: reuses the team and any key alias already in the file. Then smoke-tests each harness alias once."""
import json, os, re, time, urllib.request, urllib.error

GW = "http://localhost:4000"
ENVF = "/opt/media/stacks/ai-lab/.env.litellm"
OUT = os.path.expanduser("~/.hermes/secrets/harness-keys.env")
MASTER = next(re.sub(r"^LITELLM_MASTER_KEY=", "", l.strip()).strip('"\'') for l in open(ENVF) if l.startswith("LITELLM_MASTER_KEY="))
MODELS = ["harness-gemma", "harness-qwen", "harness-gptoss", "claude-haiku-5"]   # haiku = cloud control, tiny budget
HARNESSES = ["openwebui", "cherry", "jan", "anythingllm", "goose", "claudecode"]


def call(method, path, body=None, key=MASTER, timeout=60):
    req = urllib.request.Request(GW + path, method=method, data=json.dumps(body).encode() if body is not None else None,
                                 headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.status, json.loads(r.read() or b"null"), dict(r.headers)
    except urllib.error.HTTPError as e:
        return e.code, (e.read()[:300].decode(errors="replace")), {}


teams = call("GET", "/team/list")[1]
team = next((t for t in teams if t.get("team_alias") == "harness-lab"), None)
if not team:
    s, team, _ = call("POST", "/team/new", {"team_alias": "harness-lab", "models": MODELS, "max_budget": 3.0,
                                             "budget_duration": "30d", "rpm_limit": 120,
                                             "metadata": {"owner": "gianna", "purpose": "Ex13 harness bake-off"}})
    print("team created:", s)
else:
    call("POST", "/team/update", {"team_id": team["team_id"], "models": MODELS})
    print("team exists")
tid = team["team_id"]
print("team_id", tid)

have = {}
if os.path.exists(OUT):
    for l in open(OUT):
        m = re.match(r"HX_(\w+)=(.+)", l.strip())
        if m:
            have[m.group(1).lower()] = m.group(2)
for h in HARNESSES:
    if h in have:
        continue
    s, k, _ = call("POST", "/key/generate", {"team_id": tid, "key_alias": f"hx-{h}", "models": MODELS,
                                             "metadata": {"harness": h, "exercise": "13"}})   # key "tags" = Enterprise-only (403)
    if s != 200:
        raise SystemExit(f"key {h} failed: {s} {k}")
    have[h] = k["key"]
os.makedirs(os.path.dirname(OUT), exist_ok=True)
fd = os.open(OUT + ".tmp", os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
with os.fdopen(fd, "w") as f:
    f.write("# Ex13 harness keys (team harness-lab). One per harness so Langfuse/spend logs separate them.\n")
    f.write("HX_GATEWAY=http://192.168.1.242:4000\n")
    for h in HARNESSES:
        f.write(f"HX_{h.upper()}={have[h]}\n")
os.replace(OUT + ".tmp", OUT)
print("keys file:", OUT, "(0600)", "aliases:", ", ".join(f"hx-{h}" for h in HARNESSES))

# verify each key's team, then one smoke call per alias with the goose key
for h in HARNESSES:
    s, info, _ = call("GET", f"/key/info?key={have[h]}")
    i = info.get("info", {}) if isinstance(info, dict) else {}
    assert i.get("team_id") == tid, (h, i.get("team_id"))
print("all keys on team harness-lab: ok")
for m in ["harness-gemma", "harness-qwen", "harness-gptoss"]:
    t = time.time()
    s, r, hd = call("POST", "/v1/chat/completions", {"model": m, "max_tokens": 400,
                    "messages": [{"role": "user", "content": "Reply with exactly: HARNESS-OK"}]}, key=have["goose"], timeout=330)
    txt = (r["choices"][0]["message"].get("content") or "").strip()[:40] if s == 200 else str(r)[:160]
    print(f"{m}: {s} {time.time() - t:.1f}s base={hd.get('x-litellm-model-api-base', '?')} -> {txt!r}")
