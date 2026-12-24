# Interview notes

Fill this in as you go. Starter prompts:

## Why an LLM gateway at all?
- One API (OpenAI format) for every provider → apps don't change when we switch models.
- Central place for keys: providers' keys stay in the gateway; teams get revocable virtual keys.
- Budgets, rate limits, model allow-lists per team; chargeback by team/tag.
- Reliability: retries, fallbacks across providers/regions, load balancing.
- Governance: logging/redaction policy, guardrails, audit of who used what.

## LiteLLM vs Langfuse (they look like they overlap)
- **LiteLLM = control plane, in the request path** (like NetScaler): one API, keys, teams, budgets, rate limits, model allow-lists, fallbacks, guardrails. If it's down, requests stop.
- **Langfuse = observability, beside the path** (like ControlUp/Grafana): traces of multi-step agent runs as one tree, prompt versions, evaluations/scoring, user feedback. If it's down, apps keep working.
- Overlap is only the numbers (cost, tokens, latency): LiteLLM counts spend to *enforce* budgets; Langfuse records it to *explain* behaviour.
- One-liner: "One enforces, the other explains."

## Trade-offs of LiteLLM
- + Open source (MIT core), huge provider coverage, fast-moving, OpenAI + Anthropic-format endpoints.
- − Python proxy adds latency/overhead at very high RPS; fast release cadence means read "Action required" notes before upgrades; some features (SSO for the admin UI, some audit/guardrail features) are enterprise.

## Alternatives (fill in after exercise 10)
- Portkey Gateway:
- Bifrost:
- TensorZero:
- Envoy AI Gateway / Kong AI Gateway:
- Hosted (OpenRouter, cloud provider gateways):

## Healthcare-specific answers
- Where can prompt data end up? (provider, gateway spend logs, tracing tool, caches)
- How do we keep sensitive data out of logs? (redaction settings, guardrails, no-log)
- Provider choice: BAAs / zero data retention, region pinning.

## Likely technical questions
- **Serving an open-weight model on-prem:** Ollama / LM Studio are great for one user but queue under load. vLLM is built for many users: continuous batching + PagedAttention (KV cache in pages) keep the GPU busy. Put it behind the gateway; watch GPU use, queue time, time-to-first-token.
- **Sizing a GPU:** weights ≈ params × bytes per param (FP16 = 2, 8-bit = 1, 4-bit ≈ 0.5), plus KV cache, which grows with context length × concurrent users. Start small, load test, then scale.
- **MCP security:** no token passthrough, narrowly scoped tokens issued for that server only, sandbox local servers, log every tool call, read-only first.
- **Secrets:** a secrets manager (Vault / Azure Key Vault), one key per team or app, rotation, service accounts, never keys in scripts or chat.
- **Monitoring:** requests, errors, latency, tokens and cost per team/key, GPU use; ship logs to the existing monitoring tool.
- **RAG:** retrieve relevant chunks (embeddings + vector store), then answer with citations; document access rights must carry through to retrieval.

## Scenario questions
- **A team wants to send sensitive data to a cloud model:** what data and why; is there a BAA / zero-retention agreement that covers this use; prefer a local model; send the minimum necessary; log it; bring in compliance and security.
- **Gateway spend doubled:** break spend down by team, key and tag (exercise 4); look for a runaway script or agent loop; add budgets and alerts; move simple work to cheaper or local models.
- **Local model server down at 8 AM:** fallbacks keep apps working (exercise 3), alert fires, check GPU / memory / logs, short incident note, fix root cause.
- **Agent that changes things in a core system:** read-only first, then dry-run / report-only, human approval per change, least-privilege service account, full audit log.
- **Prompt injection found:** treat as a security issue: filter at the gateway (guardrails, exercise 6), review and shrink what the agent can reach.

## Questions to ask them
- Is the "local AI platform" on-prem GPUs, a private cloud tenant, or both? Is hardware bought?
- Will the gateway front everything, including the vendor chat tool, or only internal builds?
- Which models first, and which vendors already have a BAA?
- Who approves new AI use cases; is there a governance committee; who owns the AI data policy?
- How are costs charged back to departments?
- Is this a one-person platform at first; who covers on-call?

## Stories from the lab
- **The silent fallback.** A request to the GPU model returned "ok", but the backup model had answered: the GPU host refused connections (Ollama bound to localhost). A 200 isn't proof of health; check which deployment answered and alert on fallback rate. ([03](notes/03-fallbacks.md))
- **The hang.** With the GPU host off, apps froze for minutes: its firewall dropped packets instead of refusing, so the gateway waited out a 120 s timeout plus a retry. Fix: 10 s timeout + cooldown. A slow failure is worse than a fast one. ([03](notes/03-fallbacks.md))
- **The blocked fallback.** After the timeout fix, the fallback was skipped because the team wasn't approved for the backup models. Access control covers fallbacks, which stops a silent move from a local to a cloud model. ([03](notes/03-fallbacks.md))
- **The key with no team.** A pasted placeholder left `team_id` empty; LiteLLM created a key with access to every model and no budget, with no warning. Verify on the server, require teams, audit for orphan keys. ([02](notes/02-keys.md))
- **The untagged 9M tokens.** Breaking down spend, the biggest consumer was a background service nobody had tagged: 648 requests and 9.2M tokens in a day. $0 locally, ~$300/month on Haiku 4.5. ([04](notes/04-spend.md))
- **The default that logged everything.** Out of the box, full prompt text sat in the gateway DB and in Langfuse (~850 requests, mostly a background memory service). Redaction fixed new requests only; old text needed a purge of three stores (DB + VACUUM, Langfuse traces, raw event files in object storage). ([05](notes/05-data-handling.md))
- **The marker that spread.** A fake marker used to test logging also turned up in traces from a memory service that had summarised the chat containing the test. Sensitive text gets copied by secondary systems; test every path. ([05](notes/05-data-handling.md))
- **The quiet default.** A memory service failed 60% of its requests (872 of 1,389 in 8 h): real prompts were ~23k tokens and the model server's default context was 16k. It returned 400s and the app retried silently. Fixed with one gateway setting (`num_ctx`), no app change. Alert on 4xx per model. ([12](notes/12-local-models.md))
- **The empty 200.** Reasoning models spent the whole `max_tokens` budget thinking and returned a successful but empty answer. Health checks must check content. ([12](notes/12-local-models.md))
- **Two models, one GPU.** Loading a second model next to the first overflowed 16 GB and cut speed from 60 to 10 tok/s. One model per GPU; a swap costs ~60 s, so timeouts must allow for it. ([12](notes/12-local-models.md))
- **The model that ate the PC.** Before the lab, I ran a model too big for my GPU: it spilled into system RAM, crawled, and eventually crashed the machine. In the lab, the same mistake (a 35 GB model on a 16 GB card) didn't crash anything, but it made a shared service 15× slower (14 s → 215 s). On a shared GPU, "doesn't fit" isn't one user's problem: size before you load, cap what each team can call, and give each model its own GPU. ([12](notes/12-local-models.md))
- **Cold start.** First call to the GPU model ~65 s (loading weights), then ~0.5 s. Production keeps models resident. 
