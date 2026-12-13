# llm-cost-mcp-server

Zero-dependency Python 3.10+ stdio MCP server for practical LLM FinOps. Built-in reference rates (USD per million tokens) are illustrative defaults; verify provider pricing and override with `rates` before budgeting. Tools: `estimate_llm_cost` (input/cached/output and monthly/10k projections), `detect_retry_storm` (JSON/JSONL execution traces), `compare_model_budgets` (30-day cost and latency estimates), and `audit_cost_guardrails`.

Run with `PYTHONPATH=src python -m llm_cost_mcp_server.server` or Docker. No third-party runtime dependencies.

- [Interactive LLM Cost Calculator](https://rxlee123.github.io/tools/llm-cost-calculator.html)
- [$19 LLM Cost & Retry-Storm Profiler Pro Kit](https://rxlee3.gumroad.com/l/qnrdk)
- [$39 5-in-1 Suite](https://rxlee3.gumroad.com/l/qklfjg)

## MCP

Transport is newline-delimited JSON-RPC over stdio. MCP methods supported: `initialize`, `tools/list`, `tools/call`, and `ping`. Example trace events use `timestamp`, `tool`, `arguments`, `retry`, `input_tokens`, and `output_tokens` fields. Guardrail config uses numeric `max_tokens`, `max_retries`, `max_cost_usd`, plus boolean `circuit_breaker`.

Reference rates in `src/llm_cost_mcp_server/server.py` are a snapshot, not a promise of current provider pricing. Supply custom rates to `estimate_llm_cost` when necessary.

## Test

`python -m unittest discover -s tests -v`

MIT licensed.
