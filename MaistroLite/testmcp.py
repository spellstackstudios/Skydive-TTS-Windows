import subprocess as sp,sys,json,time,pathlib
p=sp.Popen([sys.executable,str(pathlib.Path("skydive_tts.py").resolve()),"--mcp"],stdin=sp.PIPE,stdout=sp.PIPE,encoding="utf8")
def ask(method,**params):
    p.stdin.write(json.dumps(dict(jsonrpc="2.0",id=1,method=method,params=params))+"\n")
    p.stdin.flush()
    return json.loads(p.stdout.readline())["result"]
def call(name,**args):
    r=ask("tools/call",name=name,arguments=args)
    assert not r["isError"],r
    return r["content"][0]["text"]
try:
    ask("initialize")
    print(len(ask("tools/list")["tools"]))
    names=json.loads(call("list_voices"))
    print(len(names),names[:4],flush=True)
    for name in ["Maple","Sol","Vale"]:
        assert name in names
        print(call("speak",voice=name,text="Hello, I'm "+name+".",volume=55),flush=True)
        for _ in range(300):
            time.sleep(.1)
            state=call("speech_status")
            if state.startswith("Ready"):break
            assert state.startswith(("Speaking","Preparing")),state
        else: raise TimeoutError()
        print(name,"OK",flush=True)
finally:
    p.stdin.close()
    p.wait(5)
