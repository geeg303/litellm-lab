# LiteLLM Lab

A self-hosted LLM gateway lab, built to learn how a company runs [LiteLLM](https://github.com/BerriAI/litellm) in production: one OpenAI-compatible endpoint in front of many model providers, with per-team keys, budgets, rate limits, routing and fallbacks, spend tracking, tracing and guardrails.

## Architecture

```
 clients (OpenAI SDK, curl, Claude Code, Open WebUI)
                │  virtual keys (sk-...)
                ▼
        ┌──────────────────┐      spend, keys, teams      ┌────────────┐
        │  LiteLLM proxy   │ ───────────────────────────▶ │  Postgres  │
        │  :4000  (/ui)    │                              └────────────┘
        └──────────────────┘
          │      │       │ traces (callback)
          │      │       └────────────────────▶ Langfuse :3033 (web + worker,
          │      │                                ClickHouse, Redis, MinIO)
          │      └──▶ Anthropic (capped key): Claude Haiku 4.5 / 5.5, Sonnet, Opus, Fable
          ├──▶ Ollama on a gaming PC GPU (RX 9070 XT): Gemma 4 12B   [often off]
          └──▶ Ollama on the lab host CPU: Qwen 3.5 4B, Qwen 2.5 1.5B, Llama 3.2 1B
```

Fallback chain used in the exercises: `euc-chat` = PC GPU → host CPU → Claude Haiku 5.5 (short timeout + 5-minute cooldown).

- **LiteLLM proxy** — the gateway. Config in `stack/litellm-config.yaml`; keys/teams/budgets live in Postgres.
- **Langfuse** — tracing and cost per request (prompt, response, latency, tokens, user, team).
- **Ollama** — free local models so routing, limits and fallbacks can be practised without spending money.
- **Open WebUI** — chat front end that only talks to LiteLLM, using its own virtual key (a "team" like any other).

Everything runs in Docker Compose (`stack/compose.yaml`). Secrets are generated on the host into `600` env files and never committed.

## Progress

| # | Exercise | Status | Notes |
|---|---|---|---|
| 0 | Tour | done | |
| 1 | Add a cloud model safely | done (Anthropic, capped key, 5 Claude models) | |
| 2 | Teams, virtual keys, budgets | done | [notes/02-keys.md](notes/02-keys.md) |
| 3 | Routing, retries, fallbacks | done | [notes/03-fallbacks.md](notes/03-fallbacks.md) |
| 4 | Spend tracking and chargeback | done | [notes/04-spend.md](notes/04-spend.md) |
| 5 | Observability and data handling | done | [notes/05-data-handling.md](notes/05-data-handling.md) |
| side | Local models on one 16 GB GPU: sizing, swaps, context length | done | [notes/local-models.md](notes/local-models.md) |
| 6–10 | Guardrails, caching, clients, operations, alternatives | to do | |
| 11 | Agents: build a tool loop, MCP + agent registry through the gateway, break it safely | to do | |
| 12 | Capstone: move light Hermes jobs to local models (triage, eval, canary, measure) | to do (Hindsight already moved as the worked example) | |

## Lab helpers
- `scripts/ailab-findtext.py` (installed on the lab host as `ailab-findtext`): searches the gateway DB and Langfuse for a marker string, to prove what is and isn't logged.

## Repo layout

| Path | What |
|---|---|
| `EXERCISES.md` | Hands-on exercises, in order, each with a goal, steps and a "prove it" check |
| `stack/` | Compose file, LiteLLM config, DB init (secrets stripped) |
| `guardrails/` | Custom guardrail code written during the exercises |
| `scripts/` | Small client scripts (OpenAI SDK against the proxy, load tests) |
| `notes/` | My notes per exercise: what I did, what broke, what I learned |
| `INTERVIEW.md` | Talking points: why a gateway, trade-offs, alternatives |

## Running it

See `stack/README.md`. The lab host is private (LAN/VPN only); nothing is exposed to the internet.
