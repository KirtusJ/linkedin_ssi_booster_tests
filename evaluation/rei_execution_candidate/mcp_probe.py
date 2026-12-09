"""Source-excerpt probe of the unchanged Strudel MCP helper; no process spawned."""
import io,json,logging,re,shlex,time,subprocess,hashlib
from types import SimpleNamespace
from typing import Any,Dict,Optional
from pathlib import Path

src = Path(__file__).with_name('mcp_excerpt.txt').read_text(encoding='utf-8')
raw=src.encode('utf-16-le'); h=2166136261
for i in range(0,len(raw),2): h=((h^(raw[i]|raw[i+1]<<8))*16777619)&0xffffffff
if h!=0x586e8c43: raise RuntimeError('excerpt mismatch')

def result(id, value):return dict(jsonrpc='2.0',id=id,result=value)
def nested(id, error=False):return result(id,{'content':[{'type':'text','text':json.dumps({'isError':error})}]})
init=result(1,{'serverInfo':{'name':'fixture'}})
valid_init=nested(2)
CASES=[
 ('positive',nested(3),True),
 ('wrong_id',nested(99),True),
 ('notification',{'jsonrpc':'2.0','method':'notifications/message','params':{}},True),
 ('top_level_tool_error',result(3,{'isError':True,'content':[{'type':'text','text':'write failed'}]}),True),
 ('missing_result',{'jsonrpc':'2.0','id':3},True),
 ('malformed_nested_envelope',result(3,{'content':[{'type':'text','text':'not-json'}]}),True),
 ('rpc_error',{'jsonrpc':'2.0','id':3,'error':{'code':-32603,'message':'failed'}},False),
 ('nested_tool_error',nested(3,True),False),
 ('eof',None,False),
]
logging.disable(logging.CRITICAL)
rows=[]
for name,response,expected in CASES:
    class Proc:
        def __init__(self):
            self.stdin=io.StringIO(); self.stdout=io.StringIO('\n'.join(json.dumps(x) for x in [init,valid_init]+([response] if response is not None else []))+'\n');self.terminated=False
        def poll(self):return 0 if self.terminated else None
        def terminate(self):self.terminated=True
        def kill(self):self.terminated=True
        def wait(self,timeout=None):return 0
    p=Proc();sub=SimpleNamespace(Popen=lambda *a,**k:p,PIPE=subprocess.PIPE,TimeoutExpired=subprocess.TimeoutExpired)
    ns=dict(subprocess=sub,select=SimpleNamespace(select=lambda *a:([p.stdout],[],[])),json=json,re=re,shlex=shlex,time=time,Dict=Dict,Any=Any,Optional=Optional,logger=logging.getLogger('mcp'),STRUDEL_MCP_COMMAND='fixture',SHOW_BROWSER_WINDOW=False,WRITE_AUTO_PLAY=True,CALL_PLAYBACK_AFTER_WRITE=False,PLAYBACK_HOLD_SECONDS=0,MCP_PROTOCOL_VERSION='2024-11-05')
    exec(compile(src,'mcp_excerpt.txt','exec'),ns)
    observed=ns['send_to_strudel_mcp']("sound('bd')")
    requests=[json.loads(l) for l in p.stdin.getvalue().splitlines()]
    if observed is not expected or [r['id'] for r in requests]!=[1,2,3] or not p.terminated:raise RuntimeError(name)
    rows.append(dict(case=name,helper_return=observed,request_ids=[r['id'] for r in requests],edit_response=response))
print(json.dumps({'source_git_blob':'c43063df8f3cd3c65a9c93ac86d39c3377bd1bd3','excerpt_sha256':hashlib.sha256(src.encode()).hexdigest(),'cases':len(rows),'observations':rows},indent=2))
