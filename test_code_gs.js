/**
 * 作業 2-A 後端自我測試（本機 Node 執行，不需要 Google 帳號）
 *
 * 做法：模擬 Apps Script 的 SpreadsheetApp / CacheService / LockService /
 * ContentService，把 Code.gs 載進來跑，檢查四種錯誤情境、正常報名、重複報名與額滿。
 *
 * 執行：node test_code_gs.js
 */
const fs = require('fs');
const path = require('path');
const vm = require('vm');

// ---------- 模擬 Apps Script 服務 ----------

let rows = [];              // 試算表內容（第一列是欄位名稱）
let cacheStore = {};
let lockHeld = false;

const SpreadsheetApp = {
  getActiveSpreadsheet() {
    return {
      getSheetByName(name) {
        return name === '報名名單' ? sheet : null;
      },
      insertSheet(name) {
        sheet.name = name;
        return sheet;
      }
    };
  }
};

const sheet = {
  name: '報名名單',
  getLastRow() { return rows.length; },
  appendRow(r) { rows.push(r); },
  setFontWeight() {},
  setFrozenRows() {},          // Code.gs 是在 sheet 上呼叫，不是 range
  getRange(row, col, numRows, numCols) {
    const start = row - 1;
    return {
      getValues() { return rows.slice(start, start + numRows).map(r => r.slice(0, numCols)); },
      setFontWeight() {}        // Code.gs:162 是在 range 上呼叫
    };
  }
};

const CacheService = {
  getScriptCache() {
    return {
      get(k) { return cacheStore[k]; },
      put(k, v) { cacheStore[k] = v; }
    };
  }
};

const LockService = {
  getScriptLock() {
    return {
      waitLock() { lockHeld = true; },
      releaseLock() { lockHeld = false; }
    };
  }
};

const ContentService = {
  MimeType: { JSON: 'application/json' },
  // Apps Script 的 createTextOutput(...).setMimeType(...) 是鏈式呼叫，
  // 所以回傳物件必須同時有 getContent 與 setMimeType。
  createTextOutput(text) {
    return {
      getContent: () => text,
      setMimeType: function () { return this; }
    };
  }
};

const PropertiesService = {
  getScriptProperties() { return { getProperty: () => null }; }
};

const logs = [];
const Logger = { log: (m) => logs.push(String(m)) };

// ---------- 載入 Code.gs ----------

const code = fs.readFileSync(path.join(__dirname, 'Code.gs'), 'utf8');
const sandbox = { SpreadsheetApp, CacheService, LockService, ContentService,
                  PropertiesService, Logger, console, Date, Math, JSON, String,
                  Number, Boolean, Array, Object, RegExp, Error };
vm.createContext(sandbox);
vm.runInContext(code, sandbox);

// ---------- 測試 ----------

let pass = 0, failCount = 0;
function check(label, cond, detail) {
  if (cond) { pass++; console.log('  ✓ ' + label); }
  else { failCount++; console.log('  ✗ ' + label + (detail ? ' → ' + detail : '')); }
}

/** 重置試算表與限流快取。
 *  限流（每分鐘 20 次）是正確功能，但批量測試會被它擋掉，
 *  所以每個測試段落前重置快取；限流本身另外在第 7 段單獨驗證。 */
function reset() { rows = []; cacheStore = {}; }

function post(data) {
  const out = sandbox.doPost({ postData: { contents: JSON.stringify(data) } });
  return JSON.parse(out.getContent());
}

console.log('\n=== 1. 輸入檢查（四種錯誤情境）===');

let r = post({ name: '', email: 'a@b.com', identity: '學士班', agree: true });
check('姓名空白被擋，且錯誤指向 name 欄位', !r.ok && r.field === 'name', JSON.stringify(r));

r = post({ name: '王小明', email: '', identity: '學士班', agree: true });
check('Email 空白被擋，錯誤指向 email', !r.ok && r.field === 'email', JSON.stringify(r));

r = post({ name: '王小明', email: 'abc', identity: '學士班', agree: true });
check('Email 格式錯（abc）被擋', !r.ok && r.field === 'email', JSON.stringify(r));

r = post({ name: '王小明', email: 'a@b', identity: '學士班', agree: true });
check('Email 缺網域（a@b）被擋', !r.ok && r.field === 'email', JSON.stringify(r));

r = post({ name: '王小明', email: 'a@b.com', identity: '', agree: true });
check('身分未選被擋，錯誤指向 identity', !r.ok && r.field === 'identity', JSON.stringify(r));

r = post({ name: '王小明', email: 'a@b.com', identity: '外星人', agree: true });
check('身分不在允許清單被擋', !r.ok && r.field === 'identity', JSON.stringify(r));

r = post({ name: '王小明', email: 'a@b.com', identity: '學士班', agree: false });
check('未勾個資同意被擋，錯誤指向 agree', !r.ok && r.field === 'agree', JSON.stringify(r));

r = post({ name: '王'.repeat(21), email: 'a@b.com', identity: '學士班', agree: true });
check('姓名超過 20 字被擋', !r.ok && r.field === 'name', JSON.stringify(r));

console.log('\n=== 2. 正常報名 ===');

reset();
r = post({ name: '王小明', email: 'student@asia.edu.tw', identity: '學士班', agree: true });
check('正常報名回 ok:true', r.ok === true, JSON.stringify(r));
check('回傳已報名人數為 1', r.count === 1, JSON.stringify(r));
check('資料真的寫進試算表（第 2 列）', rows.length === 2 && rows[1][1] === '王小明',
      JSON.stringify(rows));
check('寫入欄位順序正確（時間、姓名、Email、身分、同意）',
      rows.length === 2 && rows[1].length === 5 && rows[1][2] === 'student@asia.edu.tw',
      JSON.stringify(rows[1]));

console.log('\n=== 3. 重複報名 ===');

r = post({ name: '王小明', email: 'student@asia.edu.tw', identity: '學士班', agree: true });
check('同一 Email 第二次報名被擋', !r.ok && r.field === 'email', JSON.stringify(r));
check('擋掉後試算表沒有多一筆', rows.length === 2, 'rows=' + rows.length);

r = post({ name: '李小華', email: 'STUDENT@ASIA.EDU.TW', identity: '碩士班', agree: true });
check('大小寫不同的同一 Email 也算重複', !r.ok && r.field === 'email', JSON.stringify(r));

console.log('\n=== 4. 額滿 ===');

// 直接預填 100 筆，而不是走 100 次 doPost。
// 原因：後端有每分鐘 20 次的限流（這是正確功能），走迴圈必然在第 21 筆被擋，
// 屆時「第 101 人被擋」是因為限流而不是額滿，測試會假通過。
reset();
rows.push(['報名時間', '姓名', 'Email', '身分', '同意個資']);   // 第一列欄位名稱
for (let i = 0; i < 100; i++) {
  rows.push([new Date(), '測試' + i, 'u' + i + '@example.com', '學士班', 'Y']);
}
check('試算表已有 100 筆報名（剛好額滿）', rows.length === 101, 'rows=' + (rows.length - 1));

r = post({ name: '第101人', email: 'overflow@example.com', identity: '學士班', agree: true });
check('第 101 人被擋（額滿）', !r.ok, JSON.stringify(r));
check('額滿訊息提到上限 100 人', !r.ok && /100/.test(r.message), JSON.stringify(r));
check('額滿時試算表沒有再多一筆', rows.length === 101, 'rows=' + rows.length);

console.log('\n=== 5. doGet 只回人數不回名單 ===');

const doGetOut = JSON.parse(sandbox.doGet().getContent());
check('doGet 回 ok:true', doGetOut.ok === true, JSON.stringify(doGetOut));
check('doGet 有回 registered 人數', typeof doGetOut.registered === 'number', JSON.stringify(doGetOut));
check('doGet 沒有回報名名單（無 rows/data 欄位）',
      doGetOut.rows === undefined && doGetOut.data === undefined, JSON.stringify(doGetOut));

console.log('\n=== 6. 內部測試函式可執行 ===');
check('testDoPost 存在且是函式', typeof sandbox.testDoPost === 'function');
check('testValidation 存在且是函式', typeof sandbox.testValidation === 'function');
check('isValidEmail 正確判斷', sandbox.isValidEmail('a@b.com') === true
      && sandbox.isValidEmail('abc') === false
      && sandbox.isValidEmail('a@b') === false);

console.log('\n=== 7. 速率限制（每分鐘 20 次）===');

reset();
let blocked = null;
for (let i = 0; i < 25; i++) {
  const res = post({ name: '限流' + i, email: 'rl' + i + '@example.com', identity: '學士班', agree: true });
  if (!res.ok && /頻繁/.test(res.message)) { blocked = i; break; }
}
check('第 21 次左右會被限流擋下', blocked !== null && blocked >= 19 && blocked <= 21,
      'blocked at index=' + blocked);
check('限流訊息清楚告知要等一分鐘',
      blocked !== null && /一分鐘/.test(post({ name: 'x', email: 'x@y.com', identity: '學士班', agree: true }).message || ''));

console.log('\n=== 8. 成功訊息筆數語意（字串串接回歸測試）===');

reset();
const s1 = post({ name: '甲', email: 'seq1@asia.edu.tw', identity: '學士班', agree: true });
const s2 = post({ name: '乙', email: 'seq2@asia.edu.tw', identity: '碩士班', agree: true });
check('第一筆顯示「第 1 筆」而不是「第 01 筆」（+ 不可被當成字串串接）',
      /第 1 筆/.test(s1.message), JSON.stringify({ first: s1.message }));
check('第二筆顯示「第 2 筆」，且與 count 一致',
      /第 2 筆/.test(s2.message) && s2.count === 2
      && s2.message.indexOf('第 ' + s2.count + ' 筆') !== -1,
      JSON.stringify({ second: s2.message, count: s2.count }));

console.log('\n' + '='.repeat(46));
console.log('結果：' + pass + ' 通過 / ' + failCount + ' 失敗');
console.log('='.repeat(46) + '\n');
process.exit(failCount === 0 ? 0 : 1);