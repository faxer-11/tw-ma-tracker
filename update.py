"""每日更新台股四線(MA5/10/20/60)結構網頁：上市(TWSE)+上櫃(TPEx)。"""
import gzip, json, os, re, sys, time
from datetime import datetime, timedelta, timezone
import requests
import breadth

CACHE = "data/closes.json.gz"
SHOW = 125          # 圖上顯示的交易日數（約半年）
NEED = SHOW + 239   # 加上 MA240 暖機
BUDGET = 65 * 60    # 單次最多抓 65 分鐘，沒抓完下次接續
TZ = timezone(timedelta(hours=8))
S = requests.Session()
S.headers["User-Agent"] = "Mozilla/5.0 (daily breadth tracker)"

def get_json(url, params):
    for wait in (30, 120, 300, 600, None):   # 被限流時逐步拉長等待
        try:
            r = S.get(url, params=params, timeout=30)
            r.raise_for_status()
            return r.json()
        except (requests.RequestException, ValueError) as e:
            print("retry", url, e, flush=True)
            if wait is None:
                break
            time.sleep(wait)
    raise RuntimeError(f"抓取失敗: {url} {params}")

def parse(payload, code_key, close_key):
    """依欄位名稱找出個股表格，只留普通股（4碼、非0開頭、非91存託憑證）。"""
    out = {}
    for t in payload.get("tables") or []:
        f = [str(x).strip() for x in t.get("fields") or []]
        if code_key not in f or close_key not in f:
            continue
        c, p = f.index(code_key), f.index(close_key)
        for row in t.get("data") or []:
            code = str(row[c]).strip()
            if not re.fullmatch(r"[1-9]\d{3}", code) or code.startswith("91"):
                continue
            try:
                price = float(str(row[p]).replace(",", ""))
            except ValueError:
                continue    # 無成交：不補值
            if price > 0:
                out[code] = price
    return out

def fetch_day(d):
    tw = get_json("https://www.twse.com.tw/rwd/zh/afterTrading/MI_INDEX",
                  {"date": d.strftime("%Y%m%d"), "type": "ALLBUT0999", "response": "json"})
    time.sleep(6)
    otc = get_json("https://www.tpex.org.tw/www/zh-tw/afterTrading/dailyQuotes",
                   {"date": d.strftime("%Y/%m/%d"), "response": "json"})
    time.sleep(6)
    a = parse(tw, "證券代號", "收盤價") if str(tw.get("date", "")) == d.strftime("%Y%m%d") else {}
    # 櫃買回傳日期須與查詢日一致，避免拿到別天資料
    od = str(otc.get("date", "")).replace("/", "")
    ok = od in (d.strftime("%Y%m%d"), f"{d.year-1911}{d:%m%d}")
    b = parse(otc, "代號", "收盤") if ok else {}
    return a, b

def update_cache():
    cache = {}
    if os.path.exists(CACHE):
        with gzip.open(CACHE, "rt", encoding="utf-8") as f:
            cache = json.load(f)
    now = datetime.now(TZ)
    d = now.date() if now.hour >= 15 else now.date() - timedelta(1)
    today, have, partial = now.date(), 0, []
    start = time.monotonic()
    try:
        while have < NEED and (today - d).days < 700:
            k = d.isoformat()
            if d.weekday() < 5 or k in cache:
                if k not in cache:
                    if time.monotonic() - start > BUDGET:
                        print("本次時間用完，已存檔，下次接續")
                        break
                    try:
                        a, b = fetch_day(d)
                    except RuntimeError as e:
                        print(e, "\n交易所暫時拒絕連線，已存檔，下次接續")
                        break
                    print(k, "上市", len(a), "上櫃", len(b), flush=True)
                    if len(a) > 500 and len(b) > 400:
                        cache[k] = {**a, **b}
                    elif not a and not b:
                        if (today - d).days > 7:
                            cache[k] = {}          # 休市
                    else:
                        partial.append(k)          # 只到一個市場：不採用
                if cache.get(k):
                    have += 1
            d -= timedelta(1)
    finally:
        os.makedirs("data", exist_ok=True)
        with gzip.open(CACHE, "wt", encoding="utf-8") as f:
            json.dump(cache, f, separators=(",", ":"))
    return cache, partial

def compute(cache):
    days = sorted(k for k, v in cache.items() if v)
    rows = []
    for i in range(max(59, len(days) - SHOW), len(days)):
        win = [cache[k] for k in days[i-59:i+1]]
        n = b4 = s4 = b3 = s3 = 0
        for code in win[-1]:
            px = [w.get(code) for w in win]
            if None in px:
                continue                           # 須連續60日有收盤價
            m5, m10, m20, m60 = (sum(px[-x:]) / x for x in (5, 10, 20, 60))
            n += 1
            up, dn = m5 > m10 > m20, m5 < m10 < m20
            b3 += up; s3 += dn
            b4 += up and m20 > m60; s4 += dn and m20 < m60
        if n:
            rows.append(dict(d=days[i], n=n, b4=b4, s4=s4, b3=b3, s3=s3))
    return rows

PAGE = """<!DOCTYPE html>
<html lang="zh-Hant"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>台股四線結構追蹤</title>
<script src="https://cdn.jsdelivr.net/npm/chart.js@4.4.1/dist/chart.umd.min.js"></script>
<style>
body{font-family:system-ui,"Noto Sans TC",sans-serif;max-width:1200px;margin:0 auto;padding:16px;color:#1c2333}
h1{font-size:1.35rem}h2{font-size:1rem;margin:28px 0 8px}
.k{display:flex;gap:12px;flex-wrap:wrap}.k div{border:1px solid #dde1ea;border-radius:8px;padding:10px 16px}
.k b{display:block;font-size:1.5rem}.c{position:relative;height:340px}small{color:#667}
</style></head><body>
<p><a href="breadth.html">→ 站上 20/60/240 日線比例頁</a>　<a href="trend.html">→ 多空排列與淨上漲頁</a></p>
<h1>台股季線結構追蹤：短線修復是否延伸至 MA60？</h1><p id="meta"></p>__WARN__<div class="k" id="kpi"></div>
<h2>① 四線結構佔比（100% 堆疊）</h2><div class="c"><canvas id="a"></canvas></div>
<h2>② 多頭：四線（實線）vs 三線（虛線）</h2><div class="c"><canvas id="b"></canvas></div>
<h2>③ 空頭：四線（實線）vs 三線（虛線）</h2><div class="c"><canvas id="c"></canvas></div>
<p><small>四線多頭 MA5&gt;10&gt;20&gt;60；四線空頭 MA5&lt;10&lt;20&lt;60；其餘為交錯。母體：上市櫃普通股中連續60個交易日有收盤價者，不補值。
收盤價未做除權息還原。資料來源：臺灣證券交易所、證券櫃檯買賣中心。僅供研究，非投資建議。</small></p>
<script>
const R=__DATA__, L=R.map(r=>r.d.slice(5)), pc=(r,k)=>+(100*r[k]/r.n).toFixed(2), t=R[R.length-1];
document.getElementById("meta").textContent=`資料日期 ${t.d}｜母體 ${t.n} 家｜網頁產生 __NOW__`;
document.getElementById("kpi").innerHTML=[["四線多頭","b4","#c62828"],["交錯","x","#667"],["四線空頭","s4","#0f7a55"],["三線多頭","b3","#e57373"],["三線空頭","s3","#3cb892"]]
.map(([name,k,col])=>{const v=k=="x"?t.n-t.b4-t.s4:t[k];return `<div>${name}<b style="color:${col}">${(100*v/t.n).toFixed(1)}%</b>${v} 家</div>`}).join("");
const opt=(stack)=>({maintainAspectRatio:false,interaction:{mode:"index",intersect:false},
 scales:{x:{stacked:stack},y:{stacked:stack,beginAtZero:true,max:stack?100:undefined,ticks:{callback:v=>v+"%"}}}});
const bar=(label,data,c)=>({label,data,backgroundColor:c,categoryPercentage:1,barPercentage:.85});
new Chart("a",{type:"bar",options:opt(true),data:{labels:L,datasets:[
 bar("多頭",R.map(r=>pc(r,"b4")),"#d9363e"),
 bar("交錯",R.map(r=>+(100*(r.n-r.b4-r.s4)/r.n).toFixed(2)),"#e2e7f0"),
 bar("空頭",R.map(r=>pc(r,"s4")),"#1fa078")]}});
const line=(id,k4,k3,c4,c3,fill)=>new Chart(id,{type:"line",options:opt(false),data:{labels:L,datasets:[
 {label:"四線",data:R.map(r=>pc(r,k4)),borderColor:c4,backgroundColor:c4,pointRadius:0},
 {label:"三線",data:R.map(r=>pc(r,k3)),borderColor:c3,borderDash:[6,4],pointRadius:0,fill:"-1",backgroundColor:fill}]}});
line("b","b4","b3","#b71c1c","#ef7d7d","rgba(239,125,125,.18)");
line("c","s4","s3","#0b6e4f","#3cc99a","rgba(60,201,154,.18)");
</script></body></html>
"""

def render(rows):
    os.makedirs("site", exist_ok=True)
    html = PAGE.replace("__WARN__", "" if len(rows) >= SHOW else "<p><b>歷史資料補抓中，圖表尚未滿半年。</b></p>").replace("__DATA__", json.dumps(rows)).replace("__NOW__", f"{datetime.now(TZ):%Y-%m-%d %H:%M}")
    with open("site/index.html", "w", encoding="utf-8") as f:
        f.write(html)

if __name__ == "__main__":
    try:    # 指數先抓（次數少），避免排在大量查詢之後被限流
        index = breadth.index_history(get_json, time.sleep, datetime.now(TZ).date())
    except Exception as e:
        print("加權指數抓取失敗，本次略過第二頁：", e)
        index = {}
    cache, partial = update_cache()
    rows = compute(cache)
    if not rows:
        sys.exit("歷史資料還不到60個交易日：請稍後再按一次 Run workflow")
    render(rows)
    breadth.render(cache, index, SHOW, f"{datetime.now(TZ):%Y-%m-%d %H:%M}")
    print("完成，最新資料日", rows[-1]["d"], "母體", rows[-1]["n"])
    if partial:
        print("注意，以下日期只取得單一市場，未採用：", partial)
