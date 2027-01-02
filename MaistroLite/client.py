import os, json, queue, threading, tempfile, subprocess as sp
from pathlib import Path
import motion
ROOT = Path(__file__).resolve().parent
READER = ROOT.parent / 'skydive-local-tts'
HELPER = READER / 'Speech' / 'SkydiveVoice.exe'
KOKORO = ('Maple','Sol','Vale')

def kokoro_render(proc,name,rate,text,path):
    import struct, wave
    data=text.encode('utf8')
    speed=1+rate*(.08 if rate>=0 else .035)
    proc.stdin.write(struct.pack('<ifi',KOKORO.index(name),speed,len(data))+data)
    proc.stdin.flush()
    size=int.from_bytes(proc.stdout.read(4),'little')
    if not 0<size<=32000000 or size%2:
        raise RuntimeError('Kokoro returned no usable audio.')
    pcm=proc.stdout.read(size)
    if len(pcm)!=size:
        raise RuntimeError('Kokoro playback interrupted.')
    with wave.open(str(path),'wb') as out:
        out.setparams((1,2,24000,0,'NONE',''))
        out.writeframes(pcm)
QUIET = sp.CREATE_NO_WINDOW
events = queue.Queue()
interrupt = threading.Event()
lock = threading.Lock()
child = None

VOICES=["Windows","Mute"]
SPEECH=[str(ROOT / "Voice.exe")]

def installed_voices():
    out=sp.run(SPEECH,input=b'{"list":true}',capture_output=True,timeout=12,check=True,creationflags=QUIET)
    return json.loads(out.stdout.decode("utf-8-sig"))


def speech_options():
    return "", 0

def notice(kind, value):
    events.put((kind, value))

class SpeechFeed:
    """One interruptible answer, queued as the model finishes phrases."""
    def __init__(self):
        self.parts=queue.Queue()
        self.pending=self.text=''
        self.sent=False

    def append(self,piece):
        import re
        self.pending+=piece
        self.text+=piece
        while True:
            match=re.search(r'(?<=[.!?。！？])\s+|\n+',self.pending)
            end=match.end() if match else 0
            if not end and len(self.pending)>94:
                end=self.pending.rfind(' ',38,94)
            if end<=0:return
            first,self.pending=self.pending[:end].strip(),self.pending[end:]
            if first:
                self.sent=True
                self.parts.put(first)

    def finish(self):
        if self.pending.strip():self.parts.put(self.pending.strip())
        self.parts.put(None)

    def phrases(self,active):
        while active():
            try:piece=self.parts.get(timeout=.1)
            except queue.Empty:continue
            if piece is None:return
            yield piece

class ReplyAudio:
    """Keep playback independent of the microphone and Codex subprocess."""
    def __init__(self):
        self.synth=None
        self.synth_lock=threading.Lock()
        self.lock = threading.Lock()
        self.process = None
        self.token = None
        self.saying=''
        self.voice_status=''

    def said(self):
        """The words of the latest reply, to recognise them when the microphone hears them."""
        return getattr(self.saying,'text',self.saying)

    def stop(self):
        with self.lock:
            self.token = None
            motion.stop()
            if self.process and self.process.poll() is None:
                if self.process is not self.synth:self.process.terminate()

    def warm(self):
        def prepare():
            from plugins import zonos
            name,rate=speech_options()
            if name.startswith(zonos.PREFIX) and zonos.RESIDENT.is_file():
                try:
                    with self.synth_lock:
                        self.ensure_voice(name,rate)
                except (OSError,RuntimeError):
                    self.cool()
                    self.voice_status='Voice unavailable'
            else:
                self.cool()
                self.voice_status='Windows voice'
        threading.Thread(target=prepare,daemon=True).start()

    def wait_voice(self,p):
        for raw in p.stdout:
            if raw.strip()==b'AIME_READY':return
        raise RuntimeError('Voice worker stopped.')

    def ensure_voice(self,name,rate):
        from plugins import zonos
        key=(name,rate)
        if self.synth and self.synth.poll() is None and self.voice_key==key:return self.synth
        self.cool()
        self.voice_status='Loading voice…'
        with self.lock:
            self.voice_key=key
            self.synth=p=sp.Popen(zonos.resident_command(name,rate),stdin=sp.PIPE,stdout=sp.PIPE,
                                   stderr=sp.DEVNULL,cwd=ROOT,creationflags=QUIET)
        self.wait_voice(p)
        self.voice_status='Voice ready'
        return p

    def render_voice(self,name,rate,piece,wav,token):
        with self.synth_lock:
            if self.token is not token:raise InterruptedError()
            p=self.ensure_voice(name,rate)
            with self.lock:
                if self.token is not token:raise InterruptedError()
                self.process=p
            try:
                p.stdin.write((str(wav)+'\n'+' '.join(piece.split())+'\n').encode('utf8'))
                p.stdin.flush()
                self.wait_voice(p)
                if not wav.exists() or wav.stat().st_size<2000:raise RuntimeError('No audio rendered.')
            finally:
                with self.lock:
                    if self.process is p:self.process=None

    def cool(self):
        with self.lock:
            if self.synth and self.synth.poll() is None: self.synth.terminate()
            self.synth=None
            self.voice_status=''

    def play(self, text, voice, preview=None):
        import re
        self.stop()
        if voice == "Mute":
            return
        self.saying=text
        token = self.token = object()
        def launch(cmd, data=""):
            with self.lock:
                if token is not self.token:
                    raise InterruptedError()
                self.process = proc = sp.Popen(cmd, stdin=sp.PIPE, stdout=sp.PIPE,
                    stderr=sp.STDOUT, cwd=ROOT, creationflags=QUIET)
            output = proc.communicate(data.encode())[0]
            if token is not self.token:raise InterruptedError()
            if proc.returncode and len(cmd)>1 and cmd[0].endswith('zonos3-cli.exe'):
                raise RuntimeError('Zonos synthesis failed. Check Phase 8 model files or choose a Windows voice.')
            if proc.returncode and token is self.token:
                raise RuntimeError(output.decode("utf8","replace")[-300:] or "Audio failed")
        def worker():
            from plugins import zonos
            helper=None
            try:
                name,rate,pitch,volume,seed,strength=preview or (*speech_options(),0,100,42,10)
                neural=name.startswith(zonos.PREFIX)
                if neural:
                    rate=(rate,seed,strength)
                else:
                    self.cool()
                def pieces():
                    source=text.phrases(lambda:self.token is token) if isinstance(text,SpeechFeed) else [text]
                    for phrase in source:
                        clean=re.sub(r"\[([^\]]+)\]\([^)]+\)",r"\1",phrase).replace("**","")
                        if neural or name in KOKORO:yield from zonos.chunks(clean)
                        else:yield from re.findall(r".{1,2000}(?:\s|$)|.{1,2000}", " ".join(clean.split()))
                if voice!="Windows":return
                # Synthesize only one phrase ahead. Never overlap two playbacks.
                playback=None
                errors=[]
                def play_file(path):
                    try:
                        if self.token is token:motion.play(path,self,token)
                    except Exception as exc:errors.append(exc)
                with tempfile.TemporaryDirectory() as folder:
                    try:
                        for i,piece in enumerate(pieces()):
                            if self.token is not token:break
                            wav=Path(folder)/f'voice-{i%2}.wav'
                            if wav.exists():wav.unlink()
                            if name in KOKORO:
                                if helper is None:
                                    with self.lock:
                                        if self.token is not token:raise InterruptedError()
                                        helper=self.process=sp.Popen([str(HELPER),'en' if name=='Vale' else 'en-us'],
                                            cwd=HELPER.parent,stdin=sp.PIPE,stdout=sp.PIPE,
                                            stderr=sp.DEVNULL,creationflags=QUIET)
                                    if int.from_bytes(helper.stdout.read(4),'little')!=24000:
                                        raise RuntimeError('Kokoro could not load. Check the Speech folder.')
                                kokoro_render(helper,name,rate,piece,wav)
                            elif neural:
                                try:
                                    if not zonos.RESIDENT.is_file():raise OSError()
                                    self.render_voice(name,rate,piece,wav,token)
                                except (RuntimeError,OSError,ValueError):
                                    if self.token is not token:raise InterruptedError()
                                    zonos.synthesize(launch,name,rate,piece,wav)
                            else:
                                launch(SPEECH,json.dumps(dict(wav=str(wav),name=name,rate=rate,text=piece)))
                            if pitch or volume != 100:
                                adjust(wav,pitch,volume)
                            if playback:playback.join()
                            if errors:raise errors[0]
                            if self.token is not token:break
                            playback=threading.Thread(target=play_file,args=(wav,),daemon=True)
                            playback.start()
                    finally:
                        if playback:playback.join()
                    if errors:raise errors[0]
            except InterruptedError:
                pass
            except Exception as exc:
                if token is self.token:
                    notice("audio_error",str(exc))
            finally:
                if helper:
                    helper.stdin.close()
                    try: helper.wait(timeout=2)
                    except sp.TimeoutExpired: helper.kill()
                with self.lock:
                    if self.token is token:
                        self.token = None
                        self.process = None
                        notice("state","Ready")
        threading.Thread(target=worker,daemon=True).start()



def adjust(path,pitch,volume):
    import audioop, wave
    with wave.open(str(path),'rb') as src:
        params=src.getparams()
        data=src.readframes(src.getnframes())
    if volume!=100:
        data=audioop.mul(data,params.sampwidth,volume/100)
    if pitch:
        data,_=audioop.ratecv(data,params.sampwidth,params.nchannels,
                             round(params.framerate*2**(pitch/12)),params.framerate,None)
    with wave.open(str(path),'wb') as dst:
        dst.setparams(params)
        dst.writeframes(data)

