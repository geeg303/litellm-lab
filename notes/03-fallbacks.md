# Exercise 3: Routing, retries and fallbacks

**Date:** 2026-12-23 · **Scenario:** "The local model server goes down at 8 AM."

## Setup
- Model `euc-chat`: primary = Gemma 4 12B on the gaming PC GPU (Ollama).
- Fallback chain in `router_settings`: `euc-chat` → `box-qwen-4b` (box CPU) → `claude-haiku-5` (cloud).
- `allowed_fails: 1`, `cooldown_time: 300`, `num_retries: 1`.
- Test helper `ask` prints the response headers `x-litellm-model-api-base` (which server answered) and `x-litellm-attempted-fallbacks`.

## What happened

| Step | Action | Result |
|---|---|---|
| 1 | Normal call | `192.168.1.50` (PC), fallbacks 0, `ok` |
| 2 | Stopped Ollama on the PC, called again | **Hung for minutes.** No error, no answer |
| 3 | Lowered the deployment `timeout` 120s → 10s | Failed after ~10s: `Timeout passed=10.0` … `Fallback to box-qwen-4b and claude-haiku-5 skipped because the caller is not authorized` |
| 4 | Added `box-qwen-4b` and `claude-haiku-5` to the team's models | `ollama:11434` (box), fallbacks 1, answered in 0.75s / 0.6s |
| 5 | Restarted Ollama on the PC, waited out the cooldown | `192.168.1.50` again, fallbacks 0, 0.2s; no manual failback |

## What I learned
- **Down and unreachable fail differently.** A stopped service usually *refuses* the connection (fails in ms). Here the PC's firewall silently *dropped* the packets, so the gateway waited out the full timeout, then retried. 120s × 2 tries = minutes of silence. **A slow failure is worse than a fast one; fallbacks only help if timeouts are short.**
- **Access control applies to fallbacks.** A team can only fall back to models it is allowed to use. That's deliberate: a fallback must not silently move a team onto a pricier model, or from a local model to a cloud one. (In healthcare: local → cloud means data leaves the building.)
- **Cooldowns skip a dead server.** After one failure the deployment is benched for 5 minutes, so later requests go straight to the fallback instead of each waiting out the timeout.
- **Recovery is automatic** once the cooldown ends. Trade-off: for those minutes traffic stays on the slower backup even if the main server is back.
- **A 200 isn't proof of health.** Before this exercise, a fallback had quietly answered for the PC and the reply still said "ok". Check which deployment answered (headers / logs) and alert on fallback rate.

## Not tested yet
- The last link (box CPU model also down → Claude). Stopping the box's Ollama would also take down other services that use it; to do separately.
- Load balancing across two deployments of one model group (`simple-shuffle` vs `latency-based-routing`), `context_window_fallbacks`.

## Interview answers this backs up
- *"The local model server is down at 8 AM. What happens?"* Short timeouts plus a fallback chain keep apps answering on a backup; cooldown stops every request paying the timeout; an alert on fallback rate tells us; traffic returns by itself when the server recovers. Then a short incident note and root cause.
- *"Retries vs fallbacks vs cooldowns?"* Retry = same deployment again (transient blips). Fallback = a different model group when one fails. Cooldown = temporarily remove a failing deployment from rotation.
- *"Would you fall back from a local model to a cloud model?"* Only for teams and data cleared for that cloud provider (BAA / zero retention). The gateway enforces it through the team's model list.
