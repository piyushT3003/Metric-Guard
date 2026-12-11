# MetricGuard Agent

The agent turns the audit engine into an autonomous workflow. Give it a dbt or SQL project and a goal, and it scans every KPI, proves each conflict with a counterexample, drafts fixes, checks those fixes with the engine, and opens a pull request after a person approves it.

The engine stays the source of every verdict. The language model chooses the next tool, explains results and drafts SQL. It cannot mark a conflict as fixed: only `verify_fix` can, and the pull request step re-checks every change again before anything is written.

## Tools

| Tool | What it does | Writes? |
| --- | --- | --- |
| `scan_project` | Compiles dbt Jinja, parses every model, groups KPI outputs by dictionary metric and flags drift | No |
| `read_file` | Returns a model as written and as compiled SQL | No |
| `audit_metric` | Compares all implementations of one metric pairwise and against the certified definition, with evidence spans | No |
| `counterexample` | Runs two definitions in a seeded DuckDB sandbox and searches for the fewest orders on which they disagree | No |
| `verify_fix` | Checks proposed SQL against the certified (or a proposed) dictionary entry and passes only with zero findings | No |
| `open_pull_request` | Re-verifies every change, then opens one pull request on the configured repository or returns the patch | Yes, after approval |

## How a run works

```mermaid
sequenceDiagram
  participant UI as Agent page
  participant API as api/agent.py
  participant Model as Model API (Anthropic or Gemini)
  participant Engine as Audit engine + DuckDB
  UI->>API: start(source, goal)
  API->>Engine: scan, audit, counterexamples, read files (no model call)
  API-->>UI: engine events + signed state
  loop one model turn per request
    API->>Model: conversation + tool definitions
    Model-->>API: reasoning summary, text, tool calls
    API->>Engine: run read-only tools
    API-->>UI: events + signed state
    UI->>API: step(signed state)
  end
  Model-->>API: open_pull_request
  API->>Engine: re-check every change
  API-->>UI: approval card with verified diffs
  UI->>API: approve or decline
  API->>API: open the PR (or return the patch)
```

The start request spends no model quota: the engine scans the project, audits every conflicting metric, finds counterexamples and reads the files involved, and hands those results to the model in its first message. The model then only drafts and verifies fixes (batched in one reply), proposes the pull request and writes the summary, so a full run on the sample project takes about three model calls. That keeps it inside free-tier limits.

Each HTTP request makes at most one model call, so the Vercel function never holds a whole run open. The conversation travels with the browser between steps and is HMAC-signed by the server, so a client cannot forge tool results or approve an action that the model never proposed.

The loop is provider-neutral (`engine/metricguard/agent/providers.py`). On the Anthropic API the model runs with adaptive thinking, a summarized reasoning display for the timeline, prompt caching across steps and the server-side refusal fallback. On Gemini the same tools are sent as OpenAI-style functions, and tool calls are stored exactly as returned so Gemini's thought signatures go back with them.

## Configuration

Set these in the Vercel project's environment variables. None of them reach the browser.

| Variable | Purpose |
| --- | --- |
| `ANTHROPIC_API_KEY` | Turns on live runs with the Anthropic API (default model `claude-opus-5-5`) |
| `GEMINI_API_KEY` | Turns on live runs with Google Gemini through the Gemini API's OpenAI-compatible Chat Completions endpoint (default model `gemini-3.8-flash`, which has a free tier) |
| `AGENT_PROVIDER` | Optional. `anthropic` or `gemini` when both keys are set (default: Anthropic) |
| `GEMINI_MODEL` | Optional first Gemini model |
| `GEMINI_MODELS` | Optional comma-separated list of Gemini models to try in order. Free-tier quota is counted per model, so when one answers 429 or 503 the turn moves to the next (default `gemini-3.8-flash,gemini-flash-lite-latest,gemini-flash-latest`) |
| `GROQ_API_KEY`, `GROQ_MODEL` | Optional free Groq key, tried last when every Gemini model is busy (default model `openai/gpt-oss-120b`) |
| `AGENT_ACCESS_CODE` | Optional. Visitors must enter it before a live run starts |
| `AGENT_RUNS_PER_HOUR` | Live runs per IP per hour on each function instance (default 6) |
| `AGENT_STATE_SECRET` | Optional signing secret for run state (defaults to a hash of the API key) |
| `AGENT_MODEL`, `AGENT_EFFORT` | Optional Anthropic overrides (defaults `claude-opus-5-5`, `medium`) |
| `GITHUB_TOKEN` | Optional. Raises GitHub read limits; with `MG_PR_REPO` it opens pull requests |
| `MG_PR_REPO` | `owner/repo` that pull requests go to. Use a fork or copy of the scanned project that you own |

Cost controls: a run stops after 24 model turns, the access code keeps the public from spending your key, and a monthly spend limit in the Anthropic Console caps the worst case. Add a Vercel Firewall rate-limit rule on `/api/agent` for a global limit, since the built-in limiter is per function instance.

Without a model key the page offers a walkthrough instead. Its narration is scripted, and every tool result in it is generated by the real engine on the bundled sample project (`python -m metricguard.agent.walkthrough`). CI fails if the checked-in walkthrough drifts from what the engine produces.

## Limits

- Sources are the bundled sample project or a public GitHub repository (up to 80 `.sql` files of 64 KB each).
- dbt compilation handles `ref`, `source`, `config`, comments and control blocks. Other macros compile to `NULL`, which can hide part of a model.
- Counterexamples run only on models whose tables exist in the seeded sandbox schema (`orders`, `line_items`, `customers`, `sessions`, `campaigns`). Others report that no counterexample is available.
- Detection inherits the engine's coverage and limits described in [methodology](METHODOLOGY.md).
