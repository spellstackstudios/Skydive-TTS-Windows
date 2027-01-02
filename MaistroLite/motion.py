import math, time, wave, winsound
import look
track = None

def analyse(path):
    with wave.open(str(path)) as wav:
        return range(round(wav.getnframes()*30/wav.getframerate()))

def stop():
    global track
    track=None
    winsound.PlaySound(None,0)

def play(path,owner,token):
    global track
    poses=analyse(path)
    with owner.lock:
        if owner.token is not token: return
        winsound.PlaySound(str(path),winsound.SND_FILENAME|winsound.SND_ASYNC)
        track=(time.monotonic(),poses)
    while owner.token is token and track and time.monotonic()-track[0]<len(poses)/30+.16:
        time.sleep(.015)
    if owner.token is token: stop()

def animate(root,canvas,talking):
    portrait=canvas
    orb_start=time.monotonic()
    def sphere():
        orb_time = (time.monotonic() - orb_start) * 1.2
        speaking = talking()
        portrait.delete("particle")
        ink = "#79edbd" if look.now['theme']=='Midnight mint' else look.color(look.MINT)
        size, n = int(portrait.cget("height"))-4, 22
        step = size / n
        left = max(0, (portrait.winfo_width() - size) / 2)
        lx, ly = math.cos(orb_time * .7), math.sin(orb_time * .5)
        amp = 1.0 if speaking else .35
        for y in range(n):
            for x in range(n):
                dx, dy = (x - n / 2 + .5) / (n / 2), (y - n / 2 + .5) / (n / 2)
                r = math.hypot(dx * .88, dy * 1.02)
                if r > 1: continue
                z = math.sqrt(1 - r * r)
                sh = max(0, .15 + .55 * (dx * lx + dy * ly) + .7 * z) * (.55 + .45 * amp) + .12 * math.sin(x * 1.7 + y * 1.3 + orb_time * 3) * amp
                rad = step * .5 * min(1, max(0, sh))
                if rad > .3:
                    cx, cy = left + (x + .5) * step, (y + .5) * step
                    portrait.create_oval(cx - rad, cy - rad, cx + rad, cy + rad, fill=ink, outline="", tags="particle")


    def tick():
        if canvas.winfo_ismapped():
            sphere()
        root.after(80 if talking() else 350, tick)
    tick()
