# SPDX-License-Identifier: OFL-1.1
"""生成可离线使用的可变字体交互样张"""

import argparse
import base64
import html
from pathlib import Path

from blend import axis
from fontTools.ttLib import TTFont

PAGE = """<!doctype html>
<html lang="zh-CN"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>@family · 字重试排</title>
<style>
@font-face{font-family:Demo;src:url(data:font/ttf;base64,@data) format("truetype");font-weight:@lo @hi}
*{box-sizing:border-box}body{background:#f2f4f1;color:#192d34;margin:0;font:16px/1.6 system-ui,sans-serif}
main{max-width:1130px;margin:auto;padding:32px 4vw}header,.row,.tools{display:flex;align-items:center;gap:18px}
header{justify-content:space-between;border-bottom:1px solid #cbd5d1;padding-bottom:16px;color:#17675c}
b{letter-spacing:1px}article{background:white;border-radius:18px;margin:22px 0;padding:24px 4%}
output{font-size:32px;color:#007568;font-variant-numeric:tabular-nums;min-width:3ch}
input{width:100%;accent-color:#007568;cursor:pointer}button{border:1px solid #cddbd4;color:#286055;background:white;padding:7px 14px;border-radius:7px;cursor:pointer}
button:hover,button.active{background:#166859;color:white}nav{display:flex;gap:8px;flex-wrap:wrap}
.demo{font-family:Demo,sans-serif;font-synthesis:none;font-weight:var(--w);overflow-wrap:anywhere}
#sample{font-size:clamp(34px,5.3vw,62px);line-height:1.45;margin:30px 0 10px;outline-color:#47a48b;white-space:pre-wrap}
#more{font-size:clamp(19px,2.6vw,30px);margin-bottom:18px}
small,summary{color:#52716c}.row{padding:13px 0;border-top:1px solid #cedbd3}
.row span{color:#217263;font-variant-numeric:tabular-nums}.row .demo{font-size:clamp(17px,2.5vw,30px)}
details{margin-top:18px}pre{white-space:pre-wrap;font-size:13px}summary{cursor:pointer}
</style>
<main><header><b>@family</b><span>可变字重　@lo – @hi</span></header>
<article><div class="tools"><label for="weight">字重</label><input style="flex:1;min-width:60px" type="range" min="@lo" max="@hi" value="@default" id="weight"><output id="value"></output></div>
<nav></nav>
<div class="demo" id="sample" contenteditable="plaintext-only" spellcheck="false">第3名　李华 LiHua_03</div>
<div class="demo" id="more" contenteditable="plaintext-only" spellcheck="false">提交 833 次 · 通过率 35.29% · 首次 AC 于 17:09:03</div>
<small id="status">正在加载字体…</small></article>
<section></section>
<details><summary>字体来源与许可</summary><pre>@license</pre></details></main>
<script>
const weight=document.querySelector('#weight'), sample=document.querySelector('#sample');
const setWeight=w=>{
weight.value=w;document.querySelector('#value').textContent=w;
document.documentElement.style.setProperty('--w',w);
document.querySelectorAll('button').forEach(b=>b.classList.toggle('active',b.textContent==w));
};
for(const n of [...new Set([300,400,500,600,700,800,900,@hi])].filter(n=>n>=@lo&&n<=@hi)){
 const b=document.createElement('button');b.textContent=n;b.onclick=()=>setWeight(n);
 document.querySelector('nav').append(b);
 const row=document.createElement('div');row.className='row';
 row.innerHTML='<span>'+n+'</span><div class="demo" style="--w:'+n+'"></div>';
 document.querySelector('section').append(row);
}
function update(){document.querySelectorAll('.row .demo').forEach(el=>el.textContent=sample.innerText)}
sample.oninput=update;update();weight.oninput=()=>setWeight(weight.value);setWeight(weight.value);
document.fonts.load('400 48px Demo').then(f=>{
document.querySelector('#status').textContent=f.length?'拖动滑块或点击字重，直接编辑文字即可试排。':'字体加载失败';
}).catch(()=>document.querySelector('#status').textContent='字体加载失败');
</script></html>"""


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("font", type=Path)
    parser.add_argument("licenses", type=Path, nargs="+")
    args = parser.parse_args()
    f = TTFont(args.font)
    a = axis(f)
    notice = [f["name"].getDebugName(0) or ""] + [
        p.read_text(encoding="utf-8") for p in args.licenses
    ]
    page = (
        PAGE.replace("@lo", str(int(a.minValue)))
        .replace("@hi", str(int(a.maxValue)))
        .replace("@default", str(int(a.defaultValue)))
    )
    page = page.replace("@family", html.escape(f["name"].getDebugName(1))).replace(
        "@license", html.escape("\n\n".join(notice))
    )
    target = Path("build") / (args.font.stem.split("[")[0] + ".html")
    target.parent.mkdir(exist_ok=True)
    target.write_text(
        page.replace("@data", base64.b64encode(args.font.read_bytes()).decode()),
        encoding="utf-8",
    )


if __name__ == "__main__":
    main()
