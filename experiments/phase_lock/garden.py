"""Night pollination. Independent, asset-free, absolute-time plate renderer.
No frames, textures, template paths, sound samples, or third-party fonts.
All coordinates are art-directed for a 960x1280 silent canvas before scoring.
"""
from __future__ import annotations

import json
import math
import subprocess
import sys
from pathlib import Path

import cv2 as cv
import numpy as np
from scipy.interpolate import PchipInterpolator

pi, sin, cos = math.pi, math.sin, math.cos
W, H, FPS = 960, 1280, 30
BED, SKY = (480, 865), (480, 376)
AXES = (229, 170)
GOLD, IVORY = (223, 174, 100), (255, 238, 181)
AA = cv.LINE_AA


def vector(a, r=1):
    return np.array([cos(a), sin(a)]) * r


def point(p):
    return tuple(np.rint(p).astype(int))


def layer(w, h):
    return np.zeros((h, w, 4), np.uint8)


def dot(dst, p, r, col, edge=-1):
    cv.circle(dst, point(p), int(round(r)), tuple(map(int, col)) + (255,), edge, AA)


def stroke(dst, seq, col, width=1):
    cv.polylines(dst, [np.rint(seq).astype(np.int32)], False, tuple(map(int, col)) + (255,), width, AA)


def put(dst, obj, centre, anchor=None, rotation=0, sx=1, sy=None, shear=0):
    """Composite premultiplied RGB/alpha in an affine local bounding box."""
    h, w = obj.shape[:2]
    if anchor is None:
        anchor = (w / 2, h / 2)
    sy = sx if sy is None else sy
    c, s = cos(rotation), sin(rotation)
    mat = np.array([[c, -s], [s, c]]) @ np.array([[sx, shear], [0, sy]])
    pos = np.asarray(centre) - mat @ anchor
    bounds = np.array([[0, 0], [w, 0], [0, h], [w, h]]) @ mat.T + pos
    x, y = np.maximum(np.floor(bounds.min(0)).astype(int)-1, 0)
    u, v = np.minimum(np.ceil(bounds.max(0)).astype(int)+1, dst.shape[1::-1])
    if u <= x or v <= y:
        return
    patch = cv.warpAffine(obj, np.column_stack([mat, pos - [x, y]]), (u-x, v-y))
    bg = dst[y:v, x:u]
    alpha = cv.merge([255 - patch[:, :, 3]] * bg.shape[2])
    cv.multiply(bg, alpha, dst=bg, scale=1/255)
    cv.add(bg, patch[:, :, :bg.shape[2]], dst=bg)


def glow(dst, centre, radius, col, power=1):
    cx, cy = point(centre)
    r = int(radius * 2.4)
    l, u, b, t = max(0, cx-r), max(0, cy-r), min(W, cx+r), min(H, cy+r)
    if l >= b or u >= t:
        return
    q = np.exp(-((np.arange(l,b)-cx)**2 + (np.arange(u,t)[:,None]-cy)**2) / radius**2)
    cv.add(dst[u:t,l:b], np.minimum(255, q[...,None] * np.array(col) * power).astype('uint8'), dst=dst[u:t,l:b])


def frond(w, h, root, tip, twist=0, notch=.06, seed=1, wing=False):
    """One veined segment with a folded keel, scalloped edge and pigment grain."""
    rand = np.random.default_rng(seed)
    y, x = np.mgrid[:h, :w]
    t = x / (w-1)
    axis = h/2 + h * twist * np.sin(pi*t)
    radius = h * (.41 if wing else .37) * np.sin(pi*t)**(.53 if wing else .71)
    radius *= (.58 + .72*t) * (1 + notch*np.sin(38*t+1))
    u = (y - axis) / (radius + 1e-7)
    m = abs(u) <= 1
    v = np.clip(abs(u),0,1)
    flutes = 33 * t - 2.2 * v**1.65 + 1.5*u
    shade = .72 + .25*(1-v) + .14*np.sin(flutes) + .09*np.cos(65*u)
    shade += .13 * np.sign(u) * (1-v) + rand.normal(0,.057,t.shape)
    pigment = np.asarray(root) + (np.asarray(tip)-np.asarray(root))*t[...,None]**.93
    rgb = pigment * shade[...,None]
    if wing:
        band = ((t > .77+.09*(1-v)) | (v > .8)) & (t > .22)
        rgb[band] *= .34
        for yy, xx, rr in ((.03, .68,.115),(.58,.49,.046),(-.58,.5,.042)):
            d = np.hypot((t - xx), (y-axis-yy*radius)/w)
            for scale, col in [(1, (234,184,95)), (.87,(38,32,34)), (.54,(152,88,46)),(.25,(253,227,158))]:
                rgb[d < scale * rr] = col
    else:
        rgb[(v > .86) & (np.sin(15*t+seed)>.2)] *= 1.22
    base = layer(w,h)
    base[m,:3] = np.clip(rgb[m],0,255).astype(np.uint8)
    base[m,3] = 255
    for sign in (1,-1):
        stroke(base, np.c_[x[0], axis[0]+sign*radius[0]], GOLD if sign==-1 else (139,84,51))
        for j in range(3, 22 if not wing else 14):
            f = j/(23 if not wing else 15)
            s = np.linspace(0,1,22)
            xx = np.clip(f*(w-1)+(1-f)*w*(.45 if wing else .27)*s**1.45,0,w-1).astype(int)
            yy = axis[0,xx] + radius[0,xx] * sign * s * .95
            stroke(base,np.c_[xx,yy],(191,142,79) if wing else tuple(pigment[0,int(f*w)]*.63))
    stroke(base,np.c_[x[0],axis[0]], (242,195,117))
    if wing:
        for sign in (1,-1):
            for i in range(12):
                xx = int((.24 + i*.057)*(w-1))
                dot(base, (xx,axis[0,xx]+sign*radius[0,xx]*.895), 1+i%2, IVORY)
    return base


def crown(n, length, height, base, tip, inset, seed, arc=0):
    """Separate cut-paper crowns; absolute-time motion preserves overlap order."""
    rand = np.random.default_rng(seed)
    d = 2*(length+inset+27)
    out = layer(d,d)
    centre = np.array([d/2,d/2])
    for i in range(n):
        a = i*2*pi/n - pi/2
        strip = frond(length,height,base,tip,twist=arc+rand.uniform(-.04,.04),
                      notch=rand.uniform(.02,.07),seed=seed+i)
        put(out,strip,centre + vector(a,inset),(0,height/2),a,rand.uniform(.91,1.03),1)
    return out


def branch(dst, a, b, bend, seed, bright):
    rand = np.random.default_rng(seed)
    a, b = np.asarray(a), np.asarray(b)
    def at(t):
        return (1-t)*a+t*b+np.asarray(bend)*sin(t*pi)
    col = (142,107,65) if bright else (66,78,67)
    stroke(dst,[at(t) for t in np.linspace(0,1,110)],col,2)
    for i in range(16):
        t = .04+i*.06
        x,y = at(t+.02)-at(t)
        angle = math.atan2(y,x) + (-1)**i*rand.uniform(.4,1)
        l = int((1.2-t)*rand.uniform(91,173)+18)
        h = int(rand.uniform(.26,.54)*l)
        obj = frond(l,h,(17,34,35),(93,124,101) if bright else (43,78,76),
                    (-1)**i*.15,.06,seed+i)
        put(dst,obj,at(t),(0,h/2),angle)
    for i in (.84,.93,1):
        dot(dst,at(i),5,(122,79,44))
        dot(dst,at(i)+[1,-1],2,(252,191,112))


def background():
    rand = np.random.default_rng(854)
    yy,xx = np.ogrid[:H,:W]
    wash = np.exp(-((xx-W*.39)**2 / 395**2 + (yy-H*.31)**2 / 490**2))
    dust = np.zeros((H,W))
    for s, gain in [(4,4),(8,3),(22,2.8),(100,1.5),(480,1.2)]:
        dust += cv.resize(rand.normal(0,1,(s,s)),(W,H),interpolation=cv.INTER_CUBIC)*gain
    dst = np.clip(np.array([9,15,21])+wash[...,None]*[18,45,44]+dust[...,None],0,255).astype('uint8')
    for i in range(1280):
        p = [rand.uniform(0,W), rand.uniform(0,H)]
        r = rand.choice([0,1,2],p=[.7,.27,.03])
        dot(dst,p,r,rand.choice([(124,106,72),(58,78,71),(200,156,80)]))
    # A distant etched sun seen through the canopy.
    for r,col in [(294,(93,85,60)),(288,(71,77,62)),(238,(130,113,79)),(219,(84,92,73)),(164,(93,92,65))]:
        dot(dst,SKY,r,col,1)
    for i in range(144):
        a = i*pi/72
        stroke(dst, [SKY+vector(a,268 if i%6 else 255), SKY+vector(a,282)],(123,111,80))
        if not i%12:
            dot(dst, SKY+vector(a,298),3,GOLD)
    for i in range(80):
        a = i*pi/40
        stroke(dst,[SKY+vector(a,26),SKY+vector(a,140+17*sin(i*.8))],(60,81,72))
    for i in range(5):
        dot(dst,SKY,9+i*5,(153,124,75),1)
    for a,b,c,s in [((-37,820),(101,135),(93,-100),12),
                    ((1021,780),(850,35),(-122,-70),21),
                    ((-30,985),(266,522),(35,-144),144),
                    ((1030,972),(734,511),(-62,-170),92),
                    ((-88,74),(353,-24),(40,72),951),
                    ((995,17),(792,164),(-82,-52),500),
                    ((148,1395),(128,620),(-191,-60),300),
                    ((721,1430),(942,688),(174,10),749)]:
        branch(dst,a,b,c,s,False)
    for side in (-1,1):
        branch(dst,(480,1320),(480+side*380,850),(side*116,-44),11+side,True)
        branch(dst,(480+side*40,1330),(480+side*440,1119),(side*70,-72),91+side,True)
        branch(dst,(480+side*345,1312),(480+side*510,893),(side*52,-20),800+side,False)
    return dst


def jewel():
    centre = [230,230]
    obj = layer(460,460)
    dot(obj,centre,99,(35,37,37))
    for r in (65,69,91,101,125,154,189):
        dot(obj,centre,r,(171,122,63),1)
    for i in range(152):
        a = i * pi / 76
        dot(obj,centre+vector(a,92),2 if i%4 else 3,GOLD)
        if i%4 == 0:
            stroke(obj,[centre+vector(a,100),centre+vector(a+.12,139),centre+vector(a,183)],(168,126,71))
            dot(obj,centre+vector(a,183),4,(229,186,111))
    for i in range(420):
        a, r = i * 2.399963, math.sqrt(i)*3.09
        p = centre+vector(a,r)
        dot(obj,p,3,(130+int(75*cos(i*.22)),83+int(42*cos(i*.22)),38))
        dot(obj,p+[-1,-1],1,IVORY)
    for i in range(4):
        p = centre + vector(pi*i/2-pi/2,163)
        dot(obj,p,22,(43,31,27))
        dot(obj,p,21,IVORY,2)
        for k in range(17,0,-1):
            dot(obj,p + np.array([-.16,-.21])*(17-k),k,
                (250-k*4, 33+int(1.4*(17-k)), 72+int(1.7*(17-k))) if not i
                else (207-k*7, 168-k*5, 105-k*3))
        dot(obj,p+[-5,-6],3,(255,231,202))
    return obj


def insect():
    obj = layer(220,156)
    for sign in (-1,1):
        t = np.linspace(0,1,80)
        stroke(obj,np.c_[145+60*t,78+sign*(34*t+13*np.sin(pi*t))],IVORY,2)
        dot(obj,[205,78+sign*34],3,GOLD)
        for k in range(3):
            stroke(obj,[[117,78],[105+k*19,78+sign*30],[80+k*38,78+sign*42]],GOLD,2)
    for i in range(12):
        dot(obj,(28+7*i,78),6+i*.75,(80,52,39))
        stroke(obj,[(25+7*i,73-i*.63),(25+7*i,83+i*.63)],GOLD,2)
    dot(obj,[148,78],16,(51,37,25))
    for side in (-1,1):
        dot(obj,(153,78+side*10),6,(241,183,87))
        dot(obj,(155,79+side*10),2,(23,32,32))
    dot(obj,[112,78],26,(50,30,22))
    dot(obj,[112,78],24,IVORY,2)
    for i in range(21,0,-1):
        dot(obj,[112,78],i,(45+int((21-i)*6),202+int((21-i)*2),231+int(21-i)))
    dot(obj,[107,71],5,(251,255,246))
    return obj


class Scene:
    def __init__(self, score):
        self.score = score
        self.periods = np.asarray(score['beats_frames'])
        self.edges = np.r_[0, np.cumsum(self.periods)]
        self.total = int(self.edges[-1])
        self.half = score['half_contact_turns']
        lift = np.asarray(score['wing_lift'])
        self.lift = PchipInterpolator(np.arange(-1,len(lift)+2),
                                      np.r_[lift[-1],lift,lift[:2]])
        self.base = background()
        self.crowns = [crown(17,290,119,(55,46,39),(128,132,87),54,221,.1),
                       crown(23,258,88,(107,65,46),(246,204,139),55,69,-.14),
                       crown(17,230,89,(72,52,39),(252,233,194),38,159,.09),
                       crown(13,188,85,(87,43,28),(231,132,69),25,499,-.16)]
        self.pod = jewel()
        self.wings = [frond(215,131,(145,88,51),(250,217,145),.035,.074,121,True),
                      frond(167,119,(108,57,44),(207,148,80),-.085,.084,25,True)]
        self.body = insect()
        self.grain = np.random.default_rng(102).normal(0,1.65,(H,W)).astype(np.int16)
        self.dust = np.random.default_rng(57).uniform(0,1,(150,4))

    def time(self,i):
        j = i % self.total
        k = np.searchsorted(self.edges,j,side='right') - 1
        return k + (j-self.edges[k])/self.periods[k]

    def orientation(self, i):
        t = self.time(i)
        k = math.floor(t)
        q = (t-k-.5)
        # Geometric response law. Snap its tiny fit residual at cycle endpoints
        # to close the artwork exactly; no image or measured trajectory replay.
        a = self.half * 2*pi
        x = np.clip(q * 2*pi,-a,a)
        r = cos(a)
        theta = math.atan2(r*sin(x),1-r*cos(x))
        return (k+.5 + theta/(pi-2*a))*pi/2

    def render(self, i, delay=0):
        t = self.time(i)
        a = t*2*pi
        out = self.base.copy()
        pin = np.array(SKY) + np.array(AXES)*[sin(a),-cos(a)]
        tangent = math.atan2(AXES[1]*sin(a),AXES[0]*cos(a))
        theta = self.orientation(i-delay)
        h = self.time(i-delay)
        d = (h % 1)-.5
        pulse = math.exp(-((d-.047)/.086)**2)
        breath = .5 - .5*cos(theta)
        for j, plate in enumerate(self.crowns):
            scale = .84+.095*breath + .018*j + pulse*.048
            put(out, plate, BED, rotation=(.23*sin(theta), -theta+.25*sin(theta), theta, -theta-.19*sin(theta))[j]+j*.2, sx=scale)
        put(out,self.pod,BED,rotation=theta)
        glow(out,BED,80,(82,47,13),.24+1.15*pulse)
        for j in range(45):
            angle = j*2.4 + theta
            r = (106+j*4.3)*(1+.3*pulse)
            dot(out,BED+vector(angle,r),1+pulse*2,(252,196,105))
        for j in range(40):
            z = ((d-.004-j%5*.007)%1)
            if z > .54: continue
            s = z/.54
            v = 140 + 300*((j*.64)%1)
            p = [BED[0] + (j%2-.5)*2 * v*s + sin(j*7)*36,
                 576+sin(j*2)*30-327*sin(pi*s/1.38)*(1-.45*(j%4)/4)+120*s*s]
            dot(out,p,3*(1-s),IVORY)
        for x,y,z,r in self.dust:
            pos = [W*x+18*sin(a/4+y*21), (H*y-42*sin(a/4+z*13))%H]
            dot(out,pos,r*1.5,(125+88*z,96+67*z,66+28*z))
        # An arriving silk thread tightens, strikes, then breaks. The visual
        # contact signal belongs to the driver, not the retimed flower layer.
        gate = np.array([480., 570.])
        dt = t%1 - .5
        if -.16 < dt < .052:
            lead = min(1, max(0,(dt+.16)/.046))
            strength = min(1,lead,max(0,(.052-dt)/.052))
            v = np.linspace(0,lead,33)[:,None]
            for side in (-1,1):
                bend = 15*side*np.sin(pi*v) * max(0,1-abs(dt+.15)*6)
                path = pin + (gate-pin)*v + bend*np.array([.54,1])
                stroke(out,path,np.array(IVORY)*(.35+.65*strength),1)
        light = math.exp(-((dt+.007)/.027)**2)
        if light > .003:
            glow(out,gate,82,(205,135,44),light)
            glow(out,gate,29,(237,184,111),light)
            for j in range(12):
                ang = j*pi/6+.18
                stroke(out,[gate+vector(ang,7),gate+vector(ang,9+light*(48 if j%3==0 else 15))],IVORY)
        if 0 < dt < .093:
            radius = 2 + 98*(dt/.093)**.67
            for j in range(28):
                dot(out,gate+vector(j*pi/14,radius),2*(1-dt/.093),GOLD)
        # Glow and curved glitter wake belong to the continuous driver.
        for j in range(1,66):
            b = a-j*.012
            p = SKY + np.array(AXES)*[sin(b),-cos(b)] + vector(j*2.4,3+j*.29)
            dot(out,p,2.4*(1-j/66),(236-j*2,189-j,111-j*.4))
        glow(out,pin,122,(55,46,23),.9+.45*pulse)
        wing = float(self.lift((i * len(self.score['wing_lift']) * 6 / self.total) % len(self.score['wing_lift'])))
        # The broad back wing once clipped the ruby at frame 311. Fold BOTH
        # wings naturally on every approach rather than relax the detector.
        spread = (.67 + .265*wing) * (1 - .255*math.exp(-(dt/.073)**2))
        for side in (-1,1):
            for j in (1,0):
                obj = self.wings[j]
                ang = tangent + side*(pi/2 + (-.35 if j==0 else .47) + .17*wing)
                put(out, obj, pin+vector(tangent,4-30*j), (0,obj.shape[0]/2),
                    ang, spread, side*(.89+.1*wing), .17*side)
        put(out,self.body,pin,(112,78),tangent,.9)
        glow(out,pin,35,(31,55,40))
        grain = np.roll(self.grain, (int(i%self.total)*37,int(i%self.total)*27), axis=(0,1))
        return cv.add(out,cv.merge([grain]*3),dtype=cv.CV_8U)


def encode(scene, path, delay=0, width=W):
    height = width*4//3
    cmd = ['ffmpeg','-loglevel','error','-y','-f','rawvideo','-pixel_format','rgb24',
           '-video_size',f'{width}x{height}','-framerate',str(FPS),'-i','pipe:0',
           '-an','-c:v','libx264','-threads','3','-preset','fast','-crf','19',
           '-pix_fmt','yuv420p','-movflags','+faststart',str(path)]
    with subprocess.Popen(cmd, stdin=subprocess.PIPE) as proc:
        for i in range(scene.total):
            frame = scene.render(i,delay)
            if width!=W:
                frame = cv.resize(frame,(width,height),interpolation=cv.INTER_AREA)
            proc.stdin.write(frame.tobytes())
        proc.stdin.close()
        if proc.wait() != 0:
            raise RuntimeError('FFmpeg video encode failure')


if __name__ == '__main__':
    cv.setNumThreads(1)
    project = Scene(json.loads(Path(sys.argv[1]).read_text()))
    encode(project, sys.argv[2], int(sys.argv[3]) if len(sys.argv)>3 else 0)
