---
title: "Agent integrations"
description: "Install the market-range-forecaster skill in Claude Code, Codex or OpenClaw so an AI agent can prepare bar files, run the forecaster and read its output."
nav_order: 11
---

# Agent integrations

The [market-range-forecaster skill](https://github.com/psyb0t/market-range-forecaster/tree/main/.agents/skills/market-range-forecaster) teaches an AI agent to prepare the bar files, pick the clock, run `predict`, `check` and `train` through Docker, and read the forecasts. It is Markdown only: it runs nothing on install, and it needs `docker` on the machine.

## Claude Code

```bash
claude plugin marketplace add psyb0t/agents
claude plugin install market-range-forecaster@psyb0t
```

## Codex

```bash
codex plugin marketplace add psyb0t/agents
codex plugin add market-range-forecaster@psyb0t
```

Codex also reads the skill directly from `.agents/skills/` when it works inside a clone of this repository.

## OpenClaw

The skill is published on ClawHub:

```bash
openclaw skills install @psyb0t/market-range-forecaster
```

## What the skill lets the agent do

- run `docker run` with the bars directory mounted read-only and a model directory for the download;
- download the model from huggingface.co on first use (the only network access; market data stays on the machine);
- write a trained model into a directory mounted for that task.

The agent asks for the server clock when it is not known, rather than guessing, because a wrong clock gives wrong forecasts without an error.
