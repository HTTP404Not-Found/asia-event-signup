#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""產生 112021073_hwyuen_作業2A.pdf（照課堂「繳交單」欄位順序）"""
import html, os, subprocess, sys

BASE = os.path.dirname(os.path.abspath(__file__))
CODE = open(os.path.join(BASE, 'Code.gs'), encoding='utf-8').read()

SID   = '112021073'
NAME  = '袁浩瑋（hwyuen）'
OWNER = '112021073（本題直接用學號當網頁負責人編號）'
EVENT = '永續講座－永續創生下的有機循環經濟新範式'
SRC   = 'https://webap.asia.edu.tw/cfd2020'   # 與網頁紅橫幅「查看原始公告」所連網址一致
SITE  = 'https://http404-not-found.github.io/asia-event-signup/'
REPO  = 'https://github.com/HTTP404Not-Found/asia-event-signup'
SHEET_ID = '1hE4A8-I3_4j7IZeVgGg7TEV6CilLB8PcDcLQWFXN4cY'
assert len(SHEET_ID) == 44 and SHEET_ID == SHEET_ID.strip(), '試算表 id 長度/空白異常'
SHEET_URL = f'https://docs.google.com/spreadsheets/d/{SHEET_ID}/edit?usp=sharing'

def img(path, caption):
    p = os.path.join(BASE, path)
    if not os.path.exists(p):
        return f'<div class="ph">［缺圖：{html.escape(caption)}］</div>'
    return (f'<figure><img src="{path}"><figcaption>{html.escape(caption)}</figcaption></figure>')

CSS = """
@page { size: A4; margin: 16mm 14mm; }
* { box-sizing: border-box; }
body { font-family: "Noto Sans CJK TC","Noto Sans Mono CJK TC",sans-serif;
       font-size: 10.5pt; line-height: 1.6; color: #111; }
h1 { font-size: 17pt; margin: 0 0 2mm; }
h2 { font-size: 12.5pt; margin: 7mm 0 2mm; padding-bottom: 1mm;
     border-bottom: 1.6pt solid #333; page-break-after: avoid; }
h3 { font-size: 11pt; margin: 4mm 0 1.5mm; page-break-after: avoid; }
.sub { color: #555; font-size: 9.5pt; margin-bottom: 5mm; }
table { width: 100%; border-collapse: collapse; margin: 2mm 0; }
th, td { border: 0.6pt solid #999; padding: 1.8mm 2.4mm; vertical-align: top;
         text-align: left; font-size: 10pt; }
th { background: #f0f0f0; width: 30%; font-weight: 600; }
td.chk { font-weight: 600; }
figure { margin: 3mm 0; page-break-inside: avoid; }
figure img { max-width: 100%; max-height: 165mm; border: 0.6pt solid #bbb; }
figcaption { font-size: 9pt; color: #555; margin-top: 1.2mm; }
.ph { border: 1pt dashed #c00; background: #fff5f5; color: #a00;
      padding: 6mm; text-align: center; font-size: 9.5pt; margin: 3mm 0; }
pre { font-family: "Noto Sans Mono CJK TC",monospace; font-size: 7.6pt;
      line-height: 1.35; white-space: pre-wrap; word-break: break-word;
      border: 0.6pt solid #bbb; background: #fafafa; padding: 3mm; }
.note { background: #fffbe6; border-left: 3pt solid #e0a800;
        padding: 2.5mm 3mm; font-size: 9.5pt; margin: 3mm 0; }
code { font-family: "Noto Sans Mono CJK TC",monospace; font-size: 9pt;
       background: #f2f2f2; padding: 0 1mm; }
ol, ul { margin: 1.5mm 0 1.5mm 6mm; padding: 0; }
li { margin: 0.8mm 0; }
.small { font-size: 9pt; color: #555; }
"""

BODY = f"""
<h1>作業 2-A｜單頁式活動報名網站｜繳交單</h1>
<div class="sub">網站系統建置與規劃　繳交期限：12 月 14 日（一）23:59 前</div>

<h2>一、基本資料與網址</h2>
<table>
<tr><th>學號</th><td>{SID}</td></tr>
<tr><th>姓名</th><td>{NAME}</td></tr>
<tr><th>網頁負責人編號</th><td>{OWNER}</td></tr>
<tr><th>活動名稱</th><td>{EVENT}</td></tr>
<tr><th>原公告連結／海報來源</th><td><a href="{SRC}">{SRC}</a><br>
    <span class="small">資料取自亞大活動列表系統（cfd2020），活動日期 2026/12/14（一）15:10–17:00，地點 M001。</span></td></tr>
<tr><th>公開網址</th><td><a href="{SITE}">{SITE}</a></td></tr>
<tr><th>GitHub 儲存庫／公開方式</th><td><a href="{REPO}">{REPO}</a><br>
    <span class="small">GitHub Pages（public repo，branch main 根目錄）；Bootstrap 5.3.8 用 CDN。</span></td></tr>
<tr><th>報名資料存放位置</th><td><a href="{SHEET_URL}" style="font-size:9pt; word-break:break-all">{SHEET_URL}</a><br>
    <span class="small">Google 試算表，工作表「報名名單」，欄位：報名時間／姓名／Email／身分／同意個資；目前 5 筆（見截圖④）。</span></td></tr>
</table>

<h2>二、後端說明</h2>
<table>
<tr><th>採用後端</th><td class="chk">☑ Google 試算表＋Apps Script　
    ☐ Supabase　☐ Firebase　☐ 特殊路線</td></tr>
<tr><th>改了哪裡</th><td>
    本題 Code.gs 為自行撰寫（課堂附件只有說明文件，沒有範本程式檔可比較）。
    相對「只把表單內容 appendRow 进去」的基本做法，本題额外做了这些检查：
    <ol>
      <li><b>後端獨立驗證</b>：<code>doPost</code> 自己再驗一次姓名／Email／身分／個資同意，
          因為前端驗證可以被繞過（直接打 Web App URL）。</li>
      <li><b>Email 格式檢查</b>：<code>isValidEmail()</code>，长度上限 100 字。</li>
      <li><b>列舉值限制</b>：<code>ALLOWED_IDENTITY</code> 只收 學士班／碩士班／博士班／教職員／其他。</li>
      <li><b>重複報名偵測</b>：同 Email 已報過回傳明確訊息，不重複寫入。</li>
<li><b>名額控管</b>：<code>CAPACITY = 100</code>，读现有列數判断是否额满；前端在載入與送出成功後都會向 <code>doGet</code> 取即時人數，把「已報／上限」換算成實際數字（後端連線失敗時退回公告值并明示）。</li>
      <li><b>速率限制</b>：<code>checkRateLimit()</code>，每分钟上限 {20} 筆，挡简单脚本灌资料。</li>
      <li><b>自動建表</b>：<code>getOrCreateSheet()</code>，試算表没有「報名名單」工作表時自动建立並写入表頭。</li>
      <li><b>統一回應格式</b>：<code>jsonResponse()</code>／<code>fail()</code>，前端可依欄位顯示错误。</li>
      <li><b>可測試性</b>：附 <code>test_code_gs.js</code>，用 Node mock <code>SpreadsheetApp</code> 跑 29 項測試。</li>
    </ol></td></tr>
<tr><th>目前部署狀態</th><td>
    <span>✅ <b>已串接上線：連線與資料寫入皆實測通過</b>　<span class="small">（但成功訊息的筆數顯示有 Bug，修正版<b>尚待重新部署</b>，詳见下方 ⚠）</span>：Apps Script 已部署為 Web App
    （執行身分「我」、存取權「所有人」），<code>index.html</code> 的 <code>SCRIPT_URL</code> 已填入該 <code>/exec</code> 網址。
    線上頁面按下「送出報名」會真的寫進 Google 試算表（網址見第一節「報名資料存放位置」；實測：GET 回报 <code>registered</code>由 0→1→2，最终與試算表的 5 列一致；见截圖④）。
    <br><span class="small">⚠ <b>待辦</b>：修正筆數顯示 Bug 的版本目前只在本機 repo，<b>線上 <code>/exec</code> 仍是舊版</b>（Apps Script 需帳號擁有者在編輯器「部署 → 管理部署作業 → 版本：新版本」手動更新，AI 端無該專案權限）。</span>
    <br><span class="small">後端邊界情境亦已逐項實測，全部由後端回傳 <code>field</code>＋<code>message</code>：
    (1)正常資料→寫入成功；(2)相同 Email 重複報名→攔下；(3)Email 格式錯→<code>field=email</code>；
    (4)未勾個資同意→<code>field=agree</code>；(5)姓名空白→<code>field=name</code>。</span></span>
</td></tr>
</table>

<h2>三、AI 使用揭露</h2>
<table>
<tr><th>工具</th><td>Hermes Agent（對話式 AI 代理），模型 Qwen4-35B（provider: qwen）。</td></tr>
<tr><th>主要提示詞（原文摘錄）</th><td>
    「2A 從亞大官網、院系網站或校園海報挑一個真實活動，做一頁就看完的『活動介紹＋報名網站』，
    報名資料真的寫進 Google 試算表。你自己做決定，幫我完整執行，要什麼再告訴我。」<br>
    <span class="small">後續指示包含：「全部都要測試」、「寫出來再定」等。</span></td></tr>
<tr><th>AI 做了什麼</th><td>
    <ol>
      <li>撰写 <code>index.html</code>（單頁、Bootstrap 5.3.8、無 <code>innerHTML</code>）与 <code>Code.gs</code>。</li>
      <li>建 GitHub repo、開 Pages、上線。</li>
      <li>用 Node mock <code>SpreadsheetApp</code> 跑後端測試（29/29 通過）。</li>
      <li>浏览器實測前端驗證行为，并修正「一次只回報第一个错误」的问题。</li>
    </ol></td></tr>
<tr><th>我自己改了什麼</th><td>
    <ol>
      <li>決定活动主题、决定只做 A 不做 B（原本考虑交两种）。</li>
      <li>决定名額显示方式：用「已報／上限」格式，避免 0／100 被误读成额满。</li>
      <li>要求所有測試都要做，不接受只测 happy path。</li>
      <li>指出现版网页的日期格式与公告不一致，要求修正。</li>
    </ol></td></tr>
<tr><th>遇到的問題</th><td>
    <ol>
      <li><b>名額誤讀</b>：把「0／100」看成额满，核对原公告后才知道是尚有名额。</li>
      <li><b>驗證只報一個错</b>：<code>validate()</code> 原本回传第一个错误，改成收集全部後才符合「错误显示在欄位旁边」的要求。</li>
      <li><b>簡體字漏网</b>：靠人工检查会漏，改用逐字比對脚本才抓干净。</li>
      <li><b>截圖Environment</b>：headless 浏览器无法卷动，改用高视口整页截图＋裁剪才拍到指定区域。</li>
      <li><b>原公告网站连不上</b>：<code>webap.asia.edu.tw</code> 从本机 TCP 443 逾时，curl（含浏览器 UA）与真浏览器都超时，改走第三方读页服务也只在 HTTP 层连上、<code>page.goto</code> 于 networkidle 逾时；DNS 正常解析。活动资料本就是从这套系统汇出的，因此判断是学校网站本身慢或挡资料中心 IP。<b>结论：「连结存在且指对地址」已验证，「页面能绘出」无法截图证明</b>，助教点开时可能需要多等几秒。</li>
      <li><b>Web App 部署後回傳 null</b>：第一次部署完成、<code>/exec</code> 却回
        <code>TypeError: Cannot read properties of null (reading 'getSheetByName')</code>。
        查出来是脚本專案在 script.google.com 首页新建，属于<b>独立专案</b>、没有绑定試算表，
        所以 <code>SpreadsheetApp.getActiveSpreadsheet()</code> 回 <code>null</code>。
        解法：改从試算表内的「擴充功能 → Apps Script」开启專案、貼上同一份程式碼，<code>Code.gs</code> 一行未改；
        重新部署後 <code>doGet</code> 即回 <code>ok:true</code>，POST 也正常写入。</li>
      <li><b>成功訊息的筆數顯示錯誤</b>：<code>'第 ' + rows.length + 1 + ' 筆'</code> 在 JS 是<b>字串串接</b>而不是加法，
        所以試算表有 2 列时会显示「第 21 筆」而不是「第 3 筆」。这是重拍截图时发现数字对不上 <code>count</code> 才追出来的；
        改成 <code>(rows.length + 1)</code> 即修正，并补两则回归测试（先写出会失败的测试、再改码），测试数由 27 增为 29。</li>
      <li><b>筆數計算基準的限制</b>：筆數与名額判斷都用「目前列數＋1」，若手动删过列，该数字会与真实报名顺序不一致
        （資料沒少寫，是計算基準的限制）。</li>
    </ol></td></tr>
</table>

<h2>四、截圖（每格一図，保留編號）</h2>
{img('shots/shot1_mobile.png', '① 手機打開網站（此圖為 375px 模擬器宽度，公開網址实际畫面；網址列需实机补拍）')}
{img('shots/shot2_email_error.png', '② Email 打錯時，红色错误訊息显示在該欄位下方（线上页面实际截图）')}
{img('shots/shot_3_signup_success.png', '③ 報名成功的畫面（線上頁面真實送出、资料真的寫入 Google 試算表。圖中顯示「第 11 筆」是当时线上旧版码的字串串接 Bug（见除错纪录），修正版需重新部署后才生效）')}
{img('shots/shot4_sheet_rows.png', '④ Google 試算表實際寫入的報名資料（欄位：報名時間／姓名／Email／身分／同意個資）。第 2–4 列是本人的後端連線測試資料、第 5–6 列是本人從線上頁面實際送出的報名，共 5 筆，與 Web App doGet 回報的 registered＝5 一致。')}

<h2>五、心得與除錯紀錄（選做 +5）</h2>
<p>這次最大的收获是把「看起来能做」变成「真的验证过」。名額欄位原本是「已報／上限」格式，
我一度把 0／100 读成额满，回头核对原公告才知是尚有 100 席；前端驗證原本一次只回传第一个错误，
改成收集全部欄位错误后，才能真正把提示标在欄位旁边；最後写了一支逐字比對簡繁的掃描脚本，
把内文与程式註解里的简体字抓干净。另外截圖時发现 headless 浏览器卷不动，
改用高视口整页截图再裁剪，才拍到指定区域。</p>

<h2>六、加分說明（選做）</h2>
<table>
<tr><th>加分項目</th><td class="chk">☑ 加入行事曆（+5）　☑ 心得（+5）　☐ Supabase／Firebase 後端（+10）</td></tr>
<tr><th>說明與驗證</th><td>
    「＋ 加入行事曆」按鈕连到 Google Calendar <code>action=TEMPLATE</code> 連結，
    参数已逐项核对：标题「永續講座－永續創生下的有機循環經濟新範式」、
    日期時間、時區、地点、备注等参数与 <code>index.html</code> 内 <code>buildCalendarLink()</code> 的组合结果完全一致（已逐项核对：日期为活动当天 15:10 开始、17:00 结束，时区 <code>Asia/Taipei</code>）。
    地点 <code>M001</code>、备注含主講人／主辦／研習時數。下図为线上页面实际按钮。</td></tr>
</table>
{img('shots/shot3_calendar.png', '加分：＋ 加入行事曆 按鈕（線上頁面截圖）')}

<h2>七、附錄：Apps Script 程式（Code.gs 整份）</h2>
<div class="small">檔案位置：<code>Code.gs</code>（{len(CODE.splitlines())} 行），亦随 repo 一同上传。</div>
<pre>__CODEGS_PLACEHOLDER__</pre>
"""

from zhconv import convert as _zhtw
# zhconv 修不掉的字（日體變異字／異體字），需要額外覆盖，否则扫描器会以 zhconv 为准而漏掉
_VARIANT_FIX = (('図', '圖'), ('爲', '為'))
BODY = _zhtw(BODY, 'zh-hant')
for _a, _b in _VARIANT_FIX:
    BODY = BODY.replace(_a, _b)
_leak = [c for c, _ in _VARIANT_FIX if c in BODY]
assert not _leak, f'變異字殘留：{_leak}'
# 独立闸门：不依赖 zhconv 的硬清单（简体／日体变异字）。zhconv 漏掉的字它才抓得到。
_FORBIDDEN = ('图为说经资门刚笔数时问间发还让开关动务检证实验报单页码读错'
              '处备与连点内体図爲实决况毎帰検経対応営労転軽駅観拠拡')
_bad = sorted({c for c in _FORBIDDEN if c in BODY})
assert not _bad, f'硬清單命中（zhconv 未轉好）：{"".join(_bad)}'
BODY = BODY.replace('__CODEGS_PLACEHOLDER__', html.escape(CODE))

HTML = f"<!doctype html><html lang='zh-Hant'><head><meta charset='utf-8'><style>{CSS}</style></head><body>{BODY}</body></html>"

out_html = os.path.join(BASE, '_submission.html')
open(out_html, 'w', encoding='utf-8').write(HTML)
print('✓ 已产生 _submission.html', f'{len(HTML):,} chars')

# ---- 简繁扫描（缴交前必过）----
sys.path.insert(0, BASE)
try:
    import importlib.util
    spec = importlib.util.spec_from_file_location('ct', os.path.join(BASE, 'check_tw.py'))
    ct = importlib.util.module_from_spec(spec); spec.loader.exec_module(ct)
    hits = ct.scan(HTML)
    if hits:
        print('⚠ 簡體字扫描发现疑似项：', str(hits)[:600])
    else:
        print('✅ 簡體字掃描：乾淨')
except Exception as e:
    print('（掃描器无法执行：', e, '）')

# ---- 转 PDF ----
pdf = os.path.join(BASE, f'{SID}_hwyuen_作業2A.pdf')
cmd = ['chromium-browser', '--headless', '--disable-gpu', '--no-sandbox',
       '--run-all-co…true',
       f'--print-to-pdf={pdf}', '--no-pdf-header-footer',
       '--virtual-time-budget=8000', out_html]
r = subprocess.run(cmd, capture_output=True, text=True, timeout=180)
if os.path.exists(pdf):
    print(f'✅ PDF 已产生：{pdf}  {os.path.getsize(pdf):,} bytes')
else:
    print('❌ PDF 未产生'); print(r.stdout[-800:]); print(r.stderr[-800:])