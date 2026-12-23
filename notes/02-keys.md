# Exercise 2: Teams, virtual keys and budgets

**Date:** 2026-12-23 · **Lab:** LiteLLM proxy (`main-stable`) on the home lab box

## Setup
- Team `euc`: `max_budget: 1.00`, `budget_duration: 30d`, `models: [local-qwen, gaming-pc-gemma, claude-haiku]`.
- Key `euc-gianna` on that team: `rpm_limit: 5`, `metadata: {"owner": "gianna"}`.
- Admin calls use the master key from `source ailab-env`; it never goes into an app. Keys are kept in shell variables and only their first 6 characters are ever printed.

## Results

| # | Test | HTTP | What the client sees |
|---|---|---|---|
| 1 | Allowed model (`claude-haiku`) | 200 | `Hello! 👋 How can I help you today?` |
| 2 | Model not on the team list (`claude-sonnet`) | 403 | `The requested model 'claude-sonnet' is not available for this API key, or the model name is invalid.` |
| 3 | 6 calls in a minute, limit 5 | 429 | `Rate limit exceeded for api_key: <sha256 of key>. Limit type: requests. Current limit: 5, Remaining: 0. Resets at: 2026-12-23 21:45:27 UTC` |
| 4 | Team budget dropped to `$0.00001` (spend was `$0.000234`) | 400 | `Budget has been exceeded! Team=dd655ccc-... Current cost: 0.000234, Max budget: 1e-05` |
| 5 | Key `euc-temp` (`duration: 1h`) blocked with `/key/block` | 401 | `Authentication Error, Key is blocked. Update via /key/unblock if you're an admin` |

## What I learned
- **Model allow-lists are enforced before the provider is called.** Adding a model to the gateway does not open it to every team; the 403 cost nothing.
- **Rate limits count only requests that got through.** The blocked 403 call didn't count; the earlier allowed call did, so the 429 started at call 5.
- **The error shows a hash of the key, not the key.** LiteLLM stores only key hashes, so logs and a leaked DB don't reveal working keys.
- **Budgets are hard stops at the gateway**, not a report after the bill. Every key on the team stops at once. Spend shown in `/team/info` lags about 60s (batched DB writes), but enforcement is immediate.
- **Free local models need a notional price** (`input_cost_per_token`), or budgets can never trip on them.
- **Offboarding is instant:** block or delete the key; the next request fails with no restart. `duration` gives contractor/demo keys an automatic expiry.

## Mistake worth keeping
I first created the key with `TEAM=<team_id from above>` pasted literally. Bash treated `<`/`>` as redirection, the line failed, `TEAM` stayed empty, and the key was created with `team_id: ""`. LiteLLM accepted it silently: **a key with no team, `models: []` (= all models) and no budget.** Nothing warned.
- Fix: deleted the key and recreated it with the real team ID, then verified on the server (`/key/list?return_full_object=true`) instead of trusting the terminal.
- Production control: require a team on every key, and regularly audit for keys with no team, no budget or no owner. (The lab still has one such key, used by a background service; it is limited to two local models.)

## Interview answers this backs up
- *"How do you stop one team from running up the bill?"* Team budgets with a duration, enforced at the gateway, plus per-key RPM limits for runaway scripts or agent loops.
- *"How do you control who can use the expensive model?"* Per-team model allow-lists; new models are opt-in per team.
- *"Someone leaves, or a key leaks. What do you do?"* Block the key (instant), then rotate: issue a new key, delete the old one. Short-lived keys via `duration` for temporary access.
- *"How do you govern hundreds of keys?"* Key hierarchy (org → team → user → key), owner metadata on every key, and an audit for orphaned keys like the one above.
