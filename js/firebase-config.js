// 作業 2A — Firebase Web App 設定
// ⚠ 这三个值由本人在 Firebase Console → 專案設定 → 一般 → 你的應用程式 取得後填入。
//    （Web API key 本来就不是机密，但为求严谨，PDF 内会说明它搭配 Firestore Rules 使用。）
export const FIREBASE_CONFIG = {
  apiKey:     '__FILL_API_KEY__',      // 例：AIza...
  authDomain: '__FILL_PROJECT.firebaseapp.com',
  projectId:  'hw3-b07b9',
  appId:      '__FILL_APP_ID',         // 例：1:123456789:web:abc123
};

// Firestore .collection 名称与容量上限（与原 Apps Script 版一致）
export const COLLECTION = 'signups';
export const CAPACITY   = 100;