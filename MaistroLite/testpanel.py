import tkinter as tk
from tkinter import ttk
import skydive_tts as a
import tempfile
with tempfile.TemporaryDirectory() as d:
    a.PREFS=a.Path(d)/"voices.json"
    s=a.Speech()
    r=tk.Tk()
    a.panel(r,s,False)
    r.update()
    def all_widgets(w):
        for child in w.winfo_children():
            yield child
            yield from all_widgets(child)
    widgets=list(all_widgets(r))
    picker=next(w for w in widgets if isinstance(w,ttk.Combobox))
    print(s.voices()[:3])
    for name in a.zonos.DEFAULTS:
        picker.set(name)
        picker.event_generate("<<ComboboxSelected>>")
        r.update()
        next(w for w in widgets if isinstance(w,tk.Scale)).set(3)
        next(w for w in widgets if isinstance(w,tk.Button) and w["text"] in ("Save default","Saved")).invoke()
        t=a.Speech()
        t.tick=lambda:None
        t.enqueue("Test")
        assert t.pending[0][1][:2]==(name,3)
    print([(ascii(w["text"]),w.winfo_ismapped()) for w in widgets if isinstance(w,tk.Button)])
    r.destroy()
