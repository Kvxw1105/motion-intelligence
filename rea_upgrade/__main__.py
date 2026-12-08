import argparse,json
from .metrics import compare
from .calibrate import calibrate

def main():
    p=argparse.ArgumentParser(description='rea-video independent upgrade tools'); sub=p.add_subparsers(dest='command',required=True)
    c=sub.add_parser('compare'); c.add_argument('reference'); c.add_argument('candidate'); c.add_argument('--out',required=True); c.add_argument('--hz',type=int,default=5); c.add_argument('--width',type=int,default=320); c.add_argument('--max-seconds',type=float,default=120)
    c=sub.add_parser('calibrate'); c.add_argument('reference'); c.add_argument('spec'); c.add_argument('--rounds',type=int,default=2)
    a=p.parse_args(); r=compare(a.reference,a.candidate,a.out,a.hz,a.width,a.max_seconds) if a.command=='compare' else calibrate(a.reference,a.spec,a.rounds); print(json.dumps({k:v for k,v in r.items() if k!='frames'},indent=2,ensure_ascii=False)); return 0
if __name__=='__main__': raise SystemExit(main())
