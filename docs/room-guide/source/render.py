import argparse
from bisect import bisect_right
from functools import lru_cache
import json
import math
from pathlib import Path
import subprocess

from imageio_ffmpeg import get_ffmpeg_exe
from PIL import Image, ImageDraw, ImageFont, ImageSequence

W, H = 720, 1280
FPS = 24
BG = '#100e0c'
TILE = '#1a1512'
TILE2 = '#211b16'
LINE = '#332b23'
BONE = '#f1ebdf'
MUTED = '#b6a897'
FAINT = '#8a8073'
GOLD = '#d5b681'
GREEN = '#9ab395'
SYSTEM = Path('/System/Library/Fonts')
SOURCE = Path('source.gif')

@lru_cache(maxsize=200)
def font(size, style='d'):
    if style == 's':
        return ImageFont.truetype(str(SYSTEM/'Supplemental/Georgia.ttf'), size)
    if style == 'i':
        return ImageFont.truetype(str(SYSTEM/'Supplemental/Georgia Italic.ttf'), size)
    if style == 'm':
        return ImageFont.truetype(str(SYSTEM/'Menlo.ttc'), size)
    return ImageFont.truetype(str(SYSTEM/'Avenir Next.ttc'), size, index={'d':2,'b':0,'r':5}[style])

def label(d, xy, value, size=20, color=BONE, style='d', anchor='lt'):
    d.text(xy,value,font=font(size,style),fill=color,anchor=anchor)

def wrap(d, value, width, size, style='d'):
    words = value.split()
    lines, buffer = [], ''
    for word in words:
        phrase = f'{buffer} {word}'.strip()
        if buffer and d.textlength(phrase,font=font(size,style)) > width:
            lines.append(buffer)
            buffer = word
        else:
            buffer = phrase
    return [*lines,buffer]

def box(d, coords, fill=TILE, outline=LINE, radius=25, width=2):
    d.rounded_rectangle(coords, radius=radius, fill=fill, outline=outline, width=width)

def pill(d, x, y, value, *, marker=False, color=GOLD, size=17):
    padding = 40 if marker else 16
    width = int(d.textlength(value,font=font(size,'b')))+padding+16
    box(d,(x,y,x+width,y+40),fill=TILE2,radius=20)
    if marker:
        d.ellipse((x+16,y+16,x+23,y+23),fill=color)
    label(d,(x+padding,y+20),value,size,color,'b','lm')
    return width

def arrow(d, a, b, phase=0.0, active=True):
    color = GOLD if active else LINE
    d.line((a,b),fill=color,width=2)
    angle=math.atan2(b[1]-a[1],b[0]-a[0])
    for offset in (-.48,.48):
        d.line((b,(b[0]-10*math.cos(angle+offset),b[1]-10*math.sin(angle+offset))),fill=color,width=2)
    if active:
        progress = (phase*1.05)%1
        cx=a[0]+(b[0]-a[0])*progress
        cy=a[1]+(b[1]-a[1])*progress
        d.ellipse((cx-3,cy-3,cx+3,cy+3),fill=BONE)

def icon(d, name, cx, cy, color):
    x,y=cx,cy
    if name=='mic':
        box(d,(x-8,y-16,x+8,y+8),fill=None,outline=color,radius=8)
        d.arc((x-14,y-12,x+14,y+15),0,180,fill=color,width=2)
        d.line((x,y+15,x,y+21,x-8,y+21,x+8,y+21),fill=color,width=2)
    elif name in ('screen','mac'):
        box(d,(x-19,y-15,x+19,y+10),fill=None,outline=color,radius=4)
        d.line((x,y+11,x,y+17,x-9,y+17,x+9,y+17),fill=color,width=2)
    elif name=='text':
        for i,w in enumerate((30,23,18)):
            d.line((x-15,y-9+i*9,x-15+w,y-9+i*9),fill=color,width=2)
    elif name=='link':
        d.arc((x-17,y-10,x+4,y+10),65,298,fill=color,width=2)
        d.arc((x-4,y-10,x+17,y+10),245,115,fill=color,width=2)
        d.line((x-7,y,x+7,y),fill=color,width=2)
    elif name=='lock':
        d.arc((x-9,y-17,x+9,y+3),180,360,fill=color,width=2)
        box(d,(x-13,y-5,x+13,y+13),fill=None,outline=color,radius=4)
        d.line((x,y+1,x,y+7),fill=color,width=2)
    elif name=='check':
        d.line((x-11,y,x-3,y+8,x+13,y-10),fill=color,width=3)
    elif name=='wave':
        for index, height in enumerate((10,20,30,24,12)):
            xx=x-16+index*8
            d.line((xx,y-height/2,xx,y+height/2),fill=color,width=3)
    else:
        d.line((x-14,y-9,x-22,y,x-14,y+9),fill=color,width=2)
        d.line((x+14,y-9,x+22,y,x+14,y+9),fill=color,width=2)
        d.line((x+4,y-12,x-4,y+12),fill=color,width=2)

def block(d,y,title,subtitle='',glyph='code',active=True, *, x=54, right=666):
    color=GOLD if active else FAINT
    box(d,(x,y,right,y+105),TILE2 if active else TILE,GOLD if active else LINE)
    box(d,(x+18,y+24,x+75,y+81),BG,LINE,17)
    icon(d,glyph,x+46,y+52,color)
    label(d,(x+96,y+22 if subtitle else y+51),title,30,BONE,'b','lt' if subtitle else 'lm')
    if subtitle:
        label(d,(x+97,y+65),subtitle,19,MUTED,'m' if '.' in subtitle or ':' in subtitle else 'r')

def stack(d, rows, t, selected, y=445):
    for j,(title,subtitle,glyph) in enumerate(rows):
        cur=y+j*154
        block(d,cur,title,subtitle,glyph,j==selected)
        if j<len(rows)-1:
            arrow(d,(360,cur+111),(360,cur+146),t,active=(j==selected or j+1==selected))

def caption_card(d,y,path, rows):
    box(d,(54,y,666,y+230),TILE,LINE)
    d.line((77,y+76,643,y+76),fill=LINE,width=2)
    label(d,(80,y+26),path,22,GOLD,'m')
    for j,(line,active) in enumerate(rows):
        label(d,(80,y+102+43*j),line,24,BONE if active else MUTED,'m')

def waveform(d, t, center_y, intensity=1):
    count=49
    for i in range(count):
        x=96+i*11
        edge=math.sin(math.pi*(i+1)/(count+1))**1.38
        signal=.44+.28*math.sin(i*.54-7*t)**2+.28*math.sin(i*.22+3*t)**2
        height=7+intensity*edge*signal*(84+26*math.sin(t*4)**2)
        d.rounded_rectangle((x-2,center_y-height,x+3,center_y+height),radius=3,fill=GOLD if i%4 else BONE)

@lru_cache(maxsize=1)
def footage():
    with Image.open(SOURCE) as gif:
        frames=[(f.convert('RGB'), f.info.get('duration',90)/1000) for f in ImageSequence.Iterator(gif)]
    stops=[]
    clock=0
    for _,span in frames:
        clock+=span
        stops.append(clock)
    return frames,stops

@lru_cache(maxsize=100)
def shot(index, crop, width):
    frame=footage()[0][index][0]
    if crop:
        frame=frame.crop(crop)
    image_height=round(frame.height*width/frame.width)
    return frame.resize((width,image_height),Image.Resampling.LANCZOS)

def screenshot(im,d,index,y,crop=None,heading='ACTUAL BOARD  /  SAMPLE DATA'):
    s=shot(index,crop,592)
    box(d,(54,y,666,y+s.height+75),TILE,LINE,21)
    label(d,(75,y+19),heading,16,GOLD,'b')
    d.line((54,y+48,666,y+48),fill=LINE,width=2)
    im.paste(s,(64,y+51))
    return y+s.height+75

def scene_visual(im,d,n,t,active):
    if n in {0,10,20}:
        if n==0:
            waveform(d,t,512)
            arrow(d,(360,613),(360,650),t)
            screenshot(im,d,0,658,(0,0,1000,449))
        elif n==10:
            waveform(d,t,492)
            block(d,640,'Finances command','router.py','lock',True)
            pill(d,54,804,'VOICE → PRIVATE FINANCES',marker=True)
        else:
            waveform(d,t,596)
            stack(d,[('Watch the scene open','','screen'),('Check what the source returns','','check')],t,active,724)
    elif n==1:
        block(d,440,'Always-on Mac','Host machine','mac')
        d.line((360,545,360,596),fill=GOLD,width=2)
        d.line((190,596,530,596),fill=GOLD,width=2)
        arrow(d,(190,596),(190,628),t,active!=2)
        arrow(d,(530,596),(530,628),t,active==2)
        for j,(x,title,subtitle,glyph) in enumerate(((54,'Samuel HQ','Visible window','screen'),(370,'Monday','Voice helper','mic'))):
            focus=active==j+1
            box(d,(x,640,x+296,834),TILE2 if focus else TILE,GOLD if focus else LINE)
            icon(d,glyph,x+36,683,GOLD if focus else FAINT)
            label(d,(x+22,724),title,31,BONE,'b')
            label(d,(x+23,784),subtitle,21,MUTED,'r')
    elif n==2:
        block(d,435,'Native window','app-bundle/SamuelHQ.swift','screen',active==0)
        d.line((360,540,360,588),fill=LINE,width=2)
        d.line((171,588,487,588),fill=LINE,width=2)
        for j,(x,title,endpoint,glyph) in enumerate(((54,'Page from boardd',':9770','mac'),(370,'Events from Monday',':8765/ws','wave'))):
            focus=active==j+1
            arrow(d,(x+117,626),(x+117,589),t,focus)
            box(d,(x,637,x+296,838),TILE2 if focus else TILE,GOLD if focus else LINE)
            icon(d,glyph,x+36,683,GOLD if focus else FAINT)
            label(d,(x+21,730),title,24,BONE,'b')
            label(d,(x+22,782),endpoint,20,MUTED,'m')
    elif n==3:
        stack(d,[('Capture speech','mic.py + vad.py','mic'),('Transcribe on the Mac','stt.py  /  Parakeet','wave'),('Check the wake phrase','router.py','text')],t,active)
    elif n==4:
        stack(d,[('Listening','Follow-up window','mic'),('Replying','Mic pauses during playback','wave'),('Listening again','Capture resumes','check')],t,active)
    elif n==5:
        block(d,440,'Match a command','router.py','code',active==0)
        d.line((360,545,360,596),fill=GOLD,width=2)
        d.line((190,596,530,596),fill=LINE,width=2)
        for j,(x,title,subtitle,glyph) in enumerate(((54,'Local action','“Close out”','mac'),(370,'Ask Codex','“Make a checklist”','text'))):
            focus=active==j+1
            arrow(d,(x+136,596),(x+136,628),t,focus)
            box(d,(x,640,x+296,834),TILE2 if focus else TILE,GOLD if focus else LINE)
            icon(d,glyph,x+36,683,GOLD if focus else FAINT)
            label(d,(x+22,724),title,31,BONE,'b')
            label(d,(x+23,784),subtitle,21,MUTED,'r')
    elif n==6:
        stack(d,[('ChatGPT sign-in','Signed-in room session','lock'),('Monday on TV','Named conversation in Codex','text'),('Answer on the board','codex-room.js','screen')],t,active)
    elif n==7:
        label(d,(54,439),'VOICE EXAMPLES',20,GOLD,'b')
        box(d,(54,484,666,630),TILE2,GOLD if active==0 else LINE)
        label(d,(79,513),'“Which models can I use?”',33,BONE,'s')
        label(d,(79,569),'“Switch to Terra in fast mode.”',30,MUTED,'s')
        arrow(d,(360,643),(360,710),t,active==1)
        block(d,728,'Automatic speed','Eligible simple turns', 'wave',active==1)
    elif n==8:
        stack(d,[('Skills','How to do the job','text'),('Connectors and MCP','What it can read or do','link'),('Permissions','What this turn is allowed to use','lock')],t,active)
    elif n==9:
        box(d,(54,461,666,734),TILE,LINE)
        icon(d,'lock',94,508,GOLD)
        label(d,(133,490),'Native approval',29,BONE,'b')
        label(d,(75,566),'Read the operation, then choose.',27,MUTED,'r')
        pill(d,75,639,'Allow once',color=GOLD,size=22)
        pill(d,241,639,'Deny',color=MUTED,size=22)
        block(d,767,'Some sign-ins','Continue in Codex','link',active==1)
    elif n==11:
        pill(d,54,414,'EVENT 1   /   room_scene',marker=True)
        frames,stops=footage()
        step=bisect_right(stops,min(stops[16]-.01,t*.77))
        bottom=screenshot(im,d,step,486)
        label(d,(54,bottom+29),'Clock and scene stay visible.',25,MUTED,'r')
    elif n==12:
        pill(d,54,414,'EVENT 2   /   purchases',marker=True)
        stage=0 if active==0 else 1
        if stage==0:
            end=screenshot(im,d,16,485)
        else:
            i=18 if active==1 else 20
            end=screenshot(im,d,i,485,(432,272,990,468))
        if stage:
            block(d,end+25,'Returned rows','Dates, amounts and coverage','check',True)
    elif n==13:
        stack(d,[('Link a card','ChatGPT Finances','link'),('Review room access','Use Approve for me','lock'),('Private result','Out of Saved and room history','check')],t,active)
    elif n==14:
        block(d,422,'No linked card','Connect an account in Finances','link',active==0)
        block(d,548,'Data unavailable','Show source status','text',active==1)
        screenshot(im,d,20,697,(432,272,990,468))
    elif n==15:
        box(d,(54,453,666,596),TILE2,GOLD,25)
        label(d,(77,479),'EXAMPLE PHRASE',17,GOLD,'b')
        label(d,(77,522),'“Show my project deadlines.”',32,BONE,'s')
        arrow(d,(360,613),(360,659),t,active==1)
        block(d,674,'Pick one authorized source','Fields: project, deadline, as-of date','link',active==1)
    elif n==16:
        caption_card(d,434,'monday/daemon/monday/router.py',[('phrase → deadlines action',active==0),('return structured intent',active==0)])
        arrow(d,(360,678),(360,716),t,active==1)
        caption_card(d,729,'monday/daemon/monday/app.py',[('emit room_scene',active==1),('read source → send result',active==1)])
    elif n==17:
        caption_card(d,422,'hq-tv/TV14-board.html',[('scene event → show loading',active==0),('result event → render state',active==1)])
        for j,(y,word,col) in enumerate(((674,'Dated rows',GREEN),(741,'No deadlines',MUTED),(808,'Source error',GOLD))):
            box(d,(54,y,666,y+58),TILE,LINE,radius=14)
            label(d,(77,y+29),word,23,col,'d','lm')
    elif n==18:
        stack(d,[('Test the command','monday/daemon/tests/test_router.py','check'),('Fake socket events','Loading, results and errors','code'),('Reuse the pattern','tests/room_scene_browser.py','screen')],t,active)
    elif n==19:
        stack(d,[('Type, then say it','Use the same request twice','text'),('Voice helper health','127.0.0.1:8765/status','mic'),('Board health','127.0.0.1:9770','screen')],t,active)

def frame(t,narration,timing):
    ranges=timing['scenes']
    idx=bisect_right([r[0] for r in ranges],t)-1
    label_top,title,_=narration[idx]
    start,cues=ranges[idx]
    local=t-start
    p=min(1,local/.32)
    selected=max(0,bisect_right([c[0] for c in cues],t)-1)
    text=cues[selected][1]
    im=Image.new('RGB',(W,H),BG)
    d=ImageDraw.Draw(im)
    d.rectangle((0,0,W,8),fill='#302519')
    d.rectangle((0,0,W*(t/timing['duration']),8),fill=GOLD)
    label(d,(54,66),label_top,19,GOLD,'b')
    d.line((54,113,666,113),fill=LINE,width=2)
    label(d,(54,132),'SAMUEL HQ',15,FAINT,'b')
    label(d,(666,132),'MONDAY',15,FAINT,'b','rt')
    for j,line in enumerate(title.split('\n')):
        size=78 if idx not in {7,20} else 70
        while d.textlength(line,font=font(size,'s'))>610:
            size-=1
        lift=round(15*(1-(1-(1-p)**3)))
        label(d,(52,179+lift+j*85),line,size,BONE if j==0 else GOLD,'s')
    if idx!=20:
        d.line((54,380,666,380),fill=LINE,width=2)
    scene_visual(im,d,idx,local,selected)
    d.rectangle((0,1007,W,H),fill=BG)
    d.line((54,1008,666,1008),fill=LINE,width=2)
    lines=wrap(d,text,573,31)
    size=31
    if len(lines)>3:
        size=29
        lines=wrap(d,text,573,size)
    if len(lines)>3:
        raise ValueError(f'Caption exceeds three lines: {text}')
    d.rounded_rectangle((54,1040,58,1040+39*len(lines)),radius=2,fill=GOLD)
    for j,line in enumerate(lines):
        label(d,(75,1042+j*39),line,size,BONE,'d')
    return im

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('output',type=Path)
    parser.add_argument('--stills',type=Path)
    parser.add_argument('--preview',action='store_true')
    args=parser.parse_args()
    narration=json.loads(Path('narration.json').read_text())
    timing=json.loads(Path('timing.json').read_text())
    assert len(narration)==len(timing['scenes'])
    if args.stills:
        args.stills.mkdir(parents=True,exist_ok=True)
        gallery=Image.new('RGB',(1050,math.ceil(len(narration)/7)*270),TILE)
        for n,(begin,cues) in enumerate(timing['scenes']):
            t=cues[len(cues)//2][0]+.30
            picture=frame(t,narration,timing)
            picture.save(args.stills/f'scene-{n:02}.png')
            tile=picture.resize((144,256),Image.Resampling.LANCZOS)
            gallery.paste(tile,((n%7)*150+3,(n//7)*270+7))
        gallery.save(args.stills/'contact.jpg',quality=91)
    if args.preview:
        return
    chapter_marks = [
        (0, 'From voice to the TV'),
        (1, 'What runs where'),
        (3, 'How speech becomes a command'),
        (5, 'Local controls and Codex'),
        (8, 'Skills, connectors and approvals'),
        (10, 'Follow a Finances request'),
        (15, 'Build a project deadlines command'),
        (18, 'Test and troubleshoot'),
        (20, 'Try it in the room'),
    ]
    ends = [timing['scenes'][i][0] for i, _ in chapter_marks[1:]] + [timing['duration']]
    metadata = [';FFMETADATA1', 'title=How Monday Works']
    for (i, title), end in zip(chapter_marks, ends):
        start = round(timing['scenes'][i][0]*1000)
        metadata.extend(['[CHAPTER]', 'TIMEBASE=1/1000', f'START={start}',
                         f'END={round(end*1000)}', f'title={title}'])
    Path('chapters.ffmeta').write_text('\n'.join(metadata)+'\n')
    encode = [
        get_ffmpeg_exe(), '-y', '-hide_banner', '-loglevel', 'warning',
        '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{W}x{H}', '-r', str(FPS), '-i', '-',
        '-i', 'mix.wav', '-i', 'chapters.ffmeta', '-map', '0:v', '-map', '1:a',
        '-map_metadata', '2', '-map_chapters', '2', '-c:v', 'libx264', '-threads', '5',
        '-preset', 'veryfast', '-crf', '17', '-pix_fmt', 'yuv420p', '-colorspace', 'bt709',
        '-color_primaries', 'bt709', '-color_trc', 'bt709', '-c:a', 'aac', '-b:a', '160k',
        '-movflags', '+faststart', str(args.output),
    ]
    video=subprocess.Popen(encode,stdin=subprocess.PIPE)
    started=-1
    try:
        for j in range(math.ceil(timing['duration']*FPS)):
            current=bisect_right([r[0] for r in timing['scenes']],j/FPS)-1
            if current!=started:
                print(f'Rendering scene {current+1}/{len(narration)}',flush=True)
                started=current
            video.stdin.write(frame(j/FPS,narration,timing).tobytes())
        video.stdin.close()
    except BaseException:
        video.kill()
        raise
    code=video.wait()
    if code:
        raise SystemExit(code)

if __name__=='__main__':
    main()
