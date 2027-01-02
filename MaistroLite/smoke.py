import tkinter as tk
import skydive_tts as app
r=tk.Tk()
s=app.Speech()
refresh=app.panel(r,s,False)
r.collapse()
r.update()
m=next(w for w in r.winfo_children() if isinstance(w,tk.Toplevel))
assert m.winfo_ismapped() and not r.winfo_ismapped()
r.after(450,r.quit)
r.mainloop()
assert len(m.winfo_children()[0].find_all())>10
r.expand()
refresh()
r.update()
assert r.winfo_ismapped() and not m.winfo_ismapped()
r.hide_all()
r.destroy()
print("OK")
