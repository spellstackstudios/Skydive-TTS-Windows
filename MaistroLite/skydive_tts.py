"""Maistro speech bridge. One queue per session, no microphone or network listener."""
import argparse
from collections import deque
import json
import os
import queue
import sys
import threading
import time
from pathlib import Path

os.environ.setdefault("PSExecutionPolicyPreference", "RemoteSigned")
import client
import motion
from plugins import zonos


DEFAULT = "Windows default"
WINDOWS = "Windows default"
PREFS = Path(__file__).with_name("voices.json")
FIELDS = dict(rate=("Speech rate",-10,10,0),pitch=("Pitch (semitones)",-8,8,0),
              volume=("Volume %",0,150,100),seed=("Zonos seed",0,9999,42),
              strength=("Zonos speaker × 0.1",5,20,10))


class Speech:
    def __init__(self):
        self.audio = client.ReplyAudio()
        self.pending = deque()
        self.current = ""
        self.error = ""
        self.available = None
        try:
            self.settings = json.loads(PREFS.read_text(encoding="utf8"))
        except (OSError,ValueError):
            self.settings = {}

    def voices(self):
        if self.available is None:
            names = zonos.voices()
            self.available = [DEFAULT, *sorted(names,key=lambda n:n not in zonos.DEFAULTS)]
            if client.HELPER.is_file():
                self.available[1:1]=client.KOKORO
            try:
                self.available.extend(client.installed_voices())
            except (OSError, client.sp.SubprocessError, ValueError):
                pass
        return self.available

    def enqueue(self, text, voice=None, rate=None, pitch=None, volume=None, seed=None, strength=None):
        voice = voice or self.settings.get("selected",DEFAULT)
        voice=next((n for n in client.KOKORO if voice.casefold()==n.casefold()),voice)
        if voice.lower() in ("sakura","morgana","witch","anime"):
            voice = zonos.DEFAULTS[int(voice.lower() in ("morgana","witch"))]
        options=[]
        for key,value in zip(FIELDS,(rate,pitch,volume,seed,strength)):
            label,low,high,default=FIELDS[key]
            if value is None:
                value=self.settings.get(voice,{}).get(key,default)
            if type(value) is not int or not low<=value<=high:
                raise ValueError(f"{label} must be {low} to {high}.")
            options.append(value)
        if not isinstance(text, str) or not text.strip() or len(text) > 12000:
            raise ValueError("Enter 1 to 12000 characters.")
        if len(self.pending) >= 32:
            raise ValueError("Queue full.")
        if rate is not None and (type(rate) is not int or not -10 <= rate <= 10):
            raise ValueError("Rate must be an integer from -10 to 10.")
        if voice == DEFAULT:
            name, speed = client.speech_options()
        elif voice == WINDOWS:
            name, speed = "", 0
        elif voice in self.voices():
            name, speed = voice, 0
        else:
            raise ValueError("Unknown voice. Use list_voices.")
        self.pending.append((text.strip(), (name,*options)))
        self.error = ""
        self.tick()

    def stop(self):
        self.pending.clear()
        self.audio.stop()
        self.current = self.error = ""
        self.tick()

    def tick(self):
        with self.audio.lock:
            busy = self.audio.token is not None
            while not client.events.empty():
                kind, value = client.events.get_nowait()
                if kind == "audio_error":
                    self.error = value
        if not busy:
            self.current = ""
            if self.pending:
                self.current, options = self.pending.popleft()
                self.audio.play(self.current, "Windows", options)
        return self.current

    def status(self):
        state = "Speaking" if motion.track else "Preparing voice" if self.current else "Ready"
        return self.error or f"{state}   ·   {len(self.pending)} queued"


def panel(root, speech, server):
    import tkinter as tk
    from tkinter import ttk
    from look import BG, FG, CARD, MINT, ON, SUB
    root.title("Maistro Lite")
    root.configure(bg=BG, padx=18, pady=14)
    root.attributes("-topmost", True)
    root.minsize(400, 300)
    root.geometry("490x545")
    root.minsize(465,520)
    top = tk.Frame(root, bg=BG)
    top.pack(fill="x")
    orb = tk.Canvas(top, width=92, height=92, bg=BG, highlightthickness=0)
    orb.pack(side="left")
    orb.face = tk.StringVar(value="orb")
    motion.animate(root, orb, lambda: motion.track is not None)
    tk.Label(top, text="MAISTRO    /    LITE     •     LOCAL", font=("Segoe UI", 11, "bold"),
             fg=MINT, bg=BG).pack(anchor="w", pady=(6, 1))
    meter=tk.Label(top,font=("Consolas",10),fg=MINT,bg=BG)
    meter.pack(anchor="w")
    status = tk.Label(top, fg=SUB, bg=BG, wraplength=280, justify="left")
    status.pack(anchor="w")
    caption = tk.Text(root, height=3, wrap="word", font=("Segoe UI", 13), fg=FG,
                      bg=BG, relief="flat", state="disabled")
    caption.pack(fill="both", expand=True)
    names=speech.voices()
    voice = ttk.Combobox(root, state="readonly", values=names)
    selected=speech.settings.get("selected",DEFAULT)
    voice.set(selected if selected in names else DEFAULT)
    voice.pack(fill="x", pady=8)
    controls=tk.Frame(root,bg=BG)
    controls.pack(fill="x")
    controls.columnconfigure(1,weight=1)
    sliders={}
    for row,(key,(label,low,high,default)) in enumerate(FIELDS.items()):
        tk.Label(controls,text=label,bg=BG,fg=SUB).grid(row=row,column=0,sticky="w")
        slider=tk.Scale(controls,from_=low,to=high,orient="horizontal",showvalue=False,
                        bg=BG,fg=FG,troughcolor=CARD,activebackground=MINT,highlightthickness=0)
        slider.grid(row=row,column=1,sticky="ew")
        sliders[key]=slider
        readout=tk.Label(controls,width=5,bg=BG,fg=MINT)
        readout.grid(row=row,column=2)
        slider.readout=readout
        slider.configure(command=lambda v,l=readout:l.configure(text=v))
    def load(event=None,reset=False):
        saved={} if reset else speech.settings.get(voice.get(),{})
        for key,s in sliders.items():
            v=saved.get(key,FIELDS[key][-1])
            s.configure(state="normal")
            s.set(v)
            s.readout.configure(text=v)
            if key in ("seed","strength") and not voice.get().startswith(zonos.PREFIX):
                s.configure(state="disabled")
    voice.bind("<<ComboboxSelected>>",load)
    load()
    def values():
        return {k:s.get() for k,s in sliders.items()}
    def save():
        speech.settings[voice.get()]=values()
        speech.settings["selected"]=voice.get()
        try:
            PREFS.write_text(json.dumps(speech.settings,indent=2),encoding="utf8")
            speech.error=""
            save_btn.configure(text="Saved")
            root.after(1200,lambda:save_btn.configure(text="Save default"))
        except OSError as exc:
            speech.error=str(exc)
    def preview():
        speech.stop()
        speech.enqueue("Hello, this is my voice.",voice.get(),**values())
    bar=tk.Frame(root,bg=BG)
    bar.pack(fill="x",pady=6)
    for label,action in (("Preview",preview),("Reset",lambda:load(reset=True)),("Save default",save)):
        save_btn=tk.Button(bar,text=label,command=action,bg=CARD,fg=MINT,relief="flat")
        save_btn.pack(side="left",padx=3)
    draft = tk.Text(root, height=2, wrap="word", font=("Segoe UI", 12), bg=CARD,
                    fg=FG, insertbackground=MINT, relief="flat", padx=8, pady=5)
    draft.pack(fill="x")
    def send(event=None):
        try:
            speech.enqueue(draft.get("1.0", "end-1c"), voice.get(),**values())
            draft.delete("1.0", "end")
        except ValueError as exc:
            speech.error = str(exc)
        return "break"
    draft.bind("<Return>", send)
    draft.bind("<Control-Return>", send)
    def clear():
        speech.stop()
        draft.delete("1.0","end")
        draft.edit_reset()
    tk.Button(bar,text="Clear",command=clear,bg=CARD,fg=MINT,relief="flat").pack(side="left",padx=3)
    reader=client.READER/"SkydiveReader.exe"
    if reader.is_file():
        tk.Button(bar,text="Reader",command=lambda:os.startfile(str(reader)),
                  bg=CARD,fg=MINT,relief="flat").pack(side="left",padx=3)
    draft.bind("<Shift-Return>", lambda e: None)
    root.bind("<Escape>", lambda e: speech.stop())
    for label, action, bg, fg in (("Speak   ↵", send, MINT, ON),
                                  ("Stop   Esc", speech.stop, CARD, FG)):
        tk.Button(root, text=label, command=action, bg=bg, fg=fg, relief="flat",
                  padx=15).pack(side="right", pady=(9, 0), padx=3)
    mini = tk.Toplevel(root)
    mini.withdraw()
    mini.overrideredirect(True)
    mini.attributes("-topmost", True)
    mini.attributes("-transparentcolor", "#010101")
    mini.geometry(f"64x64+{root.winfo_screenwidth()-110}+{root.winfo_screenheight()-160}")
    dot = tk.Canvas(mini,width=64,height=64,bg="#010101",highlightthickness=0)
    dot.pack()
    dot.create_oval(2,2,62,62,fill=BG,outline=CARD,tags="base")
    motion.animate(root,dot,lambda: motion.track is not None)
    def expand():
        mini.withdraw()
        root.deiconify()
        root.lift()
        draft.focus_force()
    def collapse():
        root.withdraw()
        mini.deiconify()
        mini.lift()
    def hide_all():
        mini.withdraw()
        root.withdraw()
    root.collapse, root.expand, root.hide_all = collapse, expand, hide_all
    def press(e):
        dot.origin = e.x_root,e.y_root,mini.winfo_x(),mini.winfo_y()
    def move(e):
        x,y,a,b = dot.origin
        mini.geometry(f"+{max(0,a+e.x_root-x)}+{max(0,b+e.y_root-y)}")
    def release(e):
        x,y,*_ = dot.origin
        if abs(e.x_root-x)+abs(e.y_root-y)<5:
            expand()
    dot.bind("<Button-1>",press)
    dot.bind("<B1-Motion>",move)
    dot.bind("<ButtonRelease-1>",release)
    menu = tk.Menu(mini,tearoff=False)
    def read_clipboard():
        try:
            speech.enqueue(root.clipboard_get(),voice.get(),**values())
        except (ValueError,tk.TclError) as exc:
            speech.error=str(exc)
            expand()
    for label,cmd in [("Open Maistro Lite",expand),("Speak clipboard",read_clipboard),
                      ("Stop",speech.stop),("Hide" if server else "Exit",hide_all if server else root.quit)]:
        menu.add_command(label=label,command=cmd)
    dot.bind("<Button-3>",lambda e:menu.tk_popup(e.x_root,e.y_root))
    if server and getattr(sys,"frozen",False):
        menu.add_command(label="Exit Maistro Lite",command=lambda:setattr(root,"exit_requested",True))
    tk.Button(root,text="Tiny orb",command=collapse,bg=CARD,fg=FG,relief="flat",padx=12).pack(side="left",pady=(9,0))
    root.protocol("WM_DELETE_WINDOW", hide_all if server else root.quit)
    if server:
        tk.Button(root,text="Hide",command=hide_all,bg=CARD,fg=FG,relief="flat").pack(side="left",padx=4)

    last = None
    def refresh():
        nonlocal last
        status.configure(text=speech.status())
        idx=int(time.monotonic()*5)%3
        meter.configure(text=("  .:|:..:|||:..:|:.  "," .:|||:..:|:..:|||:. ","  :|:..:|||||:..:|:  ")[idx]
                        if motion.track else "  . . .  ( o )  . . .")
        if last != speech.current:
            last = speech.current
            caption.configure(state="normal")
            caption.delete("1.0", "end")
            caption.insert("1.0", last or "Type a message below. Press Enter to speak.")
            caption.configure(state="disabled")
    draft.focus_set()
    return refresh


def tool(name, description, **fields):
    schema = dict(type="object", properties=fields, additionalProperties=False)
    if "text" in fields:
        schema["required"] = ["text"]
    return dict(name=name, description=description, inputSchema=schema)


TOOLS = [
    tool("speak", "Queue local Maistro speech. Returns before playback finishes.",
         text=dict(type="string", minLength=1, maxLength=12000), voice=dict(type="string"),
         **{k:dict(type="integer",minimum=v[1],maximum=v[2],description=v[0]) for k,v in FIELDS.items()}),
    tool("show_sphere", "Show the floating Maistro speech composer."),
    tool("hide_sphere", "Hide the composer without stopping speech."),
    tool("stop_speech", "Stop playback and clear this session's queue."),
    tool("speech_status", "Check playback, queue length and errors."),
    tool("list_voices", "List local Windows, Kokoro and Zonos voice names."),
]


def serve(speech, show, hide, incoming, actions=None):
    def read():
        for line in sys.stdin:
            incoming.put(line)
        incoming.put(None)
    threading.Thread(target=read, daemon=True).start()
    actions = actions or dict(speak=speech.enqueue, show_sphere=show, hide_sphere=hide,
                   stop_speech=speech.stop, speech_status=speech.status,
                   list_voices=speech.voices)
    def poll():
        for _ in range(12):
            try:
                line = incoming.get_nowait()
            except queue.Empty:
                break
            if line is None:
                return False
            reply = dict(jsonrpc="2.0", id=None)
            try:
                req = json.loads(line)
                if not isinstance(req, dict) or req.get("jsonrpc") != "2.0":
                    raise ValueError()
                if "id" not in req:
                    continue
                reply["id"] = req["id"]
                method = req["method"]
                params = req.get("params", {})
                if method == "initialize":
                    version = params.get("protocolVersion")
                    if version not in ("2024-11-05", "2025-03-26", "2025-06-18", "2025-11-25"):
                        version = "2025-06-18"
                    reply["result"] = dict(protocolVersion=version, capabilities={"tools": {}},
                                           serverInfo=dict(name="maistro-tts", version="1.0.0"))
                elif method == "tools/list":
                    reply["result"] = dict(tools=TOOLS)
                elif method == "ping":
                    reply["result"] = {}
                elif method == "tools/call":
                    fn = actions[params["name"]]
                    try:
                        value = fn(**params.get("arguments", {}))
                        result = json.dumps(value, ensure_ascii=False) if isinstance(value, list) else value
                        failed = False
                    except (ValueError, TypeError, OSError) as exc:
                        result, failed = str(exc), True
                    reply["result"] = dict(content=[dict(type="text", text=result or (speech.status() if speech else "Ready"))],
                                           isError=failed)
                else:
                    reply["error"] = dict(code=-32601, message="Unknown method")
            except (ValueError, KeyError, TypeError, AttributeError):
                reply["error"] = dict(code=-32602, message="Invalid request or tool arguments")
            print(json.dumps(reply), flush=True)
        return True
    return poll


def main():
    if sys.stdout is not None:
        sys.stdout.reconfigure(encoding="utf-8")
    if sys.stdin is not None:
        sys.stdin.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser()
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--mcp", action="store_true")
    mode.add_argument("--voices", action="store_true")
    mode.add_argument("--say", help="Read text aloud without a window. Use - for stdin.")
    parser.add_argument("--voice")
    for key in FIELDS:
        parser.add_argument("--"+key,type=int)
    mode.add_argument('--orb', action='store_true')
    args = parser.parse_args()
    speech = Speech()
    root = refresh = None

    def show():
        nonlocal root, refresh
        if root is None:
            import tkinter as tk
            root = tk.Tk()
            refresh = panel(root, speech, args.mcp)
        root.collapse() if args.orb or args.mcp else root.expand()

    def hide():
        if root:
            root.hide_all()

    try:
        if args.voices:
            print(*speech.voices(), sep="\n")
        elif args.say is not None:
            speech.enqueue(sys.stdin.read(12001) if args.say == "-" else args.say,
                           args.voice, **{k:getattr(args,k) for k in FIELDS})
            while speech.tick():
                time.sleep(.04)
            if speech.error:
                raise SystemExit(speech.error)
        elif args.mcp:
            poll = serve(speech, show, hide, queue.Queue(maxsize=64))
            while poll():
                speech.tick()
                if root:
                    refresh()
                    root.update()
                time.sleep(.04)
        else:
            show()
            def update():
                speech.tick()
                refresh()
                root.after(60, update)
            update()
            root.mainloop()
    finally:
        speech.stop()
        speech.audio.cool()
        if root:
            root.destroy()


if __name__ == "__main__":
    main()


