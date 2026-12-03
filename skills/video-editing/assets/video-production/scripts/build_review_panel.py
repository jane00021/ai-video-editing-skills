"""Build a complete review panel from real, pre-rendered evidence assets."""
import argparse,html,json,os
from pathlib import Path
from urllib.parse import quote
from validate_panel import validate

def build(manifest,output):
    errors=validate(manifest)
    if errors:raise ValueError('\n'.join(errors))
    m=json.loads(Path(manifest).read_text(encoding='utf-8-sig'));root=Path(manifest).resolve().parent;output=Path(output).resolve();output.parent.mkdir(parents=True,exist_ok=True)
    esc=html.escape
    def url(r):
        p=Path(r['path']);p=p if p.is_absolute() else root/p
        return quote(os.path.relpath(p,output.parent).replace('\\','/'),safe='/')+'?v='+r['sha256'][:12]
    def media(r,video=False):
        u=url(r)
        return f'<video controls muted preload="metadata" src="{u}"></video>' if video else f'<img loading="lazy" src="{u}">'
    def section(id,title,content):return f'<section id="{id}"><h2>{title}</h2>{content}</section>'
    body=section('reference','01 · 参考与适配判断',''.join(media(r['asset'],r.get('kind')=='video')+f'<p>{esc(r["observation"])}</p>' for r in m['references']))
    body+=section('palette','02 · 主题色与用途','<div class="swatches">'+''.join(f'<article><i style="background:{esc(p["color"],quote=True)}"></i><b>{esc(p["role"])}</b><code>{esc(p["color"])}</code><p>{esc(p["use"])}</p></article>' for p in m['palette'])+'</div>')
    body+=section('surface','03 · 背景、边缘与真人口播实景',media(m['background']['asset'])+f'<p>{esc(m["background"]["notes"])}</p>'+media(m['talkingExample']['asset'])+f'<p>{esc(m["talkingExample"]["colorUse"])}</p><small>{esc(m["talkingExample"]["scope"])}</small>')
    body+=section('type','04 · 按职责的真实字体样张',''.join(f'<article><h3>{esc(r["label"])}</h3>'+media(r['sample'])+'<p>'+esc(json.dumps(r['style'],ensure_ascii=False))+'</p><small>'+esc(' / '.join(f.get('displayName',f.get('family',Path(f['path']).name)) for f in r['fonts']))+'</small></article>' for r in m['roleSamples']))
    body+=section('motion','05 · 正式基础库原样与换肤动态',''.join(f'<article><h3>{esc(r["label"])} · {esc(r["uid"])}</h3><div class="grid"><div>库内原样'+media(r['original'],True)+'</div><div>本次适配'+media(r['adapted'],True)+'</div></div><p>'+esc(r.get('limitations',''))+'</p></article>' for r in m['motionSamples']))
    body+=section('sound','06 · 声音库与方案',f'<p>{esc(m["sound"]["status"])}</p><p>{esc(m["sound"]["notes"])}</p>')
    body+=section('review','07 · 审核范围与下一步',f'<p>{esc(m["review"]["scope"])}</p><p>{esc(m["review"]["browser"]["notes"])}</p><p>连续观看：{m["review"]["continuousViewing"]}；直接试听：{m["review"]["directListening"]}。</p><p>等待本面板意见，未自动进入一分钟或整片。</p>')
    doc='<!doctype html><html lang="zh"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>'+esc(m['title'])+'</title><style>*{box-sizing:border-box}body{margin:0;background:#f1f4f8;color:#23334a;font:16px/1.8 system-ui}main{max-width:1180px;margin:auto;padding:30px 22px}section,header{padding:24px;background:white;border-radius:16px;margin:20px 0}img,video{width:100%;max-height:760px;object-fit:contain;border-radius:10px}article{padding:18px;border:1px solid #dde4ee;border-radius:12px;margin:14px 0}.grid{display:grid;grid-template-columns:1fr 1fr;gap:20px}.swatches{display:grid;grid-template-columns:repeat(auto-fit,minmax(140px,1fr));gap:12px}.swatches i{display:block;height:64px;border:1px solid #ddd;border-radius:7px}.swatches b,.swatches code{display:block}small{color:#68748a}@media(max-width:700px){.grid{grid-template-columns:1fr}}</style><main><header><h1>'+esc(m['title'])+'</h1><p>参考拆解 → 真实资源落实 → 完整面板审核</p></header>'+body+'</main></html>'
    output.write_text(doc,encoding='utf8');return output

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--manifest',type=Path,required=True);p.add_argument('--output',type=Path,required=True);a=p.parse_args();print(build(a.manifest,a.output))
