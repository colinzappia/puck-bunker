"""Bundle reviewed scouting observations with a time-aligned private MP4."""
import argparse
import base64
from html import escape
import json
import math
from pathlib import Path
import subprocess


def bundle(video, report, output):
    duration = float(subprocess.check_output(['ffprobe','-v','error','-show_entries',
                     'format=duration','-of','csv=p=0',str(video)]))
    if not math.isfinite(duration) or duration<=0:
        raise ValueError('Invalid replay')
    items=[]
    for claim in report['observations']:
        a,b = claim['start'],claim['end']
        if not 0<=a<b<=duration or not claim['text'].strip():
            raise ValueError('Observation needs a valid interval and text')
        items.append(f"""<article><button data-start="{a}" data-end="{b}">▶ {a:.1f}–{b:.1f} s</button>
          <h2>{escape(claim['title'])}</h2><p>{escape(claim['text'])}</p></article>""")
    if not items:
        raise ValueError('No observations supplied')
    title = escape(report['title'])
    with output.open('x') as out:
        out.write(f"""<!doctype html><html lang="en"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>{title}</title>
<style>
*{{box-sizing:border-box}}body{{margin:0;background:#101820;color:#eef2f6;font:16px/1.48 system-ui}}
main{{max-width:1260px;margin:auto;padding:3vw}}header,small{{color:#e4bc81;font-weight:700;letter-spacing:.09em}}
h1{{margin:.25em 0 .6em;font-size:clamp(27px,4vw,54px)}}section{{display:grid;grid-template-columns:1.6fr 1fr;gap:3vw}}
video{{width:100%;border-radius:6px;background:#000}}article{{border-top:1px solid #455361;padding:14px 0}}
h2{{font-size:18px;margin:0 0 10px}}p{{color:#c9d3de;margin:.4em 0}}button{{float:right;background:#e4bc81;color:#101820;
font-weight:bold;padding:7px 10px;border:0;border-radius:4px;cursor:pointer}}aside{{padding:18px;background:#1e2b37;margin-top:15px}}
@media(max-width:850px){{section{{display:block}}article{{margin-top:12px}}}}
</style><main><header>PUCK BUNKER &nbsp; / &nbsp; SCOUTING STUDIO</header><h1>{title}</h1>
<section><div><video playsinline controls src="data:video/mp4;base64,""")
        with video.open('rb') as src:
            while chunk:=src.read(3*65536):
                out.write(base64.b64encode(chunk).decode())
        out.write(f""""></video><aside><small>TRACKING CHECK</small><p>{escape(report['measurement'])}</p></aside>
<p>{escape(report['limits'])}</p></div><div>{''.join(items)}</div></section></main>
<script>
const v=document.querySelector('video');
let stop=null;
document.querySelectorAll('button').forEach(btn=>btn.onclick=()=>{{
  stop=Number(btn.dataset.end);v.currentTime=Number(btn.dataset.start);v.play();
}});
v.ontimeupdate=()=>{{if(stop!==null && v.currentTime>=stop){{v.pause();stop=null;}}}};
</script></html>""")


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    for name in ('video','report','output'):
        parser.add_argument(name,type=Path)
    args=parser.parse_args()
    bundle(args.video,json.loads(args.report.read_text()),args.output)
