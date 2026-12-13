"""Zero-dependency stdio MCP tools for LLM cost and retry hygiene."""
import json
import sys

if __package__:
    from . import __version__
else:  # Direct script invocation
    from __init__ import __version__

PROTOCOLS = ('2025-11-25', '2025-06-18', '2025-03-26', '2024-11-05')

RATES = {
    "gpt-4o-mini": {"input": .15, "cached": .075, "output": .60, "latency": 1.2},
    "gpt-4o": {"input": 2.50, "cached": 1.25, "output": 10.0, "latency": 1.8},
    "claude-3-5-sonnet": {"input": 3.0, "cached": .30, "output": 15.0, "latency": 1.5},
    "gemini-2.0-flash": {"input": .10, "cached": .025, "output": .40, "latency": .9},
    "custom": {"input": 0., "cached": 0., "output": 0., "latency": 1.0},
}
_READ_ONLY = {"readOnlyHint": True, "destructiveHint": False,
              "idempotentHint": True, "openWorldHint": False}


def _field(kind, description, example, **constraints):
    return {"type": kind, "description": description, "examples": [example], **constraints}


def _tool(name, description, required, properties):
    example = {key: field["examples"][0] for key, field in properties.items()}
    return {
        "name": name,
        "description": description,
        "annotations": _READ_ONLY,
        "inputSchema": {"type": "object", "properties": properties, "required": required,
                        "additionalProperties": False, "examples": [example]},
    }


_RATE_FIELDS = {
    "input": _field("number", "USD per million uncached input tokens.", 2),
    "cached": _field("number", "USD per million cached input tokens.", 0.5),
    "output": _field("number", "USD per million generated tokens.", 8),
}

TOOLS = [
    _tool(
        "estimate_llm_cost",
        "Price one run and project monthly USD from supplied token counts. Use a built-in model "
        "or custom rates, without fetching live prices. For example, count 250 cached tokens "
        "inside 1,000 input tokens and price 100 output tokens separately. Returns input_usd, "
        "cached_input_usd, output_usd, per_run_usd, monthly_usd and ten_thousand_runs_usd. "
        "Use compare_model_budgets to compare alternatives against a cap.",
        ["model", "input_tokens", "output_tokens"],
        {
            "model": _field("string", "Choose gpt-4o-mini, gpt-4o, claude-3-5-sonnet, gemini-2.0-flash or custom.", "custom"),
            "input_tokens": _field("integer", "Total nonnegative input tokens per run, including cache hits.", 1000),
            "cached_input_tokens": _field("integer", "Cached subset from zero through input_tokens.", 250, default=0),
            "output_tokens": _field("integer", "Nonnegative generated token count per run.", 100),
            "runs_per_month": _field("integer", "Number of equivalent runs in the monthly projection.", 3000, default=10000),
            "rates": _field("object", "Override prices in USD per million tokens. Omitted prices retain the model rate (zero for custom).",
                            {k: v["examples"][0] for k, v in _RATE_FIELDS.items()}, properties=_RATE_FIELDS),
        },
    ),
    _tool(
        "detect_retry_storm",
        "Inspect observed JSON or JSONL events offline. Repeat a tool_call_id on a retry to see "
        "duplicate_tool_calls. Returns sorted-event backoff_gaps_seconds, retry_events and "
        "storm_detected. A duplicate, a gap at least 1.5 times the previous positive gap, or "
        "retries exceeding both three and half the events triggers the flag. tokens_wasted_estimate "
        "sums input and output tokens across ALL events. wasted_spend_usd echoes token_cost_usd "
        "rounded to six decimals.",
        ["trace"],
        {
            "trace": _field("string", "JSON event, array, events wrapper or JSONL. Use numeric timestamp seconds and retry or is_retry. Without an ID, repeats match tool and arguments.",
                            '{"timestamp":1,"tool_call_id":"a","input_tokens":20}\n'
                            '{"timestamp":3,"tool_call_id":"a","retry":true,"output_tokens":5}'),
            "token_cost_usd": _field("number", "Total USD estimate to report directly. No multiplication by token count.", 0.002, default=0),
        },
    ),
    _tool(
        "compare_model_budgets",
        "Compare a fixed daily workload across built-in models for 30 days. For example, test "
        "100 calls/day against $5 with 25% cached input. Use estimate_llm_cost for custom prices. "
        "Returns structuredContent.models sorted by ascending monthly_cost_usd with model, "
        "estimated_monthly_latency_hours and boolean budget_fit. Legacy text contains the same "
        "rows as a JSON array.",
        ["calls_per_day", "avg_input_tokens", "avg_output_tokens"],
        {
            "models": _field("array", "Omit or pass an empty list for all four priced models.", ["gpt-4o", "gpt-4o-mini"],
                             items=_field("string", "Built-in model ID as listed by estimate_llm_cost. Avoid custom here because it has zero rates.", "gpt-4o")),
            "calls_per_day": _field("integer", "Daily call count projected for each model.", 100),
            "avg_input_tokens": _field("integer", "Mean input tokens per call including cache hits.", 1000),
            "avg_output_tokens": _field("integer", "Mean generated tokens per call.", 100),
            "cache_hit_ratio": _field("number", "Fraction of input tokens billed at cached rates, clamped to 0..1.", 0.25, default=0),
            "monthly_budget_usd": _field("number", "Inclusive USD cap applied before rounding. Zero disables the cap.", 5, default=0),
        },
    ),
    _tool(
        "audit_cost_guardrails",
        "Check a static config against outer limits without enforcing them. For example, set "
        "config.max_retries to 4 against the default 3 to get a failed check. Numeric settings "
        "must be present and between zero and their limits inclusive. Only a truthy "
        "config.circuit_breaker passes the breaker check. Returns pass across all four checks "
        "and checks[].remediation (null on success). Use detect_retry_storm for observed events.",
        ["config"],
        {
            "config": _field("object", "Actual agent settings to compare with the outer policy.",
                             {"max_tokens": 8000, "max_retries": 4, "max_cost_usd": 0.5, "circuit_breaker": True}),
            "max_tokens": _field("integer", "Policy token ceiling, default 10,000.", 10000),
            "max_retries": _field("integer", "Policy retry ceiling, default 3.", 3),
            "max_cost_usd": _field("number", "Policy cost ceiling in USD, default $1.", 1),
            "circuit_breaker": _field("boolean", "Ignored compatibility field. Set config.circuit_breaker inside config.", False),
        },
    ),
]


def rate(model, override=None):
    if model not in RATES: raise ValueError("Unknown model; provide rates override for custom model")
    r = dict(RATES[model]); r.update(override or {}); return r
def call(name,a):
    if name == "estimate_llm_cost":
        r=rate(a['model'],a.get('rates')); i=a['input_tokens']; c=a.get('cached_input_tokens',0); o=a['output_tokens']
        if min(i,c,o)<0 or c>i: raise ValueError('Token counts must be nonnegative and cached <= input')
        cost=((i-c)*r['input']+c*r['cached']+o*r['output'])/1e6; runs=a.get('runs_per_month',10000)
        return {"input_usd":round((i-c)*r['input']/1e6,8),"cached_input_usd":round(c*r['cached']/1e6,8),"output_usd":round(o*r['output']/1e6,8),"per_run_usd":round(cost,8),"monthly_usd":round(cost*runs,4),"ten_thousand_runs_usd":round(cost*10000,4)}
    if name == "detect_retry_storm":
        raw=a['trace'];
        try: rows=json.loads(raw); rows=rows if isinstance(rows,list) else rows.get('events',[rows])
        except json.JSONDecodeError: rows=[json.loads(x) for x in raw.splitlines() if x.strip()]
        rows=sorted(rows,key=lambda x:x.get('timestamp',0)); gaps=[]
        for x,y in zip(rows,rows[1:]):
            try: gaps.append(float(y['timestamp'])-float(x['timestamp']))
            except (KeyError,TypeError,ValueError): pass
        exponential=any(gaps[i+1]>=gaps[i]*1.5 and gaps[i]>0 for i in range(len(gaps)-1))
        calls=[x.get('tool_call_id') or (x.get('tool'),json.dumps(x.get('arguments',{}),sort_keys=True)) for x in rows if x.get('tool') or x.get('tool_call_id')]
        dup=len(calls)-len(set(map(str,calls))); retries=sum(bool(x.get('retry') or x.get('is_retry')) for x in rows)
        toks=sum(int(x.get('input_tokens',0))+int(x.get('output_tokens',0)) for x in rows)
        return {"events":len(rows),"backoff_gaps_seconds":gaps,"exponential_backoff_pattern":exponential,"duplicate_tool_calls":dup,"retry_events":retries,"retry_amplification":round(retries/max(1,len(rows)-retries),2),"tokens_wasted_estimate":toks,"wasted_spend_usd":round(float(a.get('token_cost_usd',0)),6),"storm_detected":exponential or dup>0 or retries>max(3,len(rows)*.5)}
    if name == "compare_model_budgets":
        result=[]; models=a.get('models') or [m for m in RATES if m!='custom']; days=30; hit=min(1,max(0,float(a.get('cache_hit_ratio',0))))
        for m in models:
            r=rate(m); n=a['calls_per_day']*days; it=a['avg_input_tokens']; ot=a['avg_output_tokens']; cost=n*(it*((1-hit)*r['input']+hit*r['cached'])+ot*r['output'])/1e6
            result.append({"model":m,"monthly_cost_usd":round(cost,4),"estimated_monthly_latency_hours":round(n*r['latency']/3600,2),"budget_fit":not a.get('monthly_budget_usd') or cost<=a['monthly_budget_usd']})
        return sorted(result,key=lambda x:x['monthly_cost_usd'])
    if name == 'audit_cost_guardrails':
        c=a['config']; rules=[('max_tokens',a.get('max_tokens',10000),c.get('max_tokens')) ,('max_retries',a.get('max_retries',3),c.get('max_retries')),('max_cost_usd',a.get('max_cost_usd',1),c.get('max_cost_usd'))]
        checks=[]
        for k,limit,value in rules: checks.append({"rule":k,"pass":value is not None and 0<=value<=limit,"configured":value,"required_max":limit,"remediation":None if value is not None and 0<=value<=limit else f"Set {k} to a value from 0 through {limit}"})
        cb=bool(c.get('circuit_breaker')); checks.append({"rule":"circuit_breaker","pass":cb,"configured":cb,"remediation":None if cb else 'Enable a circuit breaker that halts calls after repeated failures or budget exhaustion'})
        return {"pass":all(x['pass'] for x in checks),"checks":checks}
    raise ValueError('Unknown tool')
def main():
    for line in sys.stdin:
        try:
            req=json.loads(line); method=req.get('method'); p=req.get('params',{}); ident=req.get('id')
            if method == 'initialize':
                requested = p.get('protocolVersion')
                res = {
                    'protocolVersion': requested if requested in PROTOCOLS else PROTOCOLS[0],
                    'capabilities': {'tools': {'listChanged': False}},
                    'serverInfo': {'name': 'llm-cost-mcp-server', 'version': __version__},
                }
            elif method=='notifications/initialized': continue
            elif method=='ping': res={}
            elif method=='tools/list': res={"tools":TOOLS}
            elif method=='tools/call':
                if p.get('name') not in [tool['name'] for tool in TOOLS]:
                    print(json.dumps({'jsonrpc': '2.0', 'id': ident, 'error': {'code': -32602, 'message': 'Unknown tool'}}), flush=True)
                    continue
                try:
                    data = call(p['name'], p.get('arguments', {}))
                    failed = False
                except Exception as exc:
                    data = {'error': str(exc)}
                    failed = True
                res = {
                    'content': [{'type': 'text', 'text': json.dumps(data)}],
                    'structuredContent': {'models': data} if isinstance(data, list) else data,
                    'isError': failed,
                }
            else: raise KeyError(method)
            print(json.dumps({"jsonrpc":"2.0","id":ident,"result":res}),flush=True)
        except Exception as e:
            print(json.dumps({"jsonrpc":"2.0","id":req.get('id') if 'req' in locals() else None,"error":{"code":-32601,"message":str(e)}}),flush=True)
if __name__=='__main__': main()
