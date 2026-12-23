# Exercise 4: Spend tracking and chargeback

**Date:** 2026-12-23 · **Question:** "What did each team spend, on which project, for which person?"

## How requests were labelled
- `metadata.tags` on each request = project (`project:ticket-summaries`, `project:kb-search`).
- `user` field = the person (`terry`, `gianna`). LiteLLM tracks these as "customers" / end users.
- The key already ties every request to a team (`euc`).

## Reports (all from the open-source version)

| View | Endpoint | Result |
|---|---|---|
| By project | `GET /spend/tags` | ticket-summaries **$0.000193** (2 req, `claude-haiku` 4.5) vs kb-search **$0.0000161** (2 req, `claude-haiku-5` + local `euc-chat`) |
| By person | `GET /customer/list` | terry $0.000193 · gianna $0.0000161 |
| By team | `GET /team/list` | euc $0.000486 of $1.00 |
| By day | `GET /tag/daily/activity`, `/team/daily/activity` | daily rollups with tokens and request counts |

`GET /global/spend/report` (the ready-made chargeback report) returns *"You must be a LiteLLM Enterprise user"*. Without a license you build chargeback from the raw spend data and the endpoints above.

## Findings
1. **Model choice drives cost more than volume.** Same number of requests; ticket-summaries cost **~12× more** because it used Haiku 4.5 ($1/$5 per 1M tokens) instead of Haiku 5.5 ($0.10/$0.50) and a free local model.
2. **The biggest user was one nobody tagged.** `User-Agent: hindsight` (a background memory service): **648 requests, 9.18M input + 134k output tokens in one day**, about 14k input tokens per request. It shows $0 only because it runs on local models. The same traffic on cloud models:
   - Haiku 5.5: ~$0.99/day (~$30/month)
   - Haiku 4.5: ~$9.85/day (~$300/month)
   - Sonnet 5.6: ~$19.70/day (~$590/month)
3. **Untagged traffic still gets an automatic tag:** LiteLLM adds the client's `User-Agent`, which is how the background service was identifiable at all.
4. Spend shows up in reports about 60s late (batched writes); enforcement is immediate.

## What I'd do at work
- Require a project tag (and a `user`) on every request; reject or flag untagged traffic.
- Give background/automation jobs their own team and budget, so they can't hide inside a person's team.
- Route bulk background work (extraction, summarising) to the cheapest model that passes quality checks, or a local model; price local models notionally so their "would-be" cost is visible.
- Weekly report: spend by team, top tags, top keys; alert when a key's daily spend jumps.

## Interview answers this backs up
- *"Spend doubled last month. Find out why."* Break down by team → key → tag/user-agent → model. In the lab the single biggest consumer was an untagged background service using 9M tokens a day; a runaway job or agent loop looks exactly like that.
- *"How would you do chargeback per department?"* One team per department, tags per project, `user` per person; daily rollups from the spend logs (or LiteLLM Enterprise's spend reports).
- *"How do you cut cost without hurting users?"* Right-size the model per task; the same work was 12× cheaper on a newer small model.
