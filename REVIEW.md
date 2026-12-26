# Review before Exercise 6 (half day, ~4 hours)

Goal: be able to explain Exercises 0–5 and 12 out loud without notes, then start Exercise 6 (guardrails) ready. Tick each box only when you can answer **without looking**.

## 0. Pre-flight (10 min)
- [ ] Gaming PC on; on the box: `source ailab-env` then `curl -s $LITELLM/health/readiness`
- [ ] Sign in to LiteLLM UI (`:4000/ui`), Langfuse (`:3033`), Open WebUI (`:8380`); logins from `ailab-logins` (run it yourself on the box)
- [ ] `git pull` in the repo; skim the README "Models in the gateway" tables

## 1. The big picture (30 min): README, INTERVIEW.md top sections
- [ ] Draw the architecture from memory: clients → LiteLLM → (Anthropic / PC GPU / box CPU), with Postgres and Langfuse on the side
- [ ] Say in two sentences why a company puts a gateway in front of models
- [ ] LiteLLM vs Langfuse: "one enforces, the other explains". Give two things only each one can do
- [ ] Real model name vs gateway name (`memory-llm` → `gemma4:12b`): why apps should only know the gateway name

## 2. Keys, teams, budgets (30 min): [notes/02-keys.md](notes/02-keys.md)
- [ ] Master key vs virtual key vs provider key: who holds each, and why the master key never goes to an app
- [ ] The four controls on a team/key: allowed models, budget, rate limit, expiry. What error does each give? (403, "Budget has been exceeded", 429, expired)
- [ ] Story: the key with no team (empty `team_id` = all models, no budget). How would you audit for it at work?
- [ ] Offboarding: block vs delete vs expiry. Interview line: "the next request fails, no restart"

## 3. Fallbacks, timeouts, cooldowns (30 min): [notes/03-fallbacks.md](notes/03-fallbacks.md)
- [ ] Retries vs fallbacks vs cooldowns: one sentence each
- [ ] Why the PC-off case hung (dropped packets, not "refused") and why 10 s beat 120 s
- [ ] Why the fallback was refused (team not allowed the backup models), and why that is a *feature* (no silent move to the cloud)
- [ ] The silent fallback: a 200 isn't proof the right model answered. Which header shows it?

## 4. Spend (20 min): [notes/04-spend.md](notes/04-spend.md)
- [ ] How to label traffic: `tags`, `user`, team, key. Which report answers "what did team X spend on project Y?"
- [ ] Why ticket-summaries cost ~12× kb-search (model choice, not volume)
- [ ] Untagged traffic finding: what you'd do at work (require tags, per-app keys); open item: `hindsight-memory` has no team (gets fixed in Ex 15)
- [ ] Notional prices on local models: why bother when they're free?

## 5. Data handling (30 min): [notes/05-data-handling.md](notes/05-data-handling.md)
- [ ] The three places prompt text lived (gateway DB, Langfuse ClickHouse, MinIO raw events) and the fourth (backups)
- [ ] The two settings: `turn_off_message_logging`, `store_prompts_in_spend_logs`. Why redaction only works going forward
- [ ] Purge lessons: overwrite ≠ delete (VACUUM FULL); app delete ≠ storage delete; the marker spread through a second system
- [ ] The canary method: how `ailab-findtext` proves what is and isn't stored
- [ ] Healthcare answer: where prompts go, retention, BAA/zero-retention, "no PHI in logs as config, not a promise"

## 6. Local models on one GPU (40 min): [notes/12-local-models.md](notes/12-local-models.md)
- [ ] VRAM math: weights (params × bytes per param) + KV cache (context × parallel requests) + desktop overhead. Do it for `pc-qwen-9b` at Q8
- [ ] Quantization (Q8 / Q4 / Q3) and MoE (35B total, 3B active) in one sentence each. Why is the 35B MoE faster than the 27B dense?
- [ ] One model at a time: what a swap costs (~60 s), and what Qwen 4 (35 GB) did to `memory-llm` (14 s → 215 s)
- [ ] The quiet default: 16k context → 60% of Hindsight requests got 400; fixed with `num_ctx` in the gateway
- [ ] The empty 200: thinking models use up `max_tokens`. Fix: `think: false`; health checks must check content
- [ ] Why the new `pc-*` models are manual only and in no team yet

## 7. Say the stories out loud (30 min): INTERVIEW.md "Stories from the lab"
- [ ] Pick 5 stories. For each: situation → what broke → how you found it → fix → lesson. Under 60 seconds each; record yourself once
- [ ] Answer 3 "Scenario questions" from INTERVIEW.md out loud
- [ ] Write down anything you couldn't explain: that's tomorrow's first question for Hermes

## 8. Prep for Exercise 6: guardrails (30 min)
- [ ] Read Exercise 6 in EXERCISES.md
- [ ] Read LiteLLM docs: "Guardrails" overview, "Custom Guardrail" (`CustomGuardrail`, `async_pre_call_hook`), and "PII masking (Presidio)"
- [ ] Know the modes: `pre_call` (before the model), `post_call` (on the answer), `during_call` (in parallel)
- [ ] Be able to answer: redaction (Ex 5) keeps text out of **logs**; a guardrail keeps it from reaching the **model**. Why do you need both?
- [ ] Have fake test data ready (made-up SSN pattern `123-45-6789`, `MRN123456`). Never real data
- [ ] Decide: opt-in per key/team vs always on. What would you choose at work, and why?

## Open items (not study, just loose ends)
- [x] Anthropic spend: not needed. The lab uses the monthly Anthropic credit, which just cuts off when it runs out (a hard cap by design)
- [x] Qwen 4 35B deleted from the PC and the gateway
- [ ] Optional: SSH to the PC (`whoami`) and the Wi-Fi wake-from-sleep test
