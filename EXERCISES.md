# Exercises

Work through these in order. Each one ends with **Prove it**: a check that shows it really works. Write what you did and what surprised you in `notes/NN-name.md`; those notes are the portfolio.

Conventions:
- `$LITELLM` = `http://<lab-host>:4000`
- `$MASTER` = the master key. **Only use it to administer** (create teams/keys). Never give it to an app.
- Show a key's value once, when you create it, then store it in a password manager. Don't paste keys into chat or commit them.

---

## 0. Tour (30 min)
**Goal:** know what's running and where to look.
1. Open the LiteLLM admin UI at `$LITELLM/ui` and log in. Find: Models, Keys, Teams, Usage, Logs.
2. Call the health endpoints: `GET /health/liveliness`, `GET /health/readiness`, then `GET /health` with the master key (it actually calls each model).
3. List models: `GET /v1/models` with the master key.
4. Send one chat request to `local-qwen` with curl (OpenAI format: `POST /v1/chat/completions`).
5. Open Langfuse at `:3033` and find that request's trace.

**Prove it:** screenshot of the trace in Langfuse showing model, latency and token counts.
**Interview angle:** "The app only ever speaks the OpenAI API; the gateway translates to each provider."

## 1. Add a cloud model safely
**Goal:** add a real provider without ever exposing its key.
1. Create a provider key with a **hard monthly limit** (OpenRouter: set a credit limit on the key; Anthropic: workspace spend limit). $5–10 is plenty.
2. On the lab host run `set-ailab-key openrouter` (hidden prompt; it validates the key with the provider).
3. Add a model to `stack/litellm-config.yaml` that reads the key with `os.environ/OPENROUTER_API_KEY`, restart LiteLLM, and call it.
4. Also add the same model through the UI (Models → Add) and compare: config-file models vs DB models. Which wins? Which survives a restart? Which would you use in a company (think GitOps/review)?

**Prove it:** `GET /v1/models` lists it; one successful call shows up in Langfuse with a cost.

## 2. Teams, virtual keys and budgets (the most important one)
**Goal:** the thing companies buy a gateway for: each team gets its own key, models and spend cap.
1. Create a team `euc` (`POST /team/new`): `max_budget: 1.00`, `budget_duration: 30d`, `models: ["local-qwen", "<cloud model>"]`.
2. Create a key for the team (`POST /key/generate`) with `rpm_limit: 5` and `metadata: {"owner": "gianna"}`.
3. Call a model the team is NOT allowed to use → read the error.
4. Send 6 requests in a minute → read the 429.
5. Set the team budget to `0.0001`, call the cloud model → read the budget error. Reset it.
6. Create a key with an expiry (`duration: "1h"`), then **block** a key (`/key/block`) and confirm it stops working instantly.

**Prove it:** `notes/02-keys.md` with the four error messages and what the client sees for each.
**Interview angle:** key hierarchy (org → team → user → key), who owns the master key, offboarding = block/delete keys, rotating keys.

## 3. Routing, retries and fallbacks
**Goal:** keep apps working when a model or provider fails.
1. Make a **model group**: two deployments with the same `model_name` (e.g. `chat-default` → qwen and llama). Send 20 requests; check in Logs which deployment served each. Try `routing_strategy: simple-shuffle` vs `latency-based-routing`.
2. Add `fallbacks: [{"<cloud model>": ["local-qwen"]}]`. Break the cloud model (wrong model id) and show requests still succeed via the fallback.
3. Add a `context_window_fallbacks` entry and trigger it with a long prompt.
4. Set `timeout` / `stream_timeout` on a deployment and trigger it with the slow CPU model.

**Prove it:** a Langfuse trace or log line showing a request that failed over.
**Interview angle:** retries vs fallbacks vs cooldowns; why "same model, two providers" (e.g. Claude on Anthropic + Bedrock) is the classic enterprise setup.

## 4. Spend tracking and chargeback
**Goal:** answer "what did team X spend last week, on what?"
1. Send requests with `metadata: {"tags": ["project:ticket-summaries"]}` and a `user` field.
2. Use the UI Usage page, then the API: `/spend/logs`, `/global/spend/report`, `/team/info`, `/key/info`.
3. Add a custom price for the local model (`input_cost_per_token`) so local calls show a notional cost.

**Prove it:** a table in `notes/04-spend.md`: spend by team, by key, by tag.

## 5. Observability and data handling
**Goal:** trace everything, but control what gets stored.
1. Pass `metadata: {"trace_user_id": ..., "session_id": ...}` and find the session in Langfuse.
2. Turn on message redaction (`turn_off_message_logging: true` in `litellm_settings`), restart, and confirm Langfuse now has metadata/cost but **not** prompt text. Same for `store_prompts_in_spend_logs`.
3. Per-request opt-out: send `"no-log": true` and check what's stored.

**Prove it:** two Langfuse traces side by side, one with text and one redacted.
**Interview angle (healthcare!):** where prompts go (provider, gateway DB, tracing tool), retention, redaction, BAA/zero-retention providers, "no PHI in logs" as a config, not a promise.

## 6. Guardrails
**Goal:** block or mask sensitive data before it reaches a provider.
1. Write a custom guardrail in `guardrails/block_ids.py` (subclass `CustomGuardrail`, `async_pre_call_hook`) that **rejects** messages containing a fake SSN pattern (`\b\d{3}-\d{2}-\d{4}\b`) and **masks** fake MRNs (`MRN\d{6}` → `[MRN]`).
2. Register it in `guardrails:` in the config (`mode: pre_call`), mount the file into the container, restart.
3. Make the guardrail opt-in per key (`default_on: false` + key/team `guardrails` setting) vs always on.
4. Read about the built-in Presidio PII masking and how you'd run it (extra containers).

**Prove it:** requests showing blocked / masked / passed, and the Langfuse trace showing the masked text.
**Use only made-up test data.**

## 7. Caching
1. Enable Redis caching (`cache: true`, `cache_params: {type: redis, ...}`; use a separate Redis DB number from Langfuse).
2. Send the same prompt twice, compare latency and cost; read the `x-litellm-cache-key` header.
3. Bypass the cache per request (`cache: {"no-cache": true}`).

**Prove it:** two timings in `notes/07-cache.md`.

## 8. Clients
1. `scripts/openai_client.py`: the official OpenAI Python SDK with `base_url=$LITELLM` and a team key. Streaming + a tool call.
2. Point **Claude Code** at the gateway (`ANTHROPIC_BASE_URL=$LITELLM`, `ANTHROPIC_AUTH_TOKEN=<team key>`) using LiteLLM's `/v1/messages` support, and watch its spend land on the team.
3. Open WebUI: it already uses its own key. Give it a per-user budget via `user` tracking.

**Prove it:** spend for each client shows under its own key/team.

## 9. Operating it
1. Upgrades: read the latest release notes' "Action required" section; plan a version bump (DB migrations run on start). How would you roll back?
2. Backups: what must be backed up (Postgres) vs what's disposable (cache, traces?).
3. HA: what changes with 2+ proxy instances (Redis for shared rate limits/cache, Postgres connection limits, a load balancer).
4. Security: master key handling, admin UI SSO (enterprise), network exposure, secrets in env vs a vault.

**Prove it:** `notes/09-runbook.md`: a one-page runbook for a gateway at work.

## 10. Compare alternatives
Spend an hour each reading/trying: Portkey Gateway, Bifrost, TensorZero, Envoy/Kong AI Gateway. Fill `INTERVIEW.md` with when you'd pick each over LiteLLM.
