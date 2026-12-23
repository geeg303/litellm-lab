# Exercise 5: Observability and data handling

**Date:** 2026-12-23 · **Question:** "Where does prompt text end up, and how do you stop it being stored?"

## Method
- Sent requests containing a made-up marker (`CANARY-0001`, later `CANARY-0002`) with `user`, `metadata.session_id` and `metadata.trace_user_id`.
- `ailab-findtext <marker>` (lab helper) searches the two stores for the marker: the gateway's Postgres spend logs and Langfuse traces. It prints counts and a snippet only.

## Results

| Step | Setting | Spend logs (Postgres) | Langfuse |
|---|---|---|---|
| Default | `store_prompts_in_spend_logs: true`, no redaction | **3 rows** with the full prompt (request) and reply (response) | **3 traces** with prompt and reply word for word, grouped under session `ex5-session`, user `gianna` |
| Redaction on | `turn_off_message_logging: true` + `store_prompts_in_spend_logs: false` | **0** (request/response stored as `{}`; spend and tokens kept) | **0** (input/output = `redacted-by-litellm`; model, tokens, cost, latency, user, session kept) |
| Old data after the change | | `CANARY-0001` **still there** (3 rows) | **still there** (3 traces) |

The model still answered normally with redaction on: it controls what is *logged*, not what is *sent to the model*.

## What I learned
- **Gateways log prompts by default.** Out of the box the prompt text sat in two places besides the provider: the gateway database and the tracing tool.
- **The biggest copy was a background service.** Before redaction, the spend logs held ~850 rows of full prompt/response text (≈12 MB), mostly from a background memory service (summaries of personal chats). Nobody decided to keep it; it was the default.
- **Redaction is not retroactive.** Turning it on protects new requests only. Data already logged stays until it is purged or ages out, so retention and purge are separate controls you need.
- **Redaction keeps what operations need:** cost, tokens, latency, model, user, session, team. Chargeback and monitoring still work; debugging prompt content gets harder (the trade-off).
- Two separate switches: `turn_off_message_logging` (callbacks such as Langfuse) and `store_prompts_in_spend_logs` (the gateway's own DB). Turning on one leaves the other store full.

## Purge of text logged before redaction
| Store | What was there | How it was removed | After |
|---|---|---|---|
| Gateway spend logs (Postgres) | 850 rows with prompt/response text | `UPDATE` text columns to `{}`, then `VACUUM FULL` | 0 rows with text; spend/tokens kept; table 12 MB → 5.7 MB |
| Langfuse traces (ClickHouse) | 875 traces with text | Langfuse API `DELETE /api/public/traces` (batches of 100) | 0 unredacted observations |
| Langfuse raw event files (MinIO) | 542 raw OTEL batch files, 98 MB | Not removed by trace deletion (batches mix many traces). Deleted batches older than the redaction switch with `mc rm --older-than` | 95 files, 1.5 MB (post-redaction only) |

Lessons:
- **Overwriting isn't deleting.** Postgres keeps old row versions on disk until the table is rewritten (`VACUUM FULL`).
- **Every store has its own delete path.** Deleting traces in the app left the raw ingestion files in object storage untouched: a third copy you only find by looking at the storage layer.
- **The marker spread through a second system.** Two of the three Langfuse hits for `CANARY-0001` weren't the test request: a memory service had summarised the chat that contained the test command. Test every path data can take.
- **Backups still hold old copies** until they expire; purge plans must include backup retention.

## Where prompt data can live (the healthcare checklist)
1. The model provider (covered by BAA / zero-data-retention terms; region).
2. Gateway spend logs (DB) → `store_prompts_in_spend_logs: false`.
3. Tracing/observability tools → `turn_off_message_logging: true`, or self-host them inside the network.
4. Caches (exercise 7) → a cache stores responses keyed by prompt; treat as sensitive or disable for sensitive teams.
5. Client apps' own history (e.g. a chat UI's database).
6. Backups of all of the above.

## Interview answers this backs up
- *"How do you keep PHI out of logs?"* Make it a config, not a promise: redact at the gateway, keep the DB from storing prompt text, self-host tracing, then prove it with a marker test (send fake marked text, search every store). Plus retention and purge for anything logged before.
- *"Can you still do chargeback and monitoring with redaction?"* Yes: cost, tokens, latency, user, team and session are kept; only the text is dropped.
- *"What's the trade-off?"* Harder debugging of bad answers. Options: short-lived, access-controlled debug logging for a single non-sensitive team, or reproducing with synthetic data.
