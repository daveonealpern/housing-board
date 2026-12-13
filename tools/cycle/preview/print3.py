#!/usr/bin/env python3
"""Turn the round 3 review page (index.html) into fixed letter pages for the PDF -> print3.html."""
import re

s = open('/home/claude/cyclepreview/index.html').read()
head_css = re.search(r'<style>(.*?)</style>', s, re.S).group(1)
body = re.search(r'<main>(.*?)</main>', s, re.S).group(1)
script = re.search(r'<script>(.*?)</script>', s, re.S).group(1)

top = re.search(r'(<div class="kicker">.*?</p>)\s*<div class="today">', body, re.S).group(1)
today = re.search(r'(<div class="today">.*?</div>)\s*<!-- =+ PART 1', body, re.S).group(1)
parts = re.findall(r'(<div class="part">.*?</p></div>)', body, re.S)
secs = re.findall(r'(<section class="ch">.*?</section>)', body, re.S)
src = re.search(r'<div class="src">(.*?)</div>\s*$', body, re.S).group(1)
assert len(parts) == 5 and len(secs) == 10, (len(parts), len(secs))

secs[2] = re.sub(r'<div class="toggle" id="t3">.*?</div>', '', secs[2], flags=re.S)
metro = secs[9]
cut = metro.index('<div class="cards" id="mcards">')
metro_a = metro[:cut] + '</section>'
metro_b = ('<section class="ch"><div class="num">CHART 10, CONTINUED</div><h2>Western markets: prices since 2000</h2>'
           '<p class="q">How does each market today compare with its 2008 bust?</p>' + metro[cut:])

script = script.replace("const H = cfg.h || (phone ? 300 : 390)", "const H = cfg.h || 330")
assert "const H = cfg.h || 330" in script

TOTAL = 15
def page(inner, n):
    return ('<div class="page">' + inner + '<div class="foot"><span><b>COLTON LEE COMMUNITIES</b> &nbsp;Housing Signal Board &middot; Better or worse? The long view and today</span>'
            '<span>Data through November 2026 &middot; Page %d of %d</span></div></div>' % (n, TOTAL))

pages = [
    '<img class="logo" src="lockup.png" alt="Colton Lee Communities">' + top.replace(' Hover or tap a chart to read any month.', '') + today + parts[0].replace('<div class="part">', '<div class="part" style="margin-top:18px">') + '<div class="verdict" id="verdict"></div>',
    '<div class="pk2">PART 1 &middot; THE SCORECARD</div><table class="sc" id="sc"></table><div class="sc-cards" id="scc" style="display:none"></div>',
    '<div class="pk2">PART 1 &middot; THE SCORECARD, CONTINUED</div><table class="sc" id="sc2"></table>',
    parts[1] + secs[0], secs[1], secs[2], secs[3],
    parts[2] + secs[4], secs[5], secs[6],
    parts[3] + secs[7], secs[8],
    parts[4] + metro_a, metro_b,
    '<div class="src" style="margin-top:0;border-top:2px solid #B8823A"><h3>SOURCES AND METHODS</h3>' + src + '</div>',
]
assert len(pages) == TOTAL

SPLIT = """
(function(){ const t = document.getElementById('sc'), t2 = document.getElementById('sc2'), rows = [...t.querySelectorAll('tr')];
  const k = rows.findIndex(r => r.classList.contains('g') && r.textContent.indexOf('STRESS') === 0);
  t2.appendChild(rows[0].cloneNode(true)); rows.slice(k).forEach(r => t2.appendChild(r)); })();
"""
print_css = """
@font-face{font-family:'Cinzel';src:url(fonts/Cinzel.ttf) format('truetype');font-weight:400 900}
@page{size:letter;margin:0}
html,body{margin:0;background:#FAF8F5;-webkit-print-color-adjust:exact;print-color-adjust:exact}
.page{width:8.5in;height:11in;padding:.5in .55in .4in;display:flex;flex-direction:column;break-after:page;overflow:hidden;background:#FAF8F5}
.page:last-child{break-after:auto}
.foot{margin-top:auto;break-inside:avoid;border-top:1px solid #E8E2D9;padding-top:6px;font-size:9.5px;color:#5C707B;display:flex;justify-content:space-between;gap:12px}
.foot b{font-family:Cinzel,Georgia,serif;font-weight:400;letter-spacing:.14em;color:#8E6B2E}
.logo{height:32px;width:auto;display:block;align-self:flex-start;margin:0 0 16px}
h1{font-size:26px;margin:4px 0 8px}.lede{font-size:13px;margin:0 0 14px}
.today{padding:12px 14px}.today li{font-size:12.5px;line-height:1.5;margin:3px 0}.today p{font-size:12.5px}
.part{margin:0 0 4px}.part>.pd{font-size:12.5px}
.pk2{font-family:Cinzel,Georgia,serif;font-size:13px;letter-spacing:.2em;color:#8E6B2E;border-bottom:1px solid #E8E2D9;padding-bottom:6px;margin-bottom:6px}
.verdict{font-size:13px}
section.ch{margin:10px 0 0;padding-top:10px}
h2{font-size:20px}.q{font-size:12.5px;margin:0 0 8px}.legend{font-size:11px;margin:0 0 4px}
.explain{margin:10px 0 0;gap:9px 18px}.explain div{font-size:11.6px;line-height:1.48}.explain b{font-size:10px}.explain .now{padding:8px 10px}
table.sc{font-size:11.5px}table.sc th{font-size:9.5px;padding:5px 5px}table.sc td{padding:6px 5px}
table.sc td.lab small{font-size:10px}td.rng{width:120px}.trk{min-width:100px}td.turn{font-size:11px;max-width:150px}
table.sc tr.g td{padding-top:10px;font-size:11px}
table.mt{font-size:11.3px}table.mt th{font-size:9px;padding:5px 4px}table.mt td{padding:6px 4px}
.cards{gap:10px;grid-template-columns:repeat(3,1fr)}.card{padding:8px 10px 6px}.card h4{font-size:14px}.card .st{font-size:11px}
.src{font-size:11.5px;line-height:1.6}.src h3{font-family:Cinzel,Georgia,serif;font-weight:400;font-size:13px;letter-spacing:.14em;color:#8E6B2E;margin:10px 0 8px}
.tip{display:none!important}
"""
html = ('<!DOCTYPE html>\n<html lang="en"><head><meta charset="utf-8"><title>Better or worse? The long view and today</title><style>' + head_css + print_css +
        '</style></head><body>' + '\n'.join(page(p, i + 1) for i, p in enumerate(pages)) + '<script>' + script + SPLIT + '</script></body></html>')
open('/home/claude/cyclepreview/print3.html', 'w').write(html)
print('pages', len(pages), 'em dashes', html.count('—'))
