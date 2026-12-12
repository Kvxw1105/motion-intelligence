"""Procedural stereo dusk score, clock foley and decoded transient audit."""
from __future__ import annotations

import subprocess
import wave
from pathlib import Path

import numpy as np
from scipy.signal import butter, sosfilt

SR = 48000


def compose(beats, fps, path):
    n = int(round(sum(beats) * SR / fps))
    mix = np.zeros((n,2),float)
    rng = np.random.default_rng(613)
    starts = np.r_[0,np.cumsum(beats)]/fps
    def add(start,x,pan):
        k = int(round(start*SR))
        ii = (k+np.arange(len(x))) % n
        mix[ii] += x[:,None]*np.sqrt([(1-pan)/2,(1+pan)/2])
    def harp(start, hz, level, pan, bell=False):
        t = np.arange(3*SR)/SR
        x = np.zeros_like(t)
        ratios = (1,2.005,2.97,4.225,5.501) if bell else (1,2.0008,2.999,4.001,5.003)
        for j,r in enumerate(ratios):
            y = np.sin(2*np.pi*hz*r*t+.013*np.sin(2*np.pi*4.1*t))
            x += y*np.exp(-t*(1.57+.68*j))*(.52**j)
        add(start,level*x*(1-np.exp(-t*134)) * np.minimum(1, (3-t)*20),pan)
    # A quiet open fifth; integer number of cycles closes the audio loop.
    t = np.arange(n)/SR
    for hz,amp in [(110,.045),(165,.029),(220,.021),(329.66667,.013)]:
        y = np.sin(2*np.pi*hz*t+.18*np.sin(2*np.pi*t/(n/SR)))
        add(0,amp*y*(.74 + .24*np.sin(4*np.pi*t/(n/SR))),0)
    for i,(s,e) in enumerate(zip(starts,starts[1:])):
        c = (s+e)/2
        root = (146.832,110,130.813,110)[i]
        harp(s+.04,root,.145,-.21)
        harp(s+(e-s)*.21,root*3,.066,.4)
        harp(s+(e-s)*.316,root*4,.052,-.5)
        harp(c,(587.33,659.255,783.99,880)[i],.24,0,True)
        harp(c+.23,root*3,.089,-.45)
        harp(c+.43,root*4,.057,.43)
        if i==3:
            harp(c+.74,440,.061,-.08)
        # Feather rush and a jaw-harp-like indexed arrest. No downloaded audio.
        t = np.arange(int(.53*SR))/SR
        noise = sosfilt(butter(3,[720,2300],btype='band',fs=SR,output='sos'),
                        rng.normal(size=len(t)))
        add(c-.37,noise*np.sin(t/.53*np.pi)**3*.115,.18)
        t = np.arange(int(.16*SR))/SR
        snap = .22*np.exp(-t*76)*np.sin(2*np.pi*3960*t)
        snap += rng.normal(size=len(t))*.14*np.exp(-t*149)
        snap += np.sin(2*np.pi*(174*t+6*(1-np.exp(-t*40))))*.3*np.exp(-t*32)
        add(c,snap*(1-np.exp(-t*4700)),0)
        add(c+.095,snap*.22,.58)
    mix = .705 * mix/np.max(np.abs(mix))
    with wave.open(str(path),'wb') as out:
        out.setparams((2,2,SR,0,'NONE','not compressed'))
        out.writeframes(np.rint(mix*32767).astype('<i2').tobytes())


def attach(video, wav, final):
    subprocess.run(['ffmpeg','-loglevel','error','-y','-i',str(video),'-i',str(wav),
                    '-c:v','copy','-c:a','aac','-b:a','192k','-movflags','+faststart',
                    str(final)], check=True)


def verify_audio(final, centres, fps, expected_frames):
    data = subprocess.check_output(['ffmpeg','-loglevel','error','-i',str(final),
                                    '-vn','-ar',str(SR),'-ac','2','-f','f32le','-'])
    stereo = np.frombuffer(data,'<f4').reshape(-1,2)
    x = stereo.mean(1)
    if not np.isfinite(x).all() or np.max(np.abs(stereo))>1:
        raise ValueError('invalid or clipped audio')
    y = sosfilt(butter(4,[3770,4170],btype='band',fs=SR,output='sos'),x)
    # Free search over decoded AAC, not just a check of intended cue times.
    block = SR//200
    z = np.sqrt(np.mean(y[:len(y)//block*block].reshape(-1,block)**2,axis=1))
    peaks = []
    for i in np.argsort(-z):
        if all(abs(p-i)>100 for p in peaks):
            peaks.append(int(i))
        if len(peaks)==4:
            break
    errors = np.array(sorted(peaks))*5-np.array(centres)*1000/fps
    duration = len(x)/SR
    if max(abs(errors))>1000/fps or abs(duration-expected_frames/fps)>.03:
        raise ValueError('audio alignment failed')
    return dict(peak_dbfs=round(20*float(np.log10(np.max(abs(stereo)))),2),
                rms_dbfs=round(20*float(np.log10(np.sqrt(np.mean(stereo*stereo)))),2),
                decoded_duration_s=round(duration,5),
                brightest_attack_delta_ms=errors.round(2).tolist())
