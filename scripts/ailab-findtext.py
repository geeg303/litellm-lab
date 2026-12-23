#!/usr/bin/env python3
"""ailab-findtext TEXT: is this text stored anywhere in the lab's logs?

Checks the two places the gateway keeps prompt text:
  1. LiteLLM spend logs (Postgres table "LiteLLM_SpendLogs": messages / request / response columns)
  2. Langfuse traces (input / output of recent observations)
Prints only counts and short snippets around TEXT. Never prints keys.
Usage: ailab-findtext CANARY-1234   (use made-up marker text only)
"""
import base64, json, subprocess, sys, urllib.request

if len(sys.argv) != 2 or len(sys.argv[1]) < 6:
    sys.exit("usage: ailab-findtext TEXT   (at least 6 characters, e.g. CANARY-1234)")
needle = sys.argv[1]
D = "/opt/media/stacks/ai-lab"
env = {}
for f in (".env.litellm",):
    for line in open(f"{D}/{f}"):
        if "=" in line and not line.startswith("#"):
            k, v = line.rstrip("\n").split("=", 1)
            env[k] = v

# 1. LiteLLM spend logs in Postgres
safe = needle.replace("'", "''")
sql = ('select count(*), '
       f"sum(case when messages::text like '%{safe}%' then 1 else 0 end), "
       f"sum(case when proxy_server_request::text like '%{safe}%' then 1 else 0 end), "
       f"sum(case when response::text like '%{safe}%' then 1 else 0 end) "
       'from "LiteLLM_SpendLogs" where '
       f"messages::text like '%{safe}%' or proxy_server_request::text like '%{safe}%' or response::text like '%{safe}%'")
res = subprocess.run(["docker", "exec", "-i", "ailab-postgres", "sh", "-c",
                      'psql -U "$POSTGRES_USER" -d litellm -tA -v ON_ERROR_STOP=1'],
                     input=sql + ";\n", capture_output=True, text=True)
if res.returncode != 0:
    sys.exit("postgres query failed: " + res.stderr.strip()[:200])
out = res.stdout.strip()
rows, in_msgs, in_req, in_resp = (out.split("|") + ["0"] * 4)[:4]
print(f"LiteLLM spend logs (Postgres): {rows or 0} row(s) contain it"
      f"  [messages:{in_msgs or 0} request:{in_req or 0} response:{in_resp or 0}]")

# 2. Langfuse observations (scan the most recent 500)
auth = base64.b64encode(f"{env['LANGFUSE_PUBLIC_KEY']}:{env['LANGFUSE_SECRET_KEY']}".encode()).decode()
hits, scanned, cursor = [], 0, None
for _ in range(5):
    url = "http://localhost:3033/api/public/v2/observations?limit=100&fields=core,basic,io"
    if cursor:
        url += f"&cursor={cursor}"
    data = json.loads(urllib.request.urlopen(urllib.request.Request(url, headers={"Authorization": "Basic " + auth}), timeout=30).read())
    items = data.get("data", [])
    scanned += len(items)
    for o in items:
        blob = json.dumps({"input": o.get("input"), "output": o.get("output")})
        if needle in blob:
            i = blob.find(needle)
            hits.append((o.get("startTime", "")[:19], o.get("userId"), o.get("sessionId"), blob[max(0, i - 40):i + len(needle) + 20]))
    cursor = (data.get("meta") or {}).get("cursor")
    if not cursor or not items:
        break
print(f"Langfuse traces: {len(hits)} of the last {scanned} observations contain it")
for t, u, s, snip in hits[:3]:
    print(f"  {t}  user={u}  session={s}  ...{snip}...")
