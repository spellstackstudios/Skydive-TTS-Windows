"""Offline inference with the locally built ZONOS3 Mini CPU CLI."""
from pathlib import Path
import re
import textwrap
import wave

import os
# Only an explicitly configured local installation can provide native voices.
folder = os.environ.get("MAISTRO_APP") or str(Path.home() / "Maistro" / "AI.Me")
ROOT = Path(folder) if folder else Path(__file__).resolve().parents[1]

BIN=ROOT/'Phase8'/'zonos3-cli.exe'
MODELS=ROOT.parent/'Models/Zyphra/ZONOS3-Mini/gguf'
BACKBONE=MODELS/'backbone-ptq.gguf'
DECODER=MODELS/'zac-keep2.gguf'
PREFIX='Zonos  /  '
DEFAULTS=(PREFIX+'Sakura  ·  English  ·  anime',PREFIX+'Morgana  ·  English  ·  witch')


def voices():
    choices={}
    if not folder or not ROOT.is_absolute() or not all(p.is_file() for p in (BIN,BACKBONE,DECODER)):
        return choices
    for p in sorted((MODELS/'voices').glob('*/*.embedding.npy')):
        parts=p.name.split('_')
        if len(parts)<4:
            continue
        style=parts[1].partition('-')[2].replace('asrm','ASMR')
        label=PREFIX+parts[0]+'  ·  '+p.parent.name
        if style:
            label+='  ·  '+style
        choices[label]=p
    return choices


def chunks(text):
    text=' '.join(text.split())
    # Bound CPU latency and avoid splitting words at arbitrary character positions.
    group=''
    for sentence in re.split(r'(?<=[.!?。！？])\s+',text):
        for part in textwrap.wrap(sentence,width=180,break_on_hyphens=False):
            if group and len(group)+len(part)>=180:
                yield group
                group=''
            group=(group+' '+part).strip()
    if group:
        yield group


RESIDENT=BIN.with_name('zonos3-resident.exe')

def command(name,rate,text,wav):
    rate,seed,strength = rate if isinstance(rate,tuple) else (rate,42,10)
    preset=voices().get(name)
    if not preset:
        raise RuntimeError('Zonos voice unavailable. Choose another voice.')
    args=[str(BIN),str(BACKBONE),'--tts','@stdin',str(wav),
          '--speaker-embedding',str(preset),'--zac',str(DECODER),
          '--max',str(min(640,max(100,50+len(text.encode('utf8'))*3))),'--seed',str(seed)]
    if strength != 10:
        args.extend(['--cfg-scale',str(strength/10)])
    if rate:
        args.extend(['--speaking-rate',str(round(15*2**(rate/16),2))])
    return args

def resident_command(name,rate):
    args=command(name,rate,'','@output.wav')
    args[0]=str(RESIDENT)
    args[3]='@resident'
    return args

def synthesize(launch,name,rate,text,wav):
    launch(command(name,rate,text,wav),text+'\n')
    with wave.open(str(wav),'rb') as f:
        if f.getnframes()<1000 or f.getsampwidth()!=2:
            raise RuntimeError('No usable speech produced. Try a different voice.')

