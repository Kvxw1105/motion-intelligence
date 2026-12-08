"""Original reusable Pillow recipes; pure absolute-time rendering, no source video input."""
from __future__ import annotations
import argparse, functools, math, os, subprocess, tempfile, wave
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFont
from .director import load, validate
W,H=960,540
FONT=os.environ.get('MIE_FONT','/usr/share/fonts/truetype/lato/Lato-Regular.ttf')
BOLD=os.environ.get('MIE_FONT_BOLD','/usr/share/fonts/truetype/lato/Lato-Bold.ttf')
@functools.lru_cache(maxsize=32)
def font(size,bold=False): return ImageFont.truetype(BOLD if bold else FONT,size)
def mix(a,b,p): return tuple(round(x+(y-x)*p) for x,y in zip(a,b))
def ease(x): x=max(0.,min(1.,x)); return x*x*(3-2*x)
def lerp(a,b,p): return a+(b-a)*p
def rectmix(a,b,p): return tuple(round(lerp(x,y,p)) for x,y in zip(a,b))
def progress(t,a,z): return ease((t-a)/max(.001,z-a))
def text(d,xy,s,size,color,bold=False,anchor='la'): d.text(xy,s,font=font(size,bold),fill=tuple(color),anchor=anchor)
def polyline(d,points,amount,color,width=5):
    count=(len(points)-1)*max(0,min(1,amount)); i=min(len(points)-2,int(count)); p=points[:i+1]+[tuple(lerp(a,b,count-i) for a,b in zip(points[i],points[i+1]))]; d.line(p,fill=tuple(color),width=width,joint='curve');return p[-1]

def draw_scene(theme,seed,expand,trace,pin):
    bg,ink,accent,card,muted=[tuple(theme[k]) for k in ('bg','ink','accent','card','muted')]
    im=Image.new('RGB',(W,H),bg);d=ImageDraw.Draw(im)
    # editorial stationery, stable layout, no full-scene fades
    d.line((48,66,912,66),fill=mix(bg,ink,.22),width=1);text(d,(48,32),theme['brand'],21,ink,True);text(d,(912,35),'CONCEPT / 01',14,muted,anchor='ra')
    text(d,(48,486),'SYSTEMS FOR CLEARER WORK',12,muted,True);text(d,(912,486),'MOTION STUDY 06',12,muted,anchor='ra')
    text(d,(48,107),theme['headline'],39,ink,True)
    text(d,(49,163),theme['tagline'],19,muted)
    # shared visual carrier starts as a small colored rail, expands to a panel.
    a=(48,226,48+round(200*seed),234);b=(48,205,912,459);box=rectmix(a,b,expand)
    if expand<.05: d.rounded_rectangle(a,4,fill=accent);return im
    d.rounded_rectangle(tuple(x+5 for x in box),radius=14,fill=mix(bg,ink,.10));d.rounded_rectangle(box,radius=14,fill=card,outline=mix(card,ink,.14),width=1)
    d.rounded_rectangle((box[0],box[1],min(box[2],box[0]+round(200*seed)),min(box[3],box[1]+8)),4,fill=accent)
    if expand<.94:return im
    text(d,(72,225),'OVERVIEW',12,muted,True);text(d,(888,225),'LIVE / SAMPLE',12,muted,anchor='ra')
    d.line((72,254,888,254),fill=mix(card,ink,.13),width=1)
    text(d,(72,276),theme['label'],17,muted);text(d,(72,303),theme['metric'],48,ink,True)
    text(d,(74,405),'ILLUSTRATIVE DATA',11,muted,True)
    for y in (285,325,365,405):d.line((365,y,880,y),fill=mix(card,ink,.09),width=1)
    pts=[(365+i*84,405-120*v) for i,v in enumerate(theme['series'])]
    if trace>0:
        tip=polyline(d,pts,trace,accent,5); x,y=tip; d.ellipse((x-5,y-5,x+5,y+5),fill=accent)
    if pin>0:
        x,y=pts[-1]; r=round(9+10*pin);d.ellipse((x-r,y-r,x+r,y+r),outline=mix(card,accent,pin),width=2);d.ellipse((x-5,y-5,x+5,y+5),fill=accent)
        label='FOCUS'; x0=round(lerp(min(x-84,820),773,pin)); y0=round(lerp(y-18,264,pin)); d.rounded_rectangle((x0-4,y0-4,x0+82,y0+23),7,fill=mix(card,accent,pin));text(d,(x0+39,y0+1),label,13,mix(accent,card,pin),True,'ma')
    return im

def validate_layout(ir):
    validate(ir)
    sizes={'brand':(21,True,520),'headline':(39,True,864),'tagline':(19,False,864),'label':(17,False,270),'metric':(48,True,270)}
    for k,(size,bold,limit) in sizes.items():
        if font(size,bold).getlength(ir['theme'][k])>limit: raise ValueError(f'text exceeds measured layout: {k}')
    return True

def render_at(ir,t):
    b=ir['beats']; q=[progress(t,x['start'],x['motion_end']) for x in b]; return draw_scene(ir['theme'],*q)

def synth(path,duration,times):
    rate=24000;x=np.zeros(round(duration*rate),dtype=np.float64)
    for i,t in enumerate(times):
        n=min(round(.17*rate),len(x)-round(t*rate));
        if n<=0:continue
        u=np.arange(n)/rate; sig=.15*np.sin(2*np.pi*(440+i*110)*u)*np.exp(-u*24)*np.minimum(1,u/.006);j=round(t*rate);x[j:j+n]+=sig
    with wave.open(str(path),'wb') as w:w.setnchannels(1);w.setsampwidth(2);w.setframerate(rate);w.writeframes((np.clip(x,-1,1)*32767).astype('<i2').tobytes())

def encode(path,duration,render,times,fps=24):
    path=Path(path);path.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory() as td:
        wav=Path(td)/'cue.wav';synth(wav,duration,times)
        cmd=['ffmpeg','-nostdin','-v','error','-y','-f','rawvideo','-pix_fmt','rgb24','-s',f'{W}x{H}','-r',str(fps),'-i','pipe:0','-i',str(wav),'-c:v','libx264','-threads','2','-pix_fmt','yuv420p','-crf','18','-c:a','aac','-b:a','96k','-shortest','-movflags','+faststart',str(path)]
        p=subprocess.Popen(cmd,stdin=subprocess.PIPE)
        try:
            for i in range(round(duration*fps)):p.stdin.write(render(i/fps).tobytes())
            p.stdin.close();
            if p.wait(timeout=30):raise RuntimeError('encode failed')
        finally:
            if p.poll() is None:p.kill();p.wait()

def main():
    p=argparse.ArgumentParser();p.add_argument('director');p.add_argument('-o','--out',required=True);a=p.parse_args();ir=load(a.director);validate_layout(ir);encode(a.out,ir['duration'],lambda t:render_at(ir,t),[b['start'] for b in ir['beats'][1:]])
if __name__=='__main__':main()
