# Prompts

The solution is deterministic. Prompts are used only when LLM credentials are
configured, and only to re-word an already-computed rationale or to caption an
already-decoded image. No prompt receives the freedom to change a number, choose
an allocation or override a limit.

## Rationale rewrite (`agent.py`, optional)

System:

```text
You are a precise marketing analyst.
```

User:

```text
Rewrite this marketing allocation rationale in at most 90 words, preserving every number and the stated uncertainty. Do not invent data.

<rationale computed by the deterministic engine>
```

The rewritten text is capped at 900 characters. If the call fails, the computed
rationale is kept. With no credentials configured this prompt is never sent, and
the recorded run reports 0 calls / 0 tokens.

## Image caption (`creative_inspector.py`, optional, needs `ORCHESTRATE_VISION_MODEL`)

User:

```text
Describe the subjects, setting, product and any visible text or CTA.
```

The caption is attached as context to the pixel-level observations. It is not
used to compute any metric or allocation.
