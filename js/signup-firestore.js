// 作業 2A — 报名送出与名额显示（Firebase Firestore 版，取代原 Apps Script /exec 版）
// 採 modular SDK v13（ESM，从 gstatic CDN 载入了，不需要 bundler）。
// 全程只用 textContent，不用 innerHTML。
import { initializeApp }        from 'https://www.gstatic.com/firebasejs/13.5.0/firebase-app.js';
import { getFirestore, doc, setDoc, getDoc, collection, query, getCountFromServer,
         serverTimestamp, FirestoreError }
                                from 'https://www.gstatic.com/firebasejs/13.5.0/firebase-firestore.js';
import { FIREBASE_CONFIG, COLLECTION, CAPACITY } from './firebase-config.js';

const app  = initializeApp(FIREBASE_CONFIG);
const db   = getFirestore(app);

// ---------- 工具 ----------
// 文件 id 用 email 的 SHA-256：同一 email 重复送会被挡（id 相同 → 已存在），
// 且 id 本身不能反推回 email。
async function sha256Hex(text) {
  const buf = await crypto.subtle.digest('SHA-256', new TextEncoder().encode(text.trim().toLowerCase()));
  return Array.from(new Uint8Array(buf)).map(b => b.toString(16).padStart(2, '0')).join('');
}
function maskEmail(email) {
  const [user, domain] = email.split('@');
  const head = user.slice(0, 1);
  return `${head}${'*'.repeat(Math.max(1, user.length - 1))}@${domain}`;
}

// ---------- 前端验证（与原 validate() 同一套规则，回错误阵列） ----------
export function validate({ name, email, identity, agree }) {
  const errors = [];
  if (!name || name.trim().length === 0)        errors.push({ field: 'name',     msg: '請填入姓名' });
  if (!name || name.trim().length > 50)         errors.push({ field: 'name',     msg: '姓名不得超過 50 字' });
  if (!email || !/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email.trim()))
                                                errors.push({ field: 'email',    msg: '請填入有效的 Email' });
  if (!identity)                                errors.push({ field: 'identity', msg: '請選擇身分' });
  if (!agree)                                   errors.push({ field: 'agree',    msg: '請勾選同意個資處理' });
  return errors;
}

// ---------- 名额（已报／上限） ----------
export async function refreshQuota(quotaEl, fallbackText) {
  try {
    const snap = await getCountFromServer(query(collection(db, COLLECTION)));
    const n = snap.data().count;
    quotaEl.textContent = `${n}／${CAPACITY}（網路報名，${n >= CAPACITY ? '已額滿' : '尚有名額'}）`;
    quotaEl.classList.toggle('quota-full', n >= CAPACITY);
    quotaEl.classList.toggle('quota-open', n < CAPACITY);
  } catch (e) {
    // 读不到就退回公告值，不挡报名流程
    quotaEl.textContent = `${fallbackText}（公告值，未取得即時名額）`;
  }
}

// ---------- 送出报名 ----------
// 回传 { ok, message, field? }，与原本 Apps Script 版的回传结构一致，方便前端沿用错误显示逻辑。
export async function submitSignup({ name, email, identity, agree }) {
  const errors = validate({ name, email, identity, agree });
  if (errors.length) return { ok: false, ...errors[0] };

  try {
    const emailHash = await sha256Hex(email);
    const ref = doc(db, COLLECTION, emailHash);

    // 1) 重复报名检查
    const existing = await getDoc(ref);
    if (existing.exists()) {
      return { ok: false, field: 'email', msg: '這個 Email 已經報名過了，不需要重複填寫' };
    }

    // 2) 额满检查
    const cnt = await getCountFromServer(query(collection(db, COLLECTION)));
    if (cnt.data().count >= CAPACITY) {
      return { ok: false, field: 'capacity', msg: `名額已額滿（上限 ${CAPACITY} 人），本次未能報名` };
    }

    // 3) 写入（email 只存 SHA-256 与遮罩后的型态，不存明文）
    await setDoc(ref, {
      name:      name.trim(),
      emailHash,
      masked:    maskEmail(email.trim()),
      identity,
      agree:     true,
      createdAt: serverTimestamp(),
    });

    const after = await getCountFromServer(query(collection(db, COLLECTION)));
    const n = after.data().count;
    return { ok: true, message: `報名成功！已記錄為第 ${n} 筆，感謝您的參加。` };
  } catch (e) {
    const code = e instanceof FirestoreError ? e.code : String(e);
    return { ok: false, field: 'network',
             msg: `寫入失敗（${code}）：請稍後再試，或與主辦單位聯繫。` };
  }
}