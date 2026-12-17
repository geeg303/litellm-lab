#!/usr/bin/env python3
"""Exercise 8 starter: the official OpenAI SDK talking to the LiteLLM proxy.
Set LITELLM_URL (e.g. http://<lab-host>:4000) and LITELLM_KEY (a team/virtual key, NOT the master key)."""
import os
from openai import OpenAI

client = OpenAI(base_url=os.environ["LITELLM_URL"].rstrip("/") + "/v1", api_key=os.environ["LITELLM_KEY"])

print([m.id for m in client.models.list().data])

stream = client.chat.completions.create(
    model=os.environ.get("MODEL", "local-qwen"),
    messages=[{"role": "user", "content": "Give me three uses of an LLM gateway, one line each."}],
    stream=True,
    extra_body={"metadata": {"tags": ["exercise:08"], "trace_user_id": "gianna"}},
)
for chunk in stream:
    print(chunk.choices[0].delta.content or "", end="", flush=True)
print()
