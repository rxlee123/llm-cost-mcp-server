# llm-cost-mcp-server

[![Indexed on TensorBlock MCP Index](https://mcp-index.tensorblock.co/v1/servers/github-rxlee123-llm-cost-mcp-server-4433d6bb/badge.svg)](https://www.tensorblock.co/mcp/servers/github-rxlee123-llm-cost-mcp-server-4433d6bb)

<img src="assets/logo-400.png" alt="llm-cost-mcp-server logo" width="96" height="96">

**Official MCP Registry:** `io.github.rxlee123/llm-cost-mcp-server`

Zero-dependency Python 3.10+ stdio MCP server for practical LLM FinOps. Built-in reference rates (USD per million tokens) are illustrative defaults; verify provider pricing and override with `rates` before budgeting. Tools: `estimate_llm_cost` (input/cached/output and monthly/10k projections), `detect_retry_storm` (JSON/JSONL execution traces), `compare_model_budgets` (30-day cost and latency estimates), and `audit_cost_guardrails`.

Run with `PYTHONPATH=src python -m llm_cost_mcp_server.server` or `docker run --rm -i ghcr.io/rxlee123/llm-cost-mcp-server:1.0.3`. No third-party runtime dependencies.

To run this image from your MCP client, select `llm-cost` in the [MCP Multi-Client Config Generator](https://rxlee123.github.io/tools/mcp-client-config-generator.html) and copy the generated JSON.

Tool calls include JSON text and `structuredContent`. For `compare_model_budgets`, the text keeps its original array format and `structuredContent.models` contains the same rows.

- [Interactive LLM Cost Calculator](https://rxlee123.github.io/tools/llm-cost-calculator.html)
- [$19 LLM Cost & Retry-Storm Profiler Pro Kit](https://rxlee3.gumroad.com/l/qnrdk)
- [$39 5-in-1 Suite](https://rxlee3.gumroad.com/l/qklfjg)
- [$49 7-in-1 All-Access Suite](https://rxlee3.gumroad.com/l/memccg) — save $80 compared with buying all seven kits separately.

## Retry-storm audit

Try the free [Retry-Storm Simulator](https://rxlee123.github.io/tools/llm-retry-storm-simulator.html) or the zero-dependency [llm_retry_audit.py audit CLI](https://gist.github.com/rxlee123/78c0ff33c2f18c1aa8094c0d263766ac).

## Glama listing

[![rxlee123/llm-cost-mcp-server MCP server](https://glama.ai/mcp/servers/rxlee123/llm-cost-mcp-server/badges/score.svg)](https://glama.ai/mcp/servers/rxlee123/llm-cost-mcp-server)

Deploy or inspect the server from its Glama listing, or try it without installing anything in the [MCP Inspector](https://glama.ai/mcp/inspector).

## MCP

Transport is newline-delimited JSON-RPC over stdio. MCP methods supported: `initialize`, `tools/list`, `tools/call`, and `ping`. Example trace events use `timestamp`, `tool`, `arguments`, `retry`, `input_tokens`, and `output_tokens` fields. Guardrail config uses numeric `max_tokens`, `max_retries`, `max_cost_usd`, plus boolean `circuit_breaker`.

Reference rates in `src/llm_cost_mcp_server/server.py` are a snapshot, not a promise of current provider pricing. Supply custom rates to `estimate_llm_cost` when necessary.

## Test

`python -m unittest discover -s tests -v`

MIT licensed.


Context packing: [llm_context_pack_audit.py](https://gist.github.com/rxlee123/4a3962216671001a1d60c12f3ebbd478) — stdlib prompt/RAG budget audit.

Compare cost and call limits in the [Agent Tool-Loop Budget Guard](https://rxlee123.github.io/tools/agent-tool-loop-budget-guard.html) to see which would stop an agent first.

Set spending limits for agent loops with [agent_loop_budget_guard.py](https://gist.github.com/rxlee123/fda7178725326624666e65be56c3cc01).

Tool #20: [LLM Context-Window Packer](https://rxlee123.github.io/tools/llm-context-window-packer.html) — fit prompts, RAG context, and tool output to a model budget.
