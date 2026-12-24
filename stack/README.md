# stack/

Docker Compose for the lab. Copied from the lab host with the host address replaced by `LAB_HOST`; secrets are never in this repo.

| File | What |
|---|---|
| `compose.yaml` | LiteLLM + Postgres, Langfuse v4 (web, worker, ClickHouse, Redis, MinIO), Ollama, Open WebUI |
| `litellm-config.yaml` | Models, callbacks, router and general settings. Exercises edit this |
| `setup-env.sh` | Generates every secret into `600` env files on the host (never prints them) |
| `initdb/10-langfuse.sql` | Second database for Langfuse in the shared Postgres |

Bring-up on a fresh host:

```bash
./setup-env.sh                    # creates .env, .env.litellm, .env.openwebui, .env.langfuse-init
docker compose up -d
docker exec ailab-ollama ollama pull qwen2.5:1.5b
docker exec ailab-ollama ollama pull llama3.2:1b
docker exec ailab-ollama ollama pull qwen3.5:4b
docker exec ailab-ollama ollama pull llama3.2:1b
# then create a team + virtual key for Open WebUI and put it in .env.openwebui (OPENAI_API_KEY)
```

Notes learned while building it:
- Langfuse v4 runs in *events-only* mode: use LiteLLM's `langfuse_otel` callback (OpenTelemetry), not the older `langfuse` one, and read data back via `/api/public/v2/observations`.
- Qwen3 small models "think" by default and can spend the whole `max_tokens` on reasoning, returning empty content; the lab uses Qwen2.5 for predictable answers.
- A team with `models: ["all-proxy-models"]` shows that pseudo-model in `/v1/models`; an empty list means "all models" without it.
- A fallback model must be on the caller's team/key model list, or LiteLLM skips it ("caller is not authorized").
- Keep deployment `timeout` short for hosts that may be off: a firewalled host drops packets instead of refusing, so a long timeout looks like a hang.
- Thinking models (Gemma 4, Qwen3, Claude Fable) can use all of `max_tokens` on reasoning; set `think: false` for Ollama models or raise `max_tokens`.
- `/global/spend/report` is Enterprise-only; `/spend/tags`, `/customer/list`, `/team/list` and `/*/daily/activity` work in the open-source version.

## Gaming PC models (pulled on the PC, Windows)

```powershell
ollama pull gemma4:12b
ollama pull qwen3.5:9b-q8_0
ollama pull hf.co/unsloth/Qwen3.6-35B-A3B-GGUF:UD-Q3_K_S
ollama pull hf.co/unsloth/Qwen3.8-27B-GGUF:UD-Q3_K_XL
ollama pull hf.co/unsloth/Qwen3.8-27B-GGUF:UD-IQ4_XS
ollama pull gpt-oss:20b
ollama pull hf.co/openbmb/MiniCPM5-15B-A2.5B-GGUF:Q4_K_M
ollama pull hf.co/mudler/Ornith-1.5-35B-A3B-APEX-GGUF:Ornith-1.5-35B-A3B-APEX-I-Mini.gguf
ollama pull qwen4-35b-a3b:iq3_xxs   # 35 GB: spills to system RAM
```
Ollama settings on the PC (user environment variables): `OLLAMA_HOST=0.0.0.0:11434`, `OLLAMA_MAX_LOADED_MODELS=1`, `OLLAMA_KEEP_ALIVE=30m`, `OLLAMA_NUM_PARALLEL` unset (auto). The Windows firewall allows port 11434 from the gateway host only.
