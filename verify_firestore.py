#!/usr/bin/env python3
"""作業 2A — Firestore 服務端驗證腳本（只用 stdlib + cryptography）。

用 Firebase Admin SDK 服務帳戶金鑰鑄 OAuth2 token，直接打 Firestore REST API，
用來在「前端送出一筆之後」從服務端證明資料真的寫進去了、且筆數對得上。

用法：
  export FS_KEY=/path/to/hw3-b07b9-firebase-adminsdk-*.json
  python3 verify_firestore.py list                 # 列出 signups 全部文件
  python3 verify_firestore.py count                # 只報筆數
  python3 verify_firestore.py add 姓名 email        # 寫一筆測試資料（服務端）
  python3 verify_firestore.py query <emailHash64>   # 用 REST runQuery 查指定 hash

注意：金鑰只從環境變數 FS_KEY 讀取，不寫死在檔案裏、不進 git。
"""
import base64, hashlib, json, os, sys, time, urllib.error, urllib.parse, urllib.request
from typing import cast
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import padding

KEY_PATH = os.environ.get('FS_KEY')
PROJECT  = os.environ.get('FS_PROJECT', 'hw3-b07b9')
DB       = '(default)'
COLL     = 'signups'
BASE     = f'https://firestore.googleapis.com/v1/projects/{PROJECT}/databases/{DB}'


def access_token() -> str:
    k = json.load(open(KEY_PATH))
    now = int(time.time())
    b64 = lambda d: base64.urlsafe_b64encode(d).rstrip(b'=').decode()
    head = b64(json.dumps({'alg': 'RS256', 'typ': 'JWT', 'kid': k['private_key_id']},
                          separators=(',', ':')).encode())
    claims = {'iss': k['client_email'], 'sub': k['client_email'],
              'aud': 'https://oauth2.googleapis.com/token', 'iat': now, 'exp': now + 3600,
              'scope': 'https://www.googleapis.com/auth/datastore'}
    body = b64(json.dumps(claims, separators=(',', ':')).encode())
    key = cast(serialization.PrivateKey,
               serialization.load_pem_private_key(k['private_key'].encode(), password=None))
    sig = base64.urlsafe_b64encode(
        key.sign(f'{head}.{body}'.encode(), padding.PKCS1v15(), hashes.SHA256())).rstrip(b'=').decode()
    req = urllib.request.Request('https://oauth2.googleapis.com/token', data=urllib.parse.urlencode(
        {'grant_type': 'urn:ietf:params:oauth:grant-type:jwt-bearer', 'assertion': f'{head}.{body}.{sig}'}).encode())
    return json.load(urllib.request.urlopen(req, timeout=30))['access_token']


def call(method: str, url: str, tok: str, payload=None):
    req = urllib.request.Request(url, method=method,
                                headers={'Authorization': f'Bearer {tok}',
                                         'Content-Type': 'application/json'},
                                data=json.dumps(payload).encode() if payload else None)
    try:
        r = urllib.request.urlopen(req, timeout=45)
        return r.status, json.loads(r.read().decode() or '{}')
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read().decode() or '{}')


def main():
    global KEY_PATH
    if not KEY_PATH or not os.path.exists(KEY_PATH):
        sys.exit('請先 export FS_KEY=<服務帳戶金鑰路徑>')
    assert isinstance(KEY_PATH, str)
    cmd = sys.argv[1] if len(sys.argv) > 1 else 'count'
    tok = access_token()

    if cmd == 'list':
        code, data = call('GET', f'{BASE}/documents/{COLL}?pageSize=200', tok)
        if code != 200:
            print(f'HTTP {code} — 讀取失敗：', data.get('error', {}).get('message', data)[:160]); return
        docs = data.get('documents', [])
        print(f'HTTP {code} — signups 共 {len(docs)} 筆')
        for d in docs:
            f = d.get('fields', {})
            print('  ', d['name'].split('/')[-1][:16] + '…',
                  {k: (v.get('stringValue') or v.get('booleanValue') or v.get('mapValue', {}).get('fields'))
                   for k, v in f.items()})

    elif cmd == 'count':
        code, data = call('GET', f'{BASE}/documents/{COLL}?pageSize=1', tok)
        print(f'HTTP {code} — estimate 筆數：{data.get("estimate", "?")}（REST 的 estimate 為近似值，'
              f'精確筆數請用 list）' if code == 200 else f'HTTP {code} — {data}')

    elif cmd == 'add':
        name, email = sys.argv[2], sys.argv[3]
        h = hashlib.sha256(email.strip().lower().encode()).hexdigest()
        payload = {'fields': {
            'name': {'stringValue': name}, 'emailHash': {'stringValue': h},
            'masked': {'stringValue': email[0] + '*' * (len(email.split('@')[0]) - 1) + '@' + email.split('@')[1]},
            'identity': {'stringValue': '碩士班'}, 'agree': {'booleanValue': True},
            'createdAt': {'timestampValue': time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime())}}}
        code, data = call('PATCH', f'{BASE}/documents/{COLL}/{h}', tok, payload)
        print(f'HTTP {code} — 寫入 emailHash={h[:16]}…', 'OK' if code == 200 else data)

    elif cmd == 'query':
        h = sys.argv[2]
        q = {'structuredQuery': {
            'from': [{'collectionId': COLL}],
            'where': {'fieldFilter': {'field': {'fieldPath': 'emailHash'},
                                      'op': 'EQUAL', 'value': {'stringValue': h}}}}}
        code, data = call('POST', f'{BASE}:runQuery', tok, q)
        rows = [r for r in data if 'document' in r] if isinstance(data, list) else []
        print(f'HTTP {code} — 符合該 emailHash 的文件數：{len(rows)}')

    else:
        sys.exit('用法：list | count | add <姓名> <email> | query <emailHash>')


if __name__ == '__main__':
    main()