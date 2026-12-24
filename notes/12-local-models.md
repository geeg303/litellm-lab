# Local models on one GPU: sizing, swaps, context length

Exercise 12 (see EXERCISES.md). The setup below was done with Hermes; the exercise steps re-run each experiment yourself. Goal: give the gateway several local models on one consumer GPU and learn what breaks when you do.

**Hardware:** one desktop GPU with **16 GB VRAM** (AMD, ROCm), running Ollama on Windows. The lab gateway reaches it over the LAN; the GPU host's firewall allows only the gateway host.

## The lineup

| Gateway name | Model | Quantization | Size | Speed (measured) | Use | Routing |
|---|---|---|---|---|---|---|
| `memory-llm` / `gaming-pc-gemma` | Gemma 4 12B | Q4_K_M | 7.5 GB | fast, fully on GPU | Background memory service (fact extraction, JSON), general | Fallback to a CPU model on the gateway host |
| `pc-qwen-9b` | Qwen 3.5 9B | Q8_0 | 9.7 GB | ~60 tok/s | Everyday chat, tool calls | **Manual only**, no fallback |
| ~~`pc-qwen-35b`~~ (removed) | Qwen 3.6 35B-A3B (MoE) | Unsloth UD-Q3_K_S | 15.1 GB | ~46 tok/s | Removed from the PC by Claude after its own tests; gateway entry dropped | – |
| `pc-qwen-27b-iq4` | Qwen 3.8 27B (dense) | UD-IQ4_XS | 14.2 GB | ~11 tok/s; 164 s first call incl. load | Dense comparison (slow; may be removed) | **Manual only** |
| `pc-gpt-oss-20b` | gpt-oss 20B (MoE, ~3.6B active) | MXFP4 | 12.8 GB | 44 s first call incl. load; always reasons | Coding, reasoning, tools (best coder in Claude's PC tests: 46/46 hidden tests) | **Manual only** |
| ~~`pc-minicpm-15b`~~ (removed) | MiniCPM5 15B-A2.5B (MoE) | Q4_K_M | 8.5 GB | 55 s first call incl. load | Removed from the PC by Claude after its own tests; gateway entry dropped | – |
| ~~`pc-ornith-35b`~~ (removed) | Ornith 1.5 35B-A3B (MoE, Qwen fine-tune) | Q3_K_M | 13.4 GB | 87 s first call incl. load | Removed from the PC by Claude after its own tests; gateway entry dropped | – |
| ~~`pc-qwen4-35b`~~ (removed) | Qwen 4 35B-A3B | IQ3_XXS | 34.7 GB | 218 s first call; mostly in system RAM | Tested once, then deleted from the PC and the gateway | – |

Also removed on Dec 23: Qwen 3.8 27B UD-Q3_K_XL (`pc-qwen-27b`). Claude's own PC benchmarks (and a test of Strata, a separate local LLM app, for Qwen 4 at long context) are in the private repo `geeg303/local-llm-lab`; Strata is PC-only and not in the gateway.

Too big for 16 GB: dense 27B+ at 4-bit or more (17 GB+), Gemma 4 26B, Qwen 4 (an extra ~20B-parameter lookup table, ≥23 GB even at 2-bit).

## Concepts worth knowing

- **VRAM math:** weights ≈ parameters × bytes per parameter (FP16 = 2, Q8 = 1, Q4 ≈ 0.5–0.6, Q3 ≈ 0.45), **plus the KV cache**, which grows with context length × parallel requests. A model that "fits" can stop fitting when you raise the context length.
- **Quantization:** fewer bits per weight means smaller and faster, with some quality loss. Q8 is near-lossless, Q4 is the usual sweet spot, Q3 and below starts to show. "UD" (Unsloth Dynamic) builds keep the important layers at higher precision.
- **MoE vs dense:** the 35B-A3B model has 35B parameters but only ~3B are **active** per token, so it runs much faster than the dense 27B even though it is bigger on disk. You still need VRAM for all 35B.
- **Spill to system RAM:** when a model doesn't fit, Ollama puts some layers in system RAM and the speed collapses. Other apps (browser, game) also hold VRAM: about 4 GB was taken by desktop apps during testing. `ollama ps` can say "100% GPU" when it isn't the whole story; check actual VRAM use.
- **One model at a time:** with `OLLAMA_MAX_LOADED_MODELS=2`, Ollama loaded Qwen 9B **next to** Gemma, both spilled, and Qwen fell from ~60 to ~10 tok/s. Set to `1`: requests for a different model queue, the old model unloads, and the new one loads.
- **Swap cost:** a model swap takes **~50–60 s** under load (unload + load weights). Every caller of a local model needs a timeout above that (we use 180–300 s), or the swap looks like an outage.
- **Parallel slots:** `OLLAMA_NUM_PARALLEL` > 1 lets one model serve several requests at once, but each slot needs its own KV cache. At 32k context that doubles the memory. Left on auto for a single-user lab; production engines (vLLM) solve this with paged KV caches and continuous batching.
- **Keep-alive:** `OLLAMA_KEEP_ALIVE=30m` keeps the last model loaded for 30 minutes, which avoids a cold start on every request.

**What "doesn't fit" costs:** after a `pc-qwen4-35b` call (35 GB, spilled into system RAM), the next `memory-llm` call took **215 s** instead of ~14 s while the big model unloaded and Gemma reloaded. One oversized model on a shared GPU slows every other user, which is the case for per-team model allow-lists and one model per GPU. Decision: Qwen 4 was deleted from the PC and the gateway the same day (it didn't fit, and it hurt the memory service).

## What broke, and the fixes

1. **60% of memory-service requests failed (HTTP 400).** In 8 hours: 872 failed, 517 succeeded. Error: `prompt is longer than the context length`. The service's prompts reach ~23k tokens (90th percentile ~20k); Ollama's default context is **16,384**. The app retried and logged warnings, and nobody noticed for a day.
   *Fix:* in the gateway entry, `num_ctx: 32768`, so the gateway asks Ollama for a 32k context on every request. No app change and no GPU-host change. Verified with a 29.7k-token test prompt (200, correct answer, no fallback) and zero "too long" errors afterwards.
   *Lesson:* model servers have **quiet defaults** (context length, timeouts, parallelism). Know the size of real prompts before picking them; alert on 4xx rates per model.
2. **Empty answers from Qwen.** Both Qwen models returned `''` after 400 tokens. They "think" by default, and the reasoning used the whole `max_tokens` budget. *Fix:* `think: false` on those entries (Gemma had the same problem earlier). *Lesson:* a 200 with empty content is a failure, so check for it in health tests.
3. **Two models loaded at once:** see "One model at a time" above.
4. **Mixing up hosts:** I read `OLLAMA_NUM_PARALLEL=2` from the gateway host's Ollama container and assumed it applied to the GPU host (it was unset there). *Lesson:* confirm which machine a setting came from before acting on it.

## Gateway config (excerpt)

```yaml
- model_name: memory-llm
  litellm_params:
    model: ollama_chat/gemma4:12b
    api_base: http://GPU_HOST:11434
    timeout: 300
    think: false
    num_ctx: 32768        # real prompts ~23k tokens; Ollama default is 16k
- model_name: pc-qwen-9b  # manual only: no fallbacks, not in any team's list yet
  litellm_params:
    model: ollama_chat/qwen3.5:9b-q8_0
    api_base: http://GPU_HOST:11434
    timeout: 180          # a model swap takes ~60 s
    think: false
```

Test results after the change, through the gateway: `pc-qwen-9b` 200 in 12.7 s and `pc-qwen-35b` 200 in 23.6 s (both including a swap from Gemma), then `memory-llm` 200 in 13.9 s with Gemma reloaded at 32k. No fallbacks.

## Why "manual only" for the new models

Automatic routing and fallbacks to these models would make a background job silently evict the memory model and add ~60 s swaps. Until there's a second GPU, they are opt-in by name. The next step is a router that picks by task (exercise 13, the capstone).

## Interview angles

- **"How would you size a GPU for local models?"** Weights + KV cache (context × concurrency) + headroom for everything else; measure real prompt lengths first; MoE models trade VRAM for speed.
- **"Why one model per GPU in production?"** Swaps cost about a minute and evict other users' model. Pin a model per GPU (or per vLLM instance) and route at the gateway.
- **Story, "the quiet default":** "A memory service was failing 60% of the time: real prompts were ~23k tokens, but the model server defaulted to a 16k context. It returned 400s and the app retried silently. One gateway setting fixed it without touching the app or the model server, and now I alert on 4xx rates per model."
- **Story, "the empty 200":** "Reasoning models can spend the whole token budget thinking and return a successful, empty answer. Health checks must check content, not just status codes."

**Strata (engine comparison, Dec 23).** Claude tested Strata on the PC: Qwen 4 35B-A3B (UD-IQ3_XXS, 28.7 GB) at ~98 tok/s with a 256K context, all tests passed. The same model in Ollama took 218 s for one call and slowed `memory-llm` 15×. The difference is the engine, not the model: Strata keeps the MoE experts the model needs on the GPU and the rest in RAM, where Ollama simply spilled. Strata is used by hand for coding, listens only on the PC, and is not in the gateway. It runs one model and one request at a time, so Ollama is stopped while it runs and `memory-llm` falls back to the box CPU model. Interview point: pick the engine per workload (Ollama for many small models, vLLM for throughput, expert-offload engines for models bigger than the card).
