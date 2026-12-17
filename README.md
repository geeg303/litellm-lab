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
          │      └──▶ cloud providers (OpenRouter / Anthropic, capped key)
          └──▶ Ollama (small local CPU models: qwen2.5 1.5B, llama3.2 1B)
```

- **LiteLLM proxy** — the gateway. Config in `stack/litellm-config.yaml`; keys/teams/budgets live in Postgres.
- **Langfuse** — tracing and cost per request (prompt, response, latency, tokens, user, team).
- **Ollama** — free local models so routing, limits and fallbacks can be practised without spending money.
- **Open WebUI** — chat front end that only talks to LiteLLM, using its own virtual key (a "team" like any other).

Everything runs in Docker Compose (`stack/compose.yaml`). Secrets are generated on the host into `600` env files and never committed.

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
