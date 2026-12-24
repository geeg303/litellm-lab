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
          ├──▶ Ollama on a gaming PC GPU (RX 9070 XT, 16 GB): Gemma 4 12B, Qwen 3.5 9B,
          │        Qwen 3.6 35B, Qwen 3.8 27B ×2, gpt-oss 20B,
          │        MiniCPM5 15B, Ornith 35B, Qwen 4 35B (RAM spill)  [often off; 1 model loaded at a time]
          └──▶ Ollama on the lab host CPU: Qwen 3.5 4B, Qwen 2.5 1.5B, Llama 3.2 1B
```

Fallback chain used in the exercises: `euc-chat` = PC GPU → host CPU → Claude Haiku 5.5 (short timeout + 5-minute cooldown).

- **LiteLLM proxy** — the gateway. Config in `stack/litellm-config.yaml`; keys/teams/budgets live in Postgres.
- **Langfuse** — tracing and cost per request (prompt, response, latency, tokens, user, team).
- **Ollama** — free local models so routing, limits and fallbacks can be practised without spending money.
- **Open WebUI** — chat front end that only talks to LiteLLM, using its own virtual key (a "team" like any other).

Everything runs in Docker Compose (`stack/compose.yaml`). Secrets are generated on the host into `600` env files and never committed.

## Models in the gateway

Apps call the **gateway name**; the gateway decides where it runs. The full config is in [`stack/litellm-config.yaml`](stack/litellm-config.yaml).

**Gaming PC GPU** (Ollama, RX 9070 XT 16 GB; only one model loaded at a time, and a swap takes ~60 s). Details in [notes/12-local-models.md](notes/12-local-models.md).

| Gateway name | Model | Size | Used for | If the PC is off |
|---|---|---|---|---|
| `memory-llm` | Gemma 4 12B (Q4_K_M), 32k context, thinking off | 7.5 GB | Background memory service (Hindsight) | Falls back to `box-qwen-4b` |
| `gaming-pc-gemma` | Gemma 4 12B | 7.5 GB | General chat on the GPU | Fails |
| `euc-chat` | Gemma 4 12B, 10 s timeout | 7.5 GB | Exercise 3 team chat | `box-qwen-4b`, then `claude-haiku-5` |
| `pc-qwen-9b` | Qwen 3.5 9B (Q8_0), thinking off | 9.7 GB | Manual use: everyday chat, tool calls (~60 tok/s) | Fails (manual only) |
| `pc-qwen-35b` | Qwen 3.6 35B-A3B MoE (Unsloth UD-Q3_K_S), thinking off | 15.1 GB | Manual use: bigger model, still fast (~46 tok/s) | Fails (manual only) |
| `pc-qwen-27b` | Qwen 3.8 27B dense (UD-Q3_K_XL), thinking off | 13.1 GB | Manual use: newer dense model (~15 tok/s) | Fails (manual only) |
| `pc-qwen-27b-iq4` | Qwen 3.8 27B dense (UD-IQ4_XS), thinking off | 14.2 GB | Manual use: same model, less compression (~11 tok/s) | Fails (manual only) |
| `pc-gpt-oss-20b` | OpenAI gpt-oss 20B (MXFP4); always reasons, so use max_tokens ≥ 300 | 12.8 GB | Manual use: reasoning, tool calls | Fails (manual only) |
| `pc-minicpm-15b` | MiniCPM5 15B-A2.5B MoE (Q4_K_M), thinking off | 8.5 GB | Manual use: small, fast MoE | Fails (manual only) |
| `pc-ornith-35b` | Ornith 1.5 35B-A3B MoE (Qwen-based fine-tune), thinking off | 13.4 GB | Manual use: comparison against Qwen 3.6 35B | Fails (manual only) |
| `pc-qwen4-35b` | Qwen 4 35B-A3B (IQ3_XXS) | 34.7 GB | Manual use: **doesn't fit the card**; runs mostly from system RAM, ~3.5 min per call including load | Fails (manual only) |

**Lab host CPU** (Ollama container on the gateway host, always on, slow)

| Gateway name | Model | Size | Used for |
|---|---|---|---|
| `box-qwen-4b` | Qwen 3.5 4B, thinking off | 3.3 GB | Fallback for the PC models |
| `local-qwen` | Qwen 2.5 1.5B (notional price $1/$2 per 1M tokens so budgets work) | 1.0 GB | Exercises (keys, budgets, rate limits) |
| `local-llama` | Llama 3.2 1B | 1.3 GB | Exercises |

**Anthropic API** (capped key; pinned versions; price per 1M tokens in / out)

| Gateway name | Model | Price |
|---|---|---|
| `claude-haiku` | Claude Haiku 4.5 | LiteLLM built-in price |
| `claude-haiku-5` | Claude Haiku 5.5 | $0.10 / $0.50 |
| `claude-sonnet` | Claude Sonnet 5.6 | $2 / $10 |
| `claude-opus` | Claude Opus 5.6 | $4 / $20 |
| `claude-fable` | Claude Fable 5.2 (reasons by default: use max_tokens ≥ 200) | $8 / $40 |

Which team can reach which model is set per team (exercise 2): adding a model to the gateway doesn't open it to every key.

## Progress

Reviewing before the next exercise? Start with [REVIEW.md](REVIEW.md) (self-check list for exercises 0–5 and 12, plus Exercise 6 prep).


| # | Exercise | Status | Notes |
|---|---|---|---|
| 0 | Tour | done | |
| 1 | Add a cloud model safely | done (Anthropic, capped key, 5 Claude models) | |
| 2 | Teams, virtual keys, budgets | done | [notes/02-keys.md](notes/02-keys.md) |
| 3 | Routing, retries, fallbacks | done | [notes/03-fallbacks.md](notes/03-fallbacks.md) |
| 4 | Spend tracking and chargeback | done | [notes/04-spend.md](notes/04-spend.md) |
| 5 | Observability and data handling | done | [notes/05-data-handling.md](notes/05-data-handling.md) |
| 6–10 | Guardrails, caching, clients, operations, alternatives | to do | |
| 11 | Agents: build a tool loop, MCP + agent registry through the gateway, break it safely | to do | |
| 12 | Local model fleet on one 16 GB GPU: sizing, swaps, context length, choosing a model | setup done; hands-on to do | [notes/12-local-models.md](notes/12-local-models.md) |
| 13 | Capstone: move light Hermes jobs to local models with every control from 2–12 (triage, model choice from Ex 12, automation team, eval, canary, measure) | to do (Hindsight already moved as the worked example) | |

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
