"""Maistro speech bridge. One queue per session, no microphone or network listener."""
import argparse
from collections import deque
import json
import os
import queue
import sys
import threading
import time

os.environ.setdefault("PSExecutionPolicyPreference", "RemoteSigned")
import client
import motion
from plugins import zonos


DEFAULT = "Windows default"
WINDOWS = "Windows default"


class Speech:
    def __init__(self):
        self.audio = client.ReplyAudio()
        self.pending = deque()
        self.current = ""
        self.error = ""
        self.available = None

    def voices(self):
        if self.available is None:
            self.available = [DEFAULT, *zonos.voices()]
            try:
                self.available.extend(client.installed_voices())
            except (OSError, client.sp.SubprocessError, ValueError):
                pass
        return self.available

    def enqueue(self, text, voice=DEFAULT, rate=None):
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
        self.pending.append((text.strip(), (name, speed if rate is None else rate)))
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
    root.title("Skydive TTS")
    root.configure(bg=BG, padx=18, pady=14)
    root.attributes("-topmost", True)
    root.minsize(400, 300)
    root.geometry("465x340")
    top = tk.Frame(root, bg=BG)
    top.pack(fill="x")
    orb = tk.Canvas(top, width=92, height=92, bg=BG, highlightthickness=0)
    orb.pack(side="left")
    orb.face = tk.StringVar(value="orb")
    motion.animate(root, orb, lambda: motion.track is not None)
    tk.Label(top, text="MAISTRO    /    SKYDIVE TTS", font=("Segoe UI", 11, "bold"),
             fg=MINT, bg=BG).pack(anchor="w", pady=(18, 3))
    status = tk.Label(top, fg=SUB, bg=BG, wraplength=280, justify="left")
    status.pack(anchor="w")
    caption = tk.Text(root, height=3, wrap="word", font=("Segoe UI", 13), fg=FG,
                      bg=BG, relief="flat", state="disabled")
    caption.pack(fill="both", expand=True)
    voice = ttk.Combobox(root, state="readonly", values=[DEFAULT])
    voice.current(0)
    voice.configure(postcommand=lambda: voice.configure(values=speech.voices()))
    voice.pack(fill="x", pady=8)
    draft = tk.Text(root, height=2, wrap="word", font=("Segoe UI", 12), bg=CARD,
                    fg=FG, insertbackground=MINT, relief="flat", padx=8, pady=5)
    draft.pack(fill="x")
    def send(event=None):
        try:
            speech.enqueue(draft.get("1.0", "end-1c"), voice.get())
            draft.delete("1.0", "end")
        except ValueError as exc:
            speech.error = str(exc)
        return "break"
    draft.bind("<Return>", send)
    draft.bind("<Shift-Return>", lambda e: None)
    root.bind("<Escape>", lambda e: speech.stop())
    for label, action, bg, fg in (("Speak   ↵", send, MINT, ON),
                                  ("Stop   Esc", speech.stop, CARD, FG)):
        tk.Button(root, text=label, command=action, bg=bg, fg=fg, relief="flat",
                  padx=15).pack(side="right", pady=(9, 0), padx=3)
    root.protocol("WM_DELETE_WINDOW", root.withdraw if server else root.quit)
    last = None
    def refresh():
        nonlocal last
        status.configure(text=speech.status())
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
         rate=dict(type="integer", minimum=-10, maximum=10)),
    tool("show_sphere", "Show the floating Maistro speech composer."),
    tool("hide_sphere", "Hide the composer without stopping speech."),
    tool("stop_speech", "Stop playback and clear this session's queue."),
    tool("speech_status", "Check playback, queue length and errors."),
    tool("list_voices", "List local Windows and Zonos voice names."),
]


def serve(speech, show, hide, incoming):
    def read():
        for line in sys.stdin:
            incoming.put(line)
        incoming.put(None)
    threading.Thread(target=read, daemon=True).start()
    actions = dict(speak=speech.enqueue, show_sphere=show, hide_sphere=hide,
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
                    reply["result"] = dict(content=[dict(type="text", text=result or speech.status())],
                                           isError=failed)
                else:
                    reply["error"] = dict(code=-32601, message="Unknown method")
            except (ValueError, KeyError, TypeError, AttributeError):
                reply["error"] = dict(code=-32602, message="Invalid request or tool arguments")
            print(json.dumps(reply), flush=True)
        return True
    return poll


def main():
    if sys.stdin is not None:
        sys.stdin.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser()
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--mcp", action="store_true")
    mode.add_argument("--voices", action="store_true")
    mode.add_argument("--say", help="Read text aloud without a window. Use - for stdin.")
    parser.add_argument("--voice", default=DEFAULT)
    parser.add_argument("--rate", type=int)
    args = parser.parse_args()
    speech = Speech()
    root = refresh = None

    def show():
        nonlocal root, refresh
        if root is None:
            import tkinter as tk
            root = tk.Tk()
            refresh = panel(root, speech, args.mcp)
        root.deiconify()
        root.lift()

    def hide():
        if root:
            root.withdraw()

    try:
        if args.voices:
            print(*speech.voices(), sep="\n")
        elif args.say is not None:
            speech.enqueue(sys.stdin.read(12001) if args.say == "-" else args.say,
                           args.voice, args.rate)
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
