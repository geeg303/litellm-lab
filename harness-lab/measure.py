#!/usr/bin/env python3
"""Ex13: per-harness token/latency report from LiteLLM spend logs (run on the box).
Redaction is on, so no prompt text is stored, only counts. That's enough for the "harness tax":
a bare API call with the word "hi" is ~20 input tokens; whatever a harness sends on top is its
system prompt + tool schemas + history, on EVERY request.

usage: python3 harness-lab/measure.py [--since 2h|30m|2026-12-26T14:00] [--detail]"""
import argparse, datetime as dt, re, subprocess

ap = argparse.ArgumentParser()
ap.add_argument("--since", default="2h")
ap.add_argument("--detail", action="store_true", help="list every request, not just the per-harness summary")
a = ap.parse_args()
m = re.fullmatch(r"(\d+)([mhd])", a.since)
if m:
    since = dt.datetime.now(dt.timezone.utc).replace(tzinfo=None) - dt.timedelta(**{{"m": "minutes", "h": "hours", "d": "days"}[m.group(2)]: int(m.group(1))})
else:
    since = dt.datetime.fromisoformat(a.since).astimezone(dt.timezone.utc).replace(tzinfo=None)

sql = f"""SELECT metadata->>'user_api_key_alias', "startTime", model_group, call_type, prompt_tokens, completion_tokens,
  round(extract(epoch from ("endTime"-"startTime"))::numeric,1), status
FROM "LiteLLM_SpendLogs"
WHERE metadata->>'user_api_key_team_alias' = 'harness-lab' AND "startTime" >= '{since:%Y-%m-%d %H:%M:%S}'
ORDER BY 1, 2;"""
out = subprocess.run(["docker", "exec", "-i", "ailab-postgres", "sh", "-c", 'psql -U "$POSTGRES_USER" -d litellm -tA -F "|"'],
                     input=sql, capture_output=True, text=True, check=True).stdout
rows = [r.split("|") for r in out.splitlines() if r.strip()]
print(f"harness-lab requests since {since:%Y-%m-%d %H:%M} UTC: {len(rows)}\n")
by = {}
for alias, t, model, ctype, pt, ct, sec, status in rows:
    by.setdefault(alias, []).append((t[:19], model, ctype, int(pt or 0), int(ct or 0), float(sec or 0), status))
    if a.detail:
        print(f"  {alias:16} {t[11:19]} {model:15} {ctype:19} in={pt:>6} out={ct:>5} {sec:>6}s {status}")
if a.detail:
    print()
print(f"{'harness key':16} {'reqs':>4} {'min in':>7} {'avg in':>7} {'max in':>7} {'out':>7} {'avg s':>6}  models / API")
for alias, rs in sorted(by.items()):
    ins = [r[3] for r in rs]
    print(f"{alias:16} {len(rs):>4} {min(ins):>7} {sum(ins) // len(ins):>7} {max(ins):>7} {sum(r[4] for r in rs):>7} "
          f"{sum(r[5] for r in rs) / len(rs):>6.1f}  {', '.join(sorted({r[1] for r in rs}))} / {', '.join(sorted({r[2] for r in rs}))}")
print("\n'min in' for a one-word message = that harness's fixed tax per request. Compare it with the 32,768-token context.")
