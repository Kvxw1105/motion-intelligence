"""Explicit local reproduction of externally authored reference examples.
No network calls. Only execute byte-verified pinned examples on explicit CLI use.
Do not include these source files in the MIE distribution.
"""
import argparse, hashlib
from pathlib import Path

PIN='8aff9c314b5d3d1ff2cd3c47b0ab49bd7b1fc217'
SOURCES={'simple_anim.py':'d253bf8e1c58f5f40a2d2b5dd38cb871a5325393','rain.py':'a87eace6fe07a50116c761c8876e7f65e93d20c7'}


def git_blob(data): return hashlib.sha1(f'blob {len(data)}\0'.encode()+data).hexdigest()


def render_gallery(src,out):
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    from matplotlib.animation import FFMpegWriter
    src=Path(src); out=Path(out)
    texts={}
    for name,sha in SOURCES.items():
        data=(src/name).read_bytes()
        if git_blob(data)!=sha: raise ValueError(f'upstream blob mismatch: {name}')
        texts[name]=data.decode()
    out.mkdir(parents=True,exist_ok=False)
    for name,var in [('simple_anim.py','ani'),('rain.py','animation')]:
        text=texts[name]
        text=text.split('plt.show()',1)[0] if name=='simple_anim.py' else text.replace('plt.show()','')
        ns={}; exec(compile(text,str(src/name),'exec'),ns)
        ns[var].save(out/(Path(name).stem+'.mp4'),writer=FFMpegWriter(fps=25,codec='libx264',extra_args=['-pix_fmt','yuv420p','-crf','17']),dpi=80)
        plt.close('all')


def main():
    p=argparse.ArgumentParser();p.add_argument('verified_source_directory');p.add_argument('--out',required=True);a=p.parse_args();render_gallery(a.verified_source_directory,a.out)
if __name__=='__main__':main()
