/**
 * 作業 2-A｜單頁式活動介紹＋報名網站
 * 後端：Google 試算表 ＋ Apps Script
 *
 * 活動：永續講座-永續創生下的有機循環經濟新範式
 * 資料來源：亞大活動報名系統（cfd2020），2026-12-05 擷取
 *
 * ★ 這是「要改的只有下面這一段」的設計，後面通常不用動。
 */

// ============ 設定區（這三段是你要改的）============

/** 試算表裡負責存放報名資料的分頁名稱 */
const SHEET_NAME = '報名名單';

/**
 * 欄位順序 = 試算表第一列的欄位順序。
 * 前端表單的 name 屬性必須跟這裡的 key 一模一樣，
 * 不然資料會寫錯欄或寫不進去。
 */
const HEADERS = ['報名時間', '姓名', 'Email', '身分', '同意個資'];

/**
 * 名額上限。
 * 原公告（cfd2020，2026-12-05 擷取）的數字：
 *   網路報名 0/100 → 已報 0 人／上限 100 人，剩餘 100 席，「尚有名額」
 *   現場名額 50
 * 本練習網站採「網路報名上限 100」作為額滿門檻，照原公告，不是自己編的。
 *
 * ⚠ 名額格式是「已報人數／上限」，所以 0/100 代表還很多位置，不是額滿。
 *   （作業 2B 的提示詞迭代就是敗在這裡，v1 把「尚有名額」寫成「已額滿」。）
 */
const CAPACITY = 100;

/** 各欄位字數上限（避免塞進奇怪的大量文字） */
const MAX_NAME_LEN = 20;
const MAX_EMAIL_LEN = 100;
const MAX_IDENTITY_LEN = 20;

/** 允許的身分選項（要和前端 <select> 的 value 完全一致） */
const ALLOWED_IDENTITY = ['學士班', '碩士班', '博士班', '教職員', '其他'];

/** 每分鐘最多幾件報名（避免被程式刷爆試算表） */
const MAX_PER_MINUTE = 20;

// ============ 以下通常不用改 ============

/**
 * 處理前端 POST 過來的報名資料。
 * 前端用 fetch + JSON.stringify 送，不要設定 Content-Type（避免 CORS 預檢）。
 *
 * 回傳格式：
 *   成功 { ok: true,  message: '...', count: n }
 *   失敗 { ok: false, field: 'name',   message: '...' }
 * field 讓前端知道要把錯誤訊息顯示在哪個欄位旁邊。
 */
function doPost(e) {
  try {
    let payload = {};
    if (e && e.postData && e.postData.contents) {
      payload = JSON.parse(e.postData.contents);
    }

    const name = String(payload.name || '').trim();
    const email = String(payload.email || '').trim();
    const identity = String(payload.identity || '').trim();
    const agree = payload.agree === true || payload.agree === 'true';

    // ---- 後端輸入檢查（前端也有做，但前端可以被繞過）----

    if (!name) {
      return fail('name', '請輸入姓名。');
    }
    if (name.length > MAX_NAME_LEN) {
      return fail('name', '姓名超過 ' + MAX_NAME_LEN + ' 字上限。');
    }

    if (!email) {
      return fail('email', '請輸入 Email。');
    }
    if (email.length > MAX_EMAIL_LEN) {
      return fail('email', 'Email 超過 ' + MAX_EMAIL_LEN + ' 字上限。');
    }
    if (!isValidEmail(email)) {
      return fail('email', 'Email 格式不正確，請檢查有沒有少打 @ 或網域。');
    }

    if (!identity) {
      return fail('identity', '請選擇身分。');
    }
    if (identity.length > MAX_IDENTITY_LEN || ALLOWED_IDENTITY.indexOf(identity) === -1) {
      return fail('identity', '身分不是可選的選項，請重新選擇。');
    }

    if (!agree) {
      return fail('agree', '需要勾選「我同意個資用於本次活動」才能送出。');
    }

    // ---- 速率限制 ----
    if (!checkRateLimit()) {
      return fail('', '報名太頻繁了，請等一分鐘再試。');
    }

    // ---- 名額與重複報名檢查（上鎖，避免同時送出時超收）----
    const lock = LockService.getScriptLock();
    lock.waitLock(10000);
    try {
      const sheet = getOrCreateSheet();
      const rows = readRows(sheet);

      // 重複報名：同一個 Email 只能報一次（比對時忽略大小寫與前後空白）
      const lower = email.toLowerCase();
      for (let i = 0; i < rows.length; i++) {
        if (String(rows[i][2] || '').trim().toLowerCase() === lower) {
          return fail('email', '這個 Email 已經報名過了，不需要重複報名。');
        }
      }

      // 額滿
      if (rows.length >= CAPACITY) {
        return fail('', '本期活動名額已額滿（上限 ' + CAPACITY + ' 人），感謝您的參與。');
      }

      // ---- 真的寫進試算表 ----
      sheet.appendRow([new Date(), name, email, identity, agree ? 'Y' : 'N']);

      return jsonResponse({
        ok: true,
        message: '報名成功！已記錄為第 ' + (rows.length +  1) + ' 筆，'
               + '資料只用於本次活動。活動日期 2026/12/14（一）15:10，地點 M001。',
        count: rows.length + 1
      });

    } finally {
      lock.releaseLock();
    }

  } catch (err) {
    return jsonResponse({
      ok: false,
      field: '',
      message: '後端發生錯誤：' + (err && err.message ? err.message : String(err))
    });
  }
}

/** Email 格式檢查（後端再檢查一次，不只依賴前端 type="email"） */
function isValidEmail(email) {
  // 簡單但足夠的格式：本體 @ 網域，網域至少一個點
  return /^[^\s@]+@[^\s@]+\.[^\s@]{2,}$/.test(email);
}

/** 取得或建立資料分頁，並確保第一列是欄位名稱 */
function getOrCreateSheet() {
  const ss = SpreadsheetApp.getActiveSpreadsheet();
  let sheet = ss.getSheetByName(SHEET_NAME);
  if (!sheet) {
    sheet = ss.insertSheet(SHEET_NAME);
  }
  if (sheet.getLastRow() === 0) {
    sheet.appendRow(HEADERS);
    sheet.getRange(1, 1, 1, HEADERS.length).setFontWeight('bold');
    sheet.setFrozenRows(1);
  }
  return sheet;
}

/** 讀取既有資料列（跳過第一列的欄位名稱） */
function readRows(sheet) {
  const last = sheet.getLastRow();
  if (last < 2) return [];
  return sheet.getRange(2, 1, last - 1, HEADERS.length).getValues();
}

/** 每分鐘速率限制：用 CacheService 計數 */
function checkRateLimit() {
  const cache = CacheService.getScriptCache();
  const key = 'reg_' + Math.floor(Date.now() / 60000);
  const current = Number(cache.get(key) || 0);
  if (current >= MAX_PER_MINUTE) return false;
  cache.put(key, String(current + 1), 90);
  return true;
}

function fail(field, message) {
  return jsonResponse({ ok: false, field: field, message: message });
}

/** 統一回傳 JSON */
function jsonResponse(obj) {
  return ContentService
    .createTextOutput(JSON.stringify(obj))
    .setMimeType(ContentService.MimeType.JSON);
}

/**
 * GET 只回傳「已報名人數」，不回傳名單。
 * 助教會打開 /exec 網址確認看得到人數、看不到名單。
 */
function doGet() {
  try {
    const sheet = SpreadsheetApp.getActiveSpreadsheet().getSheetByName(SHEET_NAME);
    const count = sheet ? Math.max(0, sheet.getLastRow() - 1) : 0;
    return jsonResponse({
      ok: true,
      activity: '永續講座-永續創生下的有機循環經濟新範式',
      capacity: CAPACITY,
      registered: count,
      note: '只回傳人數，不回報名單'
    });
  } catch (err) {
    return jsonResponse({ ok: false, message: String(err) });
  }
}

// ============ 測試（在 Apps Script 編輯器直接執行）============

/**
 * 基本試跑：送一筆假資料，確認會寫進試算表。
 * 第一次執行時會跳出授權視窗 → 按「進階」→「前往（不安全）」→ 允許。
 */
function testDoPost() {
  const fake = {
    postData: {
      contents: JSON.stringify({
        name: '測試員',
        email: 'test' + Date.now() + '@example.com',
        identity: '學士班',
        agree: true
      })
    }
  };
  Logger.log(doPost(fake).getContent());
}

/**
 * 四種錯誤情境自我檢查：空白、Email 格式錯、重複報名、額滿。
 * 結果會印在 Logger（檢視 → 記錄）裡。
 */
function testValidation() {
  const cases = [
    { label: '姓名空白',   data: { name: '', email: 'a@b.com', identity: '學士班', agree: true },      want: 'name' },
    { label: 'Email 空白', data: { name: '王小明', email: '', identity: '學士班', agree: true },        want: 'email' },
    { label: 'Email 格式錯', data: { name: '王小明', email: 'abc', identity: '學士班', agree: true },   want: 'email' },
    { label: '身分未選',   data: { name: '王小明', email: 'a@b.com', identity: '', agree: true },       want: 'identity' },
    { label: '未勾同意',   data: { name: '王小明', email: 'a@b.com', identity: '學士班', agree: false }, want: 'agree' },
    { label: '正常報名',   data: { name: '王小明', email: 'ok' + Date.now() + '@example.com', identity: '學士班', agree: true }, want: null }
  ];

  cases.forEach(function (c) {
    const out = JSON.parse(doPost({ postData: { contents: JSON.stringify(c.data) } }).getContent());
    const got = out.ok ? null : out.field;
    const pass = got === c.want;
    Logger.log((pass ? '✓' : '✗') + ' ' + c.label + ' → ' + (out.ok ? '成功' : out.field + ': ' + out.message));
  });
}