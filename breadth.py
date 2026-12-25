"""第二頁：加權指數 K 線 + 全市場站上 20/60/240 日均線比例。"""
import json, os
from datetime import date
import trend

MAS = (20, 60, 240)

def index_history(get_json, sleep, today, months=20):
    """向證交所逐月抓加權指數開高低收。"""
    out = {}
    y, m = today.year, today.month
    for _ in range(months):
        j = get_json("https://www.twse.com.tw/rwd/zh/TAIEX/MI_5MINS_HIST",
                     {"date": f"{y}{m:02d}01", "response": "json"})
        for row in j.get("data") or []:
            ry, rm, rd = str(row[0]).strip().split("/")   # 民國年
            d = date(int(ry) + 1911, int(rm), int(rd)).isoformat()
            out[d] = [float(str(v).replace(",", "")) for v in row[1:5]]
        sleep(6)
        y, m = (y, m - 1) if m > 1 else (y - 1, 12)
    return out

def compute(cache, index, show):
    idays = sorted(index)
    close = [index[d][3] for d in idays]
    ma = {n: [sum(close[i-n+1:i+1]) / n if i >= n-1 else None for i in range(len(close))] for n in MAS}
    sdays = sorted(k for k, v in cache.items() if v)
    pct = {}
    for i in range(max(0, len(sdays) - show), len(sdays)):
        row = {}
        for n in MAS:
            if i < n - 1:
                continue
            win = [cache[k] for k in sdays[i-n+1:i+1]]
            total = above = 0
            for code, price in win[-1].items():
                px = [w.get(code) for w in win]
                if None in px:
                    continue                          # 不補值
                total += 1
                above += price > sum(px) / n + 1e-9
            if total:
                row[n] = (round(100 * above / total, 2), total)
        pct[sdays[i]] = row
    rows = []
    for i in range(max(0, len(idays) - show), len(idays)):
        d = idays[i]
        o, h, l, c = index[d]
        r = dict(d=d, o=o, h=h, l=l, c=c, cross=[], tags=[])
        for n in MAS:
            r[f"ma{n}"] = round(ma[n][i], 2) if ma[n][i] else None
            v = pct.get(d, {}).get(n)
            r[f"p{n}"], r[f"n{n}"] = v if v else (None, None)
            if i and ma[n][i-1] and (close[i] > ma[n][i]) != (close[i-1] > ma[n][i-1]):
                r["cross"].append([n, 1 if close[i] > ma[n][i] else -1])
        for a, b in ((20, 60), (20, 240)):
            if i and ma[a][i-1] and ma[b][i-1] and (ma[a][i] > ma[b][i]) != (ma[a][i-1] > ma[b][i-1]):
                r["tags"].append([f"{a}×{b}{'↑' if ma[a][i] > ma[b][i] else '↓'}", ma[a][i]])
        rows.append(r)
    for month in sorted({r["d"][:7] for r in rows}):
        group = [r for r in rows if r["d"].startswith(month)]
        max(group, key=lambda r: r["h"])["mh"] = 1
        min(group, key=lambda r: r["l"])["ml"] = 1
    return rows

PAGE = """<!DOCTYPE html>
<html lang="zh-Hant"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>台股市場寬度</title>
<script src="https://cdn.jsdelivr.net/npm/chart.js@4.4.1/dist/chart.umd.min.js"></script>
<style>
body{font-family:system-ui,"Noto Sans TC",sans-serif;max-width:1300px;margin:0 auto;padding:16px;color:#1c2333}
h1{font-size:1.35rem}h2{font-size:1rem;margin:28px 0 8px}.s{overflow-x:auto}.c{position:relative;min-width:900px}small{color:#667}
</style></head><body>
<p><a href="index.html">→ 四線結構頁</a>　<a href="trend.html">→ 多空排列頁</a></p>
<h1>台股市場寬度：站上 20 / 60 / 240 日線比例</h1><p id="meta"></p>
<h2>① 加權指數與均線（月高低點、均線交叉、收盤穿越均線）</h2><div class="s"><div class="c" style="height:480px"><canvas id="a"></canvas></div></div>
<h2>② 全市場站上均線比例</h2><div class="s"><div class="c" style="height:400px"><canvas id="b"></canvas></div></div>
<p><small>母體：上市櫃4碼普通股中，該均線期間每個交易日都有收盤價者（不補值）；站上＝收盤價高於均線。收盤價未做除權息還原。
▲▼ 表示指數收盤向上或向下穿越同色均線；◆ 表示均線交叉。資料來源：臺灣證券交易所、證券櫃檯買賣中心。非投資建議。</small></p>
<script>
const R=__DATA__, L=R.map(r=>r.d.slice(5)), t=R[R.length-1], col={20:"#0784c3",60:"#d97706",240:"#7c3aed"};
const f=v=>v==null?"資料不足":v.toLocaleString();
document.getElementById("meta").textContent=`最新 ${t.d}｜加權指數 ${f(t.c)}｜站上20日 ${f(t.p20)}%（${f(t.n20)}家）｜60日 ${f(t.p60)}%（${f(t.n60)}家）｜240日 ${f(t.p240)}%（${f(t.n240)}家）｜產生 __NOW__`;
const up=r=>r.c>=r.o?"#dc2626":"#059669";
function text(x,s,px,py,c){x.font="11px system-ui";x.fillStyle=c;x.textAlign="center";x.fillText(s,px,py)}
const marks={id:"marks",afterDatasetsDraw(ch){const x=ch.ctx,X=ch.scales.x,Y=ch.scales.y;x.save();
 R.forEach((r,i)=>{const px=X.getPixelForValue(i);
  if(r.mh)text(x,`高 ${r.d.slice(5)} ${Math.round(r.h).toLocaleString()}`,px,Y.getPixelForValue(r.h)-8,"#b91c1c");
  if(r.ml)text(x,`低 ${r.d.slice(5)} ${Math.round(r.l).toLocaleString()}`,px,Y.getPixelForValue(r.l)+15,"#047857");
  r.cross.forEach(([n,dir])=>text(x,dir>0?"▲":"▼",px,Y.getPixelForValue(r["ma"+n])+(dir>0?14:-6),col[n]));
  r.tags.forEach(([s,v])=>{const py=Y.getPixelForValue(v);text(x,"◆",px,py+4,"#d97706");text(x,s,px,py-10,"#92400e")});
 });x.restore()}};
const line=(label,key,c)=>({type:"line",label,data:R.map(r=>r[key]),borderColor:c,backgroundColor:c,borderWidth:2,pointRadius:0});
new Chart("a",{data:{labels:L,datasets:[
 line("20日線","ma20",col[20]),line("60日季線","ma60",col[60]),line("240日年線","ma240",col[240]),
 {type:"bar",label:"高低",data:R.map(r=>[r.l,r.h]),backgroundColor:R.map(up),barThickness:1,grouped:false},
 {type:"bar",label:"開收",data:R.map(r=>[Math.min(r.o,r.c),Math.max(r.o,r.c)]),backgroundColor:R.map(up),barPercentage:.8,categoryPercentage:.9,grouped:false,minBarLength:1}]},
 options:{maintainAspectRatio:false,interaction:{mode:"index",intersect:false},layout:{padding:{right:40,left:20}},
  plugins:{legend:{labels:{filter:i=>i.datasetIndex<3}}},scales:{y:{beginAtZero:false,grace:"8%"}}},plugins:[marks]});
const zones={id:"zones",beforeDatasetsDraw(ch){const x=ch.ctx,A=ch.chartArea,Y=ch.scales.y;x.save();
 [[100,85,"rgba(239,68,68,.09)","85% 過熱警戒區","#b91c1c"],[15,0,"rgba(16,185,129,.11)","15% 歷史底部區","#047857"]].forEach(([hi,lo,bg,s,c])=>{
  const y=Y.getPixelForValue(hi);x.fillStyle=bg;x.fillRect(A.left,y,A.width,Y.getPixelForValue(lo)-y);
  x.font="bold 12px system-ui";x.fillStyle=c;x.fillText(s,A.left+8,y+18)});x.restore()}};
const vals={id:"vals",afterDatasetsDraw(ch){const x=ch.ctx;x.save();
 ch.data.datasets.forEach((s,k)=>s.data.forEach((v,i)=>{if(v==null||(R.length-1-i)%5)return;
  const p=ch.getDatasetMeta(k).data[i];text(x,v.toFixed(1)+"%",p.x,p.y+(k==1?16:-8),s.borderColor)}));x.restore()}};
new Chart("b",{type:"line",data:{labels:L,datasets:[
 line("站上20日線","p20","#475569"),line("站上60日季線","p60","#db2777"),line("站上240日年線","p240","#0784c3")]},
 options:{maintainAspectRatio:false,interaction:{mode:"index",intersect:false},layout:{padding:{right:24}},scales:{y:{min:0,max:100,ticks:{callback:v=>v+"%"}}}},plugins:[zones,vals]});
</script></body></html>
"""

def render(cache, index, show, now):
    rows = compute(cache, index, show)
    trend.render(cache, index, rows, show, now)
    if not rows:
        return
    os.makedirs("site", exist_ok=True)
    with open("site/breadth.html", "w", encoding="utf-8") as f:
        f.write(PAGE.replace("__DATA__", json.dumps(rows)).replace("__NOW__", now))
