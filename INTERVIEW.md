# Interview notes

Fill this in as you go. Starter prompts:

## Why an LLM gateway at all?
- One API (OpenAI format) for every provider → apps don't change when we switch models.
- Central place for keys: providers' keys stay in the gateway; teams get revocable virtual keys.
- Budgets, rate limits, model allow-lists per team; chargeback by team/tag.
- Reliability: retries, fallbacks across providers/regions, load balancing.
- Governance: logging/redaction policy, guardrails, audit of who used what.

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
- (A failure you debugged, with what you checked and how you fixed it.)
