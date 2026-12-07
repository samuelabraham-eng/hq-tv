import json
import os
import re
import subprocess
import wave
from pathlib import Path
import numpy as np
from imageio_ffmpeg import get_ffmpeg_exe

SR = 48000
ffmpeg = get_ffmpeg_exe()
scenes = json.loads(Path('narration.json').read_text())
takes = Path(os.environ.get('MONDAY_KOKORO_TAKES', 'kokoro'))
kokoro_lines = 0
fallback_lines = 0


def read_take(path):
    raw = subprocess.check_output([
        ffmpeg, '-v', 'error', '-i', str(path), '-ac', '1', '-ar', str(SR), '-f', 'f32le', '-',
    ])
    pcm = np.frombuffer(raw, dtype='<f4')
    buckets = pcm[:len(pcm)//480*480].reshape(-1,480)
    active = np.nonzero(np.max(np.abs(buckets), axis=1)>.006)[0]
    if len(active) == 0 or not np.isfinite(pcm).all():
        raise ValueError(f'No usable speech in {path.name}')
    pcm = pcm[max(0,active[0]*480-1440):min(len(pcm),(active[-1]+1)*480+3500)].copy()
    pcm[-480:] *= np.linspace(1,0,480)
    pcm[:240] *= np.linspace(0,1,240)
    return pcm


speech = []
clock = 0.18
ranges = []
for i, (_, _, lines) in enumerate(scenes):
    start = clock - .14 if i else 0
    captions = []
    for j, line in enumerate(lines):
        aiff = f'voice-{i}-{j}.aiff'
        spoken, _, written = line.partition(' || ')
        spoken = re.sub(r"(?<!\w)’|’(?!\w)", "", spoken.replace("‘", "")).replace("’", "'")
        kokoro_take = takes/f'voice-{i}-{j}.wav'
        try:
            if not kokoro_take.is_file():
                raise FileNotFoundError(kokoro_take)
            pcm = read_take(kokoro_take)
            kokoro_lines += 1
        except (FileNotFoundError, ValueError, subprocess.CalledProcessError):
            subprocess.run(['say','-v','Reed (English (US))','-r','186','-o',aiff,spoken],check=True)
            pcm = read_take(Path(aiff))
            fallback_lines += 1
        speech.append((round(clock*SR),pcm))
        captions.append([clock-.10, written or line])
        clock += len(pcm)/SR + (.22 if j == len(lines)-1 else .12)
    ranges.append([start,captions])
clock += .85
Path('timing.json').write_text(json.dumps({'scenes':ranges,'duration':clock}))
print(f'Synthesized {kokoro_lines} lines with Kokoro and {fallback_lines} with macOS Reed.')
print('Duration in seconds:', round(clock,2))
N = round(clock*SR)
mono = np.zeros(N)
for start,pcm in speech:
    mono[start:start+len(pcm)] += pcm

def write_audio(name,pcm):
    with wave.open(name,'w') as file:
        file.setnchannels(1 if pcm.ndim==1 else pcm.shape[1])
        file.setsampwidth(2)
        file.setframerate(SR)
        file.writeframes((np.clip(pcm,-1,1)*32767).astype('<i2').tobytes())

write_audio('voice.wav',mono)
subprocess.run([ffmpeg,'-y','-loglevel','error','-i','voice.wav','-af','highpass=f=85,acompressor=threshold=0.13:ratio=2.2:attack=5:release=75,loudnorm=I=-16:TP=-2.0:LRA=6','-ac','1','-ar',str(SR),'speech.wav'],check=True)
with wave.open('speech.wav') as file:
    vocal = np.frombuffer(file.readframes(file.getnframes()),dtype='<i2')[:N]/32768.0
music = np.zeros((N,2))
beat = 60/99

def note(start, freq, duration, amp, side, kind='pluck'):
    beg = int(start*SR)
    end = min(N,beg+int(duration*SR))
    if end <= beg:
        return
    t = np.arange(end-beg)/SR
    end_fade = np.minimum(1,(duration-t)*5)
    fundamental = 2*np.pi*t*freq
    if kind == 'pad':
        env = np.minimum(1,t*1.2)*end_fade
        waveform = (np.sin(fundamental)+.16*np.sin(fundamental*2+.15*np.sin(t*3)))/1.16
    else:
        env = np.minimum(1,t*68)*np.exp(-t*3.6)*end_fade
        waveform = (np.sin(fundamental)+.24*np.sin(fundamental*2)*np.exp(-t*2)+.08*np.sin(fundamental*3)*np.exp(-t*6))/1.32
    mixed = waveform*env*amp
    music[beg:end,0] += mixed * (1-side)/2
    music[beg:end,1] += mixed * (side+1)/2

progression = [(55,130.81,164.81,246.94),(43.65,130.81,174.61,220),(65.41,130.81,164.81,246.94),(49,123.47,146.83,220)]
for measure in range(int(clock/(4*beat))+1):
    anchor = measure*4*beat
    root, middle, high, lead = progression[measure%4]
    note(anchor,root,beat*4,.032,0,'pad')
    note(anchor+.12,middle,beat*3.8,.014,-.36,'pad')
    note(anchor+.25,high,beat*3.5,.013,.36,'pad')
    for i,(step,freq) in enumerate([(0,root*4),(1.5,high*2),(2.5,lead*2),(3.5,middle*3)]):
        note(anchor+step*beat,freq,.67,.013 if i else .021,(-1)**i*.3)
for i,hz in enumerate([523.25,659.25,783.99]):
    note(.036+i*.055,hz,.47,.039,i*.35-.35)
for scene,_ in ranges[1:]:
    note(scene,293.66,.32,.023,-.25)
    note(scene+.047,440,.38,.02,.20)
fade = np.minimum(1,(N-np.arange(N))/(SR*.7))
fade_in = np.minimum(1,np.arange(N)/(SR*.018))
mix = (music+vocal[:,None]*.92)*fade[:,None]*fade_in[:,None]
write_audio('mix.wav',mix)
