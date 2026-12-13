import json, os, subprocess, sys, unittest
sys.path.insert(0,os.path.join(os.path.dirname(__file__),'..','src'))
from llm_cost_mcp_server.server import call
class Tools(unittest.TestCase):
 def test_estimate(self): self.assertEqual(call('estimate_llm_cost',{'model':'gpt-4o-mini','input_tokens':1000000,'cached_input_tokens':100000,'output_tokens':1000000})['per_run_usd'],.7425)
 def test_custom_override(self): self.assertEqual(call('estimate_llm_cost',{'model':'custom','input_tokens':1000000,'output_tokens':1000000,'rates':{'input':1,'output':2}})['per_run_usd'],3)
 def test_retry_jsonl(self): self.assertTrue(call('detect_retry_storm',{'trace':'{"timestamp":1,"retry":true}\n{"timestamp":2,"retry":true}\n{"timestamp":5,"retry":true}\n{"timestamp":12,"tool":"x"}'})['exponential_backoff_pattern'])
 def test_duplicate_calls(self): self.assertEqual(call('detect_retry_storm',{'trace':'[{"tool":"x","arguments":{"a":1}},{"tool":"x","arguments":{"a":1}}]'})['duplicate_tool_calls'],1)
 def test_compare(self): self.assertTrue(call('compare_model_budgets',{'calls_per_day':10,'avg_input_tokens':100,'avg_output_tokens':100,'models':['gpt-4o-mini'],'monthly_budget_usd':2})[0]['budget_fit'])
 def test_guardrails(self): self.assertFalse(call('audit_cost_guardrails',{'config':{}})['pass'])
 def test_stdio_all_tools(self):
  req=[{'jsonrpc':'2.0','id':1,'method':'initialize','params':{}},{'jsonrpc':'2.0','id':2,'method':'tools/list','params':{} }]
  for name,args in [('estimate_llm_cost',{'model':'gpt-4o-mini','input_tokens':1,'output_tokens':1}),('detect_retry_storm',{'trace':'[]'}),('compare_model_budgets',{'calls_per_day':1,'avg_input_tokens':1,'avg_output_tokens':1}),('audit_cost_guardrails',{'config':{}})]: req.append({'jsonrpc':'2.0','id':len(req)+1,'method':'tools/call','params':{'name':name,'arguments':args}})
  p=subprocess.run([sys.executable,os.path.join(os.path.dirname(__file__),'..','src','llm_cost_mcp_server','server.py')],input='\n'.join(map(json.dumps,req))+'\n',text=True,capture_output=True,check=True)
  out=[json.loads(x) for x in p.stdout.splitlines()]; self.assertEqual(len(out),6); self.assertEqual(len(out[1]['result']['tools']),4); self.assertTrue(all('result' in x for x in out))
  init = out[0]['result']
  self.assertIs(init['capabilities']['tools']['listChanged'], False)
  self.assertEqual(init['serverInfo']['version'], '1.0.2')
  for request, reply in zip(req[2:], out[2:]):
   result = reply['result']
   self.assertIs(result['isError'], False)
   self.assertIsInstance(result['structuredContent'], dict)
   data = json.loads(result['content'][0]['text'])
   if request['params']['name'] == 'compare_model_budgets':
    self.assertIsInstance(data, list)
    data = {'models': data}
   self.assertEqual(result['structuredContent'], data)
if __name__=='__main__': unittest.main()
