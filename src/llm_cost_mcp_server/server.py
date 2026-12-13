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
TOOLS = [
 {"name":"estimate_llm_cost","description":"Estimate exact token costs and run projections.","inputSchema":{"type":"object","properties":{"model":{"type":"string"},"input_tokens":{"type":"integer"},"cached_input_tokens":{"type":"integer","default":0},"output_tokens":{"type":"integer"},"runs_per_month":{"type":"integer","default":10000},"rates":{"type":"object","properties":{"input":{"type":"number"},"cached":{"type":"number"},"output":{"type":"number"}}}},"required":["model","input_tokens","output_tokens"],"additionalProperties":False},"annotations":{"readOnlyHint":True,"destructiveHint":False,"idempotentHint":True,"openWorldHint":False}},
 {"name":"detect_retry_storm","description":"Analyze JSON or JSONL traces for retries and wasted spend.","inputSchema":{"type":"object","properties":{"trace":{"type":"string"},"token_cost_usd":{"type":"number","default":0}},"required":["trace"],"additionalProperties":False},"annotations":{"readOnlyHint":True,"destructiveHint":False,"idempotentHint":True,"openWorldHint":False}},
 {"name":"compare_model_budgets","description":"Compare model cost, latency and budget fit for workload.","inputSchema":{"type":"object","properties":{"models":{"type":"array","items":{"type":"string"}},"calls_per_day":{"type":"integer"},"avg_input_tokens":{"type":"integer"},"avg_output_tokens":{"type":"integer"},"cache_hit_ratio":{"type":"number","default":0},"monthly_budget_usd":{"type":"number","default":0}},"required":["calls_per_day","avg_input_tokens","avg_output_tokens"],"additionalProperties":False},"annotations":{"readOnlyHint":True,"destructiveHint":False,"idempotentHint":True,"openWorldHint":False}},
 {"name":"audit_cost_guardrails","description":"Audit agent configuration for cost and retry guardrails.","inputSchema":{"type":"object","properties":{"config":{"type":"object"},"max_tokens":{"type":"integer"},"max_retries":{"type":"integer"},"max_cost_usd":{"type":"number"},"circuit_breaker":{"type":"boolean"}},"required":["config"],"additionalProperties":False},"annotations":{"readOnlyHint":True,"destructiveHint":False,"idempotentHint":True,"openWorldHint":False}}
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
