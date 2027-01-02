"""Windows per-user speech broker. JSON only, loopback only."""
import argparse, ctypes, json, os, queue, secrets, socket, subprocess, sys, threading, time
from pathlib import Path
import skydive_tts as app

FROZEN=getattr(sys,"frozen",False)
HOME=Path(os.environ["LOCALAPPDATA"])/"MaistroLite"
if FROZEN:
    HOME=HOME/"Desktop"
    app.PREFS=HOME/"voices.json"
    app.client.READER=Path(sys.executable).parent/"skydive-local-tts"
    app.client.HELPER=app.client.READER/"Speech"/"SkydiveVoice.exe"
STATE=HOME/"endpoint.json"
HOST="127.0.0.1"
BANNER=r"""
 __  __    _    ___ ____ _____ ____   ___
|  \/  |  / \  |_ _/ ___|_   _|  _ \ / _ \
| |\/| | / _ \  | |\___ \ | | | |_) | | | |
| |  | |/ ___ \ | | ___) || | |  _ <| |_| |
|_|  |_/_/   \_\___|____/ |_| |_| \_\\___/
"""
def packet(obj):
    return json.dumps(obj,ensure_ascii=False).encode()+b"\n"

def receive(sock):
    with sock.makefile("rb") as f:
        data=f.readline(150000)
        if not data.endswith(b"\n"):raise ValueError("Incomplete message")
        return json.loads(data)

def request(action,**args):
    for i in range(250):
        try:
            port,key=json.loads(STATE.read_text())
            conn=socket.create_connection((HOST,port),timeout=.4)
            break
        except (OSError,ValueError):
            if i==0:
                cmd=[sys.executable] if FROZEN else [str(Path(sys.executable).with_name("pythonw.exe")),str(Path(__file__).resolve())]
                subprocess.Popen(cmd+["--server"],env=dict(os.environ,PYINSTALLER_RESET_ENVIRONMENT="1"),
                                  stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,
                                  creationflags=subprocess.CREATE_NO_WINDOW,close_fds=True)
            time.sleep(.08)
    else:raise OSError("Maistro server unavailable. Run Maistro-Lite-CLI.exe --server for diagnostics.")
    with conn:
        conn.settimeout(25)
        conn.sendall(packet([key,action,args]))
        result=receive(conn)
    if "error" in result:raise ValueError(result["error"])
    return result["value"]

def run():
    HOME.mkdir(parents=True,exist_ok=True)
    api=ctypes.WinDLL("kernel32",use_last_error=True)
    api.CreateMutexW.restype=ctypes.c_void_p
    mutex=api.CreateMutexW(None,False,"Local\\MaistroLiteSpeechV1"+("Desktop" if FROZEN else ""))
    if not mutex:raise ctypes.WinError()
    if ctypes.get_last_error()==183:return
    key=secrets.token_hex(32)
    listener=socket.socket()
    listener.bind((HOST,0))
    listener.listen(16)
    temp=STATE.with_suffix(".tmp")
    temp.write_text(json.dumps([listener.getsockname()[1],key]))
    temp.replace(STATE)
    incoming=queue.Queue(32)
    def listen():
        while True:
            conn,_=listener.accept()
            with conn:
                try:
                    conn.settimeout(3)
                    supplied,action,args=receive(conn)
                    if not secrets.compare_digest(supplied,key):continue
                    result=queue.Queue(1)
                    incoming.put_nowait((action,args,result))
                    conn.sendall(packet(result.get(timeout=22)))
                except (OSError,ValueError,TypeError,queue.Empty,queue.Full):pass
    threading.Thread(target=listen,daemon=True).start()
    speech=app.Speech()
    root=None
    def show(panel=False):
        nonlocal root,refresh
        if root is None:
            import tkinter as tk
            root=tk.Tk()
            root.withdraw()
            refresh=app.panel(root,speech,True)
            root.exit_requested=False
        root.expand() if panel else root.collapse()
    def hide():
        if root:root.hide_all()
    refresh=None
    actions=dict(speak=speech.enqueue,stop_speech=speech.stop,speech_status=speech.status,
                 list_voices=speech.voices,show_sphere=show,hide_sphere=hide,
                 panel=lambda:show(True),shutdown=lambda:"Stopped")
    try:
        while True:
            speech.tick()
            if root:
                if root.state()=="normal":refresh()
                root.update()
                if root.exit_requested:return
            try:action,args,result=incoming.get(timeout=.035 if root or speech.current else .3)
            except queue.Empty:continue
            try:
                value=actions[action](**args)
                result.put(dict(value=speech.status() if value is None else value))
                if action=="shutdown":
                    time.sleep(.15)
                    return
            except Exception as exc:result.put(dict(error=str(exc)))
    finally:
        STATE.unlink(missing_ok=True)
        speech.stop()
        speech.audio.cool()
        if root:root.destroy()

def main():
    parser=argparse.ArgumentParser()
    group=parser.add_mutually_exclusive_group()
    for option in ("server","mcp","panel","orb","hide","status","stop","shutdown","voices"):
        group.add_argument("--"+option,action="store_true")
    group.add_argument("--say")
    parser.add_argument("--voice")
    for field in app.FIELDS:parser.add_argument("--"+field,type=int)
    a=parser.parse_args()
    if FROZEN and len(sys.argv)==1:
        return request("show_sphere")
    if a.server:return run()
    if a.mcp:
        sys.stdout.reconfigure(encoding="utf8")
        sys.stdin.reconfigure(encoding="utf8")
        actions={item["name"]:(lambda name:lambda **kw:request(name,**kw))(item["name"]) for item in app.TOOLS}
        poll=app.serve(None,None,None,queue.Queue(64),actions)
        while poll():time.sleep(.025)
        return
    if a.say is not None:
        msg=sys.stdin.read(12001) if a.say=="-" else a.say
        value=request("speak",text=msg,voice=a.voice,**{k:getattr(a,k) for k in app.FIELDS})
    else:
        action=next((v for k,v in dict(orb="show_sphere",panel="panel",hide="hide_sphere",
                    stop="stop_speech",shutdown="shutdown",voices="list_voices",status="speech_status").items()
                    if getattr(a,k)),"speech_status")
        value=request(action)
    if sys.stdout:
        if a.status:print(BANNER)
        print("\n".join(value) if isinstance(value,list) else value)

if __name__=="__main__":
    try:main()
    except (OSError,ValueError) as exc:
        if sys.stderr:sys.exit(str(exc))
        ctypes.windll.user32.MessageBoxW(None,str(exc),"Maistro Lite",16)
