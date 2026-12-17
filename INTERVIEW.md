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

## Stories from the lab
- (A failure you debugged, with what you checked and how you fixed it.)
