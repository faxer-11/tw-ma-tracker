"""第三頁：K線+布林、短/長均線多空排列、淨上漲家數。"""
import json, os

def stock_stats(cache, show):
    days = sorted(k for k, v in cache.items() if v)
    out = {}
    for i in range(1, len(days)):            # 淨上漲：與前一交易日收盤比較
        cur, prev = cache[days[i]], cache[days[i-1]]
        both = [c for c in cur if c in prev]
        up = sum(cur[c] > prev[c] for c in both)
        dn = sum(cur[c] < prev[c] for c in both)
        out[days[i]] = dict(up=up, dn=dn, net=up - dn)
    for i in range(59, len(days)):           # 多空排列：連續60日有收盤價
        win = [cache[k] for k in days[i-59:i+1]]
        n = sb = ss = lb = ls = 0
        for code in win[-1]:
            px = [w.get(code) for w in win]
            if None in px:
                continue
            m5, m10, m20, m60 = (sum(px[-x:]) / x for x in (5, 10, 20, 60))
            n += 1
            sb += m5 > m10 > m20; ss += m5 < m10 < m20
            lb += m10 > m20 > m60; ls += m10 < m20 < m60
        if n and days[i] in out:
            out[days[i]].update(n=n, sb=round(100*sb/n, 2), ss=round(100*ss/n, 2),
                                lb=round(100*lb/n, 2), ls=round(100*ls/n, 2))
    keys = sorted(out)
    for i, k in enumerate(keys):
        nets = [out[x]["net"] for x in keys[max(0, i-4):i+1]]
        out[k]["avg5"] = round(sum(nets) / len(nets))
    return [dict(d=k, **out[k]) for k in keys[-show:]]

def add_bands(rows, index):
    """加上半年線與布林通道(20日±2σ)。"""
    idays = sorted(index)
    pos = {d: i for i, d in enumerate(idays)}
    close = [index[d][3] for d in idays]
    for r in rows:
        i = pos[r["d"]]
        r["ma120"] = round(sum(close[i-119:i+1]) / 120, 2) if i >= 119 else None
        r["bu"] = r["bl"] = None
        if i >= 19:
            w = close[i-19:i+1]
            m = sum(w) / 20
            sd = (sum((x - m) ** 2 for x in w) / 20) ** .5
            r["bu"], r["bl"] = round(m + 2*sd, 2), round(m - 2*sd, 2)
        r["chg"] = round(close[i] - close[i-1], 2) if i else 0
        r["chgp"] = round(100 * r["chg"] / close[i-1], 2) if i else 0
    return rows

PAGE = """<!DOCTYPE html>
<html lang="zh-Hant"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>台股多空排列與淨上漲家數</title>
<script src="https://cdn.jsdelivr.net/npm/chart.js@4.4.1/dist/chart.umd.min.js"></script>
<style>
body{font-family:system-ui,"Noto Sans TC",sans-serif;max-width:1300px;margin:0 auto;padding:16px;color:#1c2333}
h1{font-size:1.35rem}h2{font-size:1rem;margin:28px 0 8px}.s{overflow-x:auto}.c{position:relative;min-width:900px;height:320px}small{color:#667}
</style></head><body>
<p><a href="index.html">→ 四線結構頁</a>　<a href="breadth.html">→ 站上均線比例頁</a></p>
<h1>台股上市櫃多空排列與淨上漲家數</h1><p id="meta"></p>
<h2>① 加權指數 K 線（布林通道、20/60/120/240日線、月高低點）</h2><div class="s"><div class="c" style="height:480px"><canvas id="a"></canvas></div></div>
<h2>② 短均線多空排列比例（5/10/20日）</h2><div class="s"><div class="c"><canvas id="b"></canvas></div></div>
<h2>③ 長均線多空排列比例（10/20/60日）</h2><div class="s"><div class="c"><canvas id="c"></canvas></div></div>
<h2>④ 淨上漲家數</h2><p id="stat"></p><div class="s"><div class="c"><canvas id="d"></canvas></div></div>
<p><small>排列母體：上市櫃4碼普通股中連續60個交易日有收盤價者（不補值）。淨上漲＝上漲家數－下跌家數（與前一交易日收盤比較，未做除權息還原）。
N日上漲率＝近N日上漲家數合計 ÷（上漲＋下跌家數合計）。資料來源：臺灣證券交易所、證券櫃檯買賣中心。非投資建議。</small></p>
<script>
const K=__K__, S=__S__, col={20:"#0784c3",60:"#d97706",120:"#db2777",240:"#7c3aed"};
const t=S[S.length-1], md=r=>r.d.slice(5), sign=v=>(v>0?"+":"")+v.toLocaleString();
function rate(n){const w=S.slice(-n),u=w.reduce((a,r)=>a+r.up,0),d=w.reduce((a,r)=>a+r.dn,0);return (u+d?100*u/(u+d):0).toFixed(1)}
const k=K[K.length-1];
document.getElementById("meta").textContent=`個股資料至 ${t.d}｜`+(k?`指數 ${k.d} 收 ${k.c.toLocaleString()}（${sign(k.chg)} / ${sign(k.chgp)}%）｜`:"")+`母體 ${t.n??"資料不足"} 家｜產生 __NOW__`;
document.getElementById("stat").textContent=`今日上漲 ${t.up}、下跌 ${t.dn}、淨 ${sign(t.net)} 家｜近10日為正 ${S.slice(-10).filter(r=>r.net>0).length}/10 天｜3日上漲率 ${rate(3)}%｜5日上漲率 ${rate(5)}%`;
function text(x,s,px,py,c){x.font="11px system-ui";x.fillStyle=c;x.textAlign="center";x.fillText(s,px,py)}
const base={maintainAspectRatio:false,interaction:{mode:"index",intersect:false},layout:{padding:{right:36,left:12}}};
const line=(label,data,c,extra={})=>({type:"line",label,data,borderColor:c,backgroundColor:c,borderWidth:2,pointRadius:0,...extra});
if(K.length){
 const up=r=>r.c>=r.o?"#dc2626":"#059669";
 const marks={id:"marks",afterDatasetsDraw(ch){const x=ch.ctx,X=ch.scales.x,Y=ch.scales.y;x.save();
  K.forEach((r,i)=>{const px=X.getPixelForValue(i);
   if(r.mh)text(x,`高 ${md(r)} ${Math.round(r.h).toLocaleString()}`,px,Y.getPixelForValue(r.h)-8,"#b91c1c");
   if(r.ml)text(x,`低 ${md(r)} ${Math.round(r.l).toLocaleString()}`,px,Y.getPixelForValue(r.l)+15,"#047857");
   r.cross.forEach(([n,dir])=>text(x,dir>0?"▲":"▼",px,Y.getPixelForValue(r["ma"+n])+(dir>0?14:-6),col[n]));
   r.tags.forEach(([s,v])=>{const py=Y.getPixelForValue(v);text(x,"◆",px,py+4,"#d97706");text(x,s,px,py-10,"#92400e")});
  });x.restore()}};
 const band={borderWidth:1,borderDash:[5,4]}, get=key=>K.map(r=>r[key]);
 new Chart("a",{data:{labels:K.map(md),datasets:[
  line("布林上軌",get("bu"),"#64748b",band),line("布林下軌",get("bl"),"#64748b",{...band,fill:"-1",backgroundColor:"rgba(59,130,246,.07)"}),
  line("20日線/中軌",get("ma20"),col[20]),line("60日季線",get("ma60"),col[60]),line("120日半年線",get("ma120"),col[120]),line("240日年線",get("ma240"),col[240]),
  {type:"bar",label:"高低",data:K.map(r=>[r.l,r.h]),backgroundColor:K.map(up),barThickness:1,grouped:false},
  {type:"bar",label:"開收",data:K.map(r=>[Math.min(r.o,r.c),Math.max(r.o,r.c)]),backgroundColor:K.map(up),barPercentage:.8,categoryPercentage:.9,grouped:false,minBarLength:1}]},
  options:{...base,plugins:{legend:{labels:{filter:i=>i.datasetIndex<6}}},scales:{y:{beginAtZero:false,grace:"8%"}}},plugins:[marks]});
}else document.getElementById("a").parentNode.textContent="本次未取得加權指數資料";
const vals={id:"vals",afterDatasetsDraw(ch){const x=ch.ctx;x.save();
 ch.data.datasets.forEach((s,j)=>s.data.forEach((v,i)=>{if(v==null||(S.length-1-i)%5)return;
  const p=ch.getDatasetMeta(j).data[i];text(x,v.toFixed(1)+"%",p.x,p.y+(j?16:-8),s.borderColor)}));x.restore()}};
const pair=(id,a,b,la,lb)=>new Chart(id,{type:"line",data:{labels:S.map(md),datasets:[line(la,S.map(r=>r[a]),"#d9363e"),line(lb,S.map(r=>r[b]),"#0f8a62")]},
 options:{...base,scales:{y:{min:0,max:100,ticks:{callback:v=>v+"%"}}}},plugins:[vals]});
pair("b","sb","ss","短均線多頭 5>10>20","短均線空頭 5<10<20");
pair("c","lb","ls","長均線多頭 10>20>60","長均線空頭 10<20<60");
const ext={};                      // 每月淨上漲最高/最低日
S.forEach((r,i)=>{const e=ext[r.d.slice(0,7)]??={hi:i,lo:i};if(r.net>S[e.hi].net)e.hi=i;if(r.net<S[e.lo].net)e.lo=i});
const tags={id:"tags",afterDatasetsDraw(ch){const x=ch.ctx,X=ch.scales.x,Y=ch.scales.y;x.save();
 Object.values(ext).forEach(e=>[e.hi,e.lo].forEach(i=>{const r=S[i];text(x,`${md(r)} ${sign(r.net)}`,X.getPixelForValue(i),Y.getPixelForValue(r.net)+(r.net<0?14:-6),r.net<0?"#047857":"#b91c1c")}));x.restore()}};
new Chart("d",{data:{labels:S.map(md),datasets:[line("5日平均淨上漲",S.map(r=>r.avg5),"#d97706"),
 {type:"bar",label:"淨上漲（紅正綠負）",data:S.map(r=>r.net),backgroundColor:S.map(r=>r.net<0?"#1fa078":"#e14b50")}]},
 options:{...base,scales:{y:{grace:"12%"}}},plugins:[tags]});
</script></body></html>
"""

def render(cache, index, rows, show, now):
    stats = stock_stats(cache, show)
    if not stats:
        return
    os.makedirs("site", exist_ok=True)
    k = add_bands([dict(r) for r in rows], index) if rows else []
    with open("site/trend.html", "w", encoding="utf-8") as f:
        f.write(PAGE.replace("__K__", json.dumps(k)).replace("__S__", json.dumps(stats)).replace("__NOW__", now))
