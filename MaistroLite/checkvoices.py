from plugins import zonos
import client, wave,tempfile
from pathlib import Path
print(len(zonos.voices()),flush=True)
a=client.ReplyAudio()
try:
    with tempfile.TemporaryDirectory() as folder:
        for i,name in enumerate(zonos.DEFAULTS):
            a.token=object()
            path=Path(folder)/'sample.wav'
            a.render_voice(name,(1,39,11 if i else 10),'Hello, I am ready.',path,a.token)
            client.adjust(path,2,80)
            with wave.open(str(path)) as w:
                print(name,w.getnframes(),flush=True)
            path.unlink()
finally:
    a.cool()
