#!/usr/bin/env node
/**
 * Zero-dependency HLSL Playground Cloud Sync Microservice (Scheme A: ID + Passcode)
 * Built-ins only: http, fs, path, crypto
 */
const http = require('http');
const fs = require('fs');
const path = require('path');
const crypto = require('crypto');

const PORT = parseInt(process.env.PORT || '8787', 10);
const HOST = process.env.HOST || '127.0.0.1';
const DATA_DIR = process.env.DATA_DIR || '/var/lib/shader-sync';
const USERS_DIR = path.join(DATA_DIR, 'users');
const SNAPSHOTS_DIR = path.join(DATA_DIR, 'snapshots');
const SECRET_FILE = path.join(DATA_DIR, '.secret');

const MAX_BODY_BYTES = 5 * 1024 * 1024; // 5 MB
const MAX_SNAPSHOTS = 15;
const TOKEN_TTL_MS = 90 * 24 * 60 * 60 * 1000; // 90 days
const TOMBSTONE_TTL_MS = 90 * 24 * 60 * 60 * 1000; // 90 days
const RATE_WINDOW_MS = 5 * 60 * 1000; // 5 min
const RATE_MAX_FAILS = 20;

const ID_RE = /^[a-z0-9_-]{2,32}$/;
const SNAPSHOT_NAME_RE = /^[0-9TZ_-]+_r\d+\.json$/;

fs.mkdirSync(USERS_DIR, { recursive: true, mode: 0o700 });
fs.mkdirSync(SNAPSHOTS_DIR, { recursive: true, mode: 0o700 });

function loadOrCreateSecret() {
  if (fs.existsSync(SECRET_FILE)) {
    const raw = fs.readFileSync(SECRET_FILE, 'utf8').trim();
    if (raw.length >= 32) return Buffer.from(raw, 'hex');
  }
  const secret = crypto.randomBytes(32);
  fs.writeFileSync(SECRET_FILE, secret.toString('hex'), { mode: 0o600 });
  return secret;
}

const HMAC_SECRET = loadOrCreateSecret();
const authFailures = new Map(); // ip -> { count, resetAt }

function getClientIp(req) {
  const fwd = req.headers['x-forwarded-for'];
  if (typeof fwd === 'string' && fwd.trim()) {
    return fwd.split(',')[0].trim();
  }
  return req.socket.remoteAddress || 'unknown';
}

function isRateLimited(ip) {
  const rec = authFailures.get(ip);
  if (!rec) return false;
  if (Date.now() > rec.resetAt) {
    authFailures.delete(ip);
    return false;
  }
  return rec.count >= RATE_MAX_FAILS;
}

function recordAuthFailure(ip) {
  const now = Date.now();
  const rec = authFailures.get(ip);
  if (!rec || now > rec.resetAt) {
    authFailures.set(ip, { count: 1, resetAt: now + RATE_WINDOW_MS });
  } else {
    rec.count++;
  }
}

function clearAuthFailure(ip) {
  authFailures.delete(ip);
}

function writeJsonAtomic(filePath, obj) {
  fs.mkdirSync(path.dirname(filePath), { recursive: true, mode: 0o700 });
  const tmp = `${filePath}.tmp.${process.pid}.${Date.now()}`;
  fs.writeFileSync(tmp, JSON.stringify(obj), { mode: 0o600 });
  fs.renameSync(tmp, filePath);
}

function userFilePath(id) {
  return path.join(USERS_DIR, `${id}.json`);
}

function userSnapshotDir(id) {
  return path.join(SNAPSHOTS_DIR, id);
}

function hashPasscode(passcode, saltHex) {
  const salt = saltHex || crypto.randomBytes(16).toString('hex');
  const hash = crypto.scryptSync(passcode, salt, 32).toString('hex');
  return { salt, hash };
}

function verifyPasscode(passcode, saltHex, expectedHex) {
  try {
    const derived = crypto.scryptSync(passcode, saltHex, 32);
    const expected = Buffer.from(expectedHex, 'hex');
    if (derived.length !== expected.length) return false;
    return crypto.timingSafeEqual(derived, expected);
  } catch (_) {
    return false;
  }
}

function b64urlEncode(buf) {
  return Buffer.from(buf).toString('base64')
    .replace(/\+/g, '-').replace(/\//g, '_').replace(/=+$/g, '');
}

function b64urlDecode(str) {
  let s = String(str).replace(/-/g, '+').replace(/_/g, '/');
  while (s.length % 4) s += '=';
  return Buffer.from(s, 'base64');
}

function signToken(id, passHash) {
  const now = Date.now();
  const payload = {
    id,
    iat: now,
    exp: now + TOKEN_TTL_MS,
    v: passHash.slice(0, 12),
  };
  const body = b64urlEncode(JSON.stringify(payload));
  const sig = b64urlEncode(crypto.createHmac('sha256', HMAC_SECRET).update(body).digest());
  return `${body}.${sig}`;
}

function verifyToken(authHeader) {
  if (!authHeader || typeof authHeader !== 'string') return null;
  const m = authHeader.match(/^Bearer\s+(.+)$/i);
  if (!m) return null;
  const parts = m[1].trim().split('.');
  if (parts.length !== 2) return null;
  const [body, sig] = parts;
  const expectedSig = b64urlEncode(crypto.createHmac('sha256', HMAC_SECRET).update(body).digest());
  const a = Buffer.from(sig);
  const b = Buffer.from(expectedSig);
  if (a.length !== b.length || !crypto.timingSafeEqual(a, b)) return null;
  try {
    const payload = JSON.parse(b64urlDecode(body).toString('utf8'));
    if (!payload || !ID_RE.test(payload.id || '')) return null;
    if (typeof payload.exp !== 'number' || Date.now() > payload.exp) return null;
    const fp = userFilePath(payload.id);
    if (!fs.existsSync(fp)) return null;
    const user = JSON.parse(fs.readFileSync(fp, 'utf8'));
    if (!user || user.passHash.slice(0, 12) !== payload.v) return null;
    return { user, filePath: fp };
  } catch (_) {
    return null;
  }
}

function sanitizeArray(arr, maxLen = 500) {
  if (!Array.isArray(arr)) return [];
  return arr.slice(0, maxLen).filter((x) => x && typeof x === 'object' && typeof x.id === 'string' && x.id.trim());
}

function sanitizeDeletedIds(obj) {
  const out = {};
  const cutoff = Date.now() - TOMBSTONE_TTL_MS;
  if (!obj || typeof obj !== 'object') return out;
  for (const [k, v] of Object.entries(obj)) {
    const ts = Number(v);
    if (typeof k === 'string' && k.length > 0 && k.length <= 128 && Number.isFinite(ts) && ts > cutoff) {
      out[k] = ts;
    }
  }
  return out;
}

function mergeById(remoteArr, incomingArr, deletedIds) {
  const map = new Map();
  for (const item of remoteArr) {
    const ts = Number(item.updatedAt) || 0;
    if (deletedIds[item.id] && deletedIds[item.id] > ts) continue;
    map.set(item.id, item);
  }
  for (const item of incomingArr) {
    const ts = Number(item.updatedAt) || 0;
    if (deletedIds[item.id] && deletedIds[item.id] > ts) continue;
    const prev = map.get(item.id);
    if (!prev || ts >= (Number(prev.updatedAt) || 0)) {
      map.set(item.id, item);
    }
  }
  return Array.from(map.values());
}

function mergeLibraryData(remoteData, incoming) {
  const rDeleted = sanitizeDeletedIds(remoteData.deletedIds);
  const iDeleted = sanitizeDeletedIds(incoming.deletedIds);
  const mergedDeleted = { ...rDeleted };
  for (const [id, ts] of Object.entries(iDeleted)) {
    if (!mergedDeleted[id] || ts > mergedDeleted[id]) {
      mergedDeleted[id] = ts;
    }
  }
  const folders = mergeById(
    sanitizeArray(remoteData.folders),
    sanitizeArray(incoming.folders),
    mergedDeleted
  );
  const works = mergeById(
    sanitizeArray(remoteData.works),
    sanitizeArray(incoming.works),
    mergedDeleted
  );
  works.sort((a, b) => (Number(b.updatedAt) || 0) - (Number(a.updatedAt) || 0));
  return { folders, works, deletedIds: mergedDeleted };
}

function dataFingerprint(d) {
  return crypto.createHash('sha256')
    .update(JSON.stringify({ folders: d.folders || [], works: d.works || [], deletedIds: d.deletedIds || {} }))
    .digest('hex');
}

function listSnapshots(id) {
  const dir = userSnapshotDir(id);
  if (!fs.existsSync(dir)) return [];
  const files = fs.readdirSync(dir)
    .filter((n) => SNAPSHOT_NAME_RE.test(n))
    .sort()
    .reverse()
    .slice(0, MAX_SNAPSHOTS);
  const out = [];
  for (const name of files) {
    try {
      const snap = JSON.parse(fs.readFileSync(path.join(dir, name), 'utf8'));
      out.push({
        name,
        time: snap.savedAt || 0,
        revision: snap.revision || 0,
        worksCount: Array.isArray(snap.works) ? snap.works.length : 0,
        foldersCount: Array.isArray(snap.folders) ? snap.folders.length : 0,
      });
    } catch (_) {}
  }
  return out;
}

function saveSnapshot(id, data) {
  const dir = userSnapshotDir(id);
  fs.mkdirSync(dir, { recursive: true, mode: 0o700 });
  const stamp = new Date().toISOString().replace(/[:.]/g, '-');
  const rev = Number(data.revision) || 0;
  const name = `${stamp}_r${rev}.json`;
  writeJsonAtomic(path.join(dir, name), {
    savedAt: Date.now(),
    revision: rev,
    folders: data.folders || [],
    works: data.works || [],
    deletedIds: data.deletedIds || {},
  });
  const all = fs.readdirSync(dir)
    .filter((n) => SNAPSHOT_NAME_RE.test(n))
    .sort()
    .reverse();
  for (const old of all.slice(MAX_SNAPSHOTS)) {
    try { fs.unlinkSync(path.join(dir, old)); } catch (_) {}
  }
}

function publicUserData(user) {
  const d = user.data || {};
  return {
    folders: Array.isArray(d.folders) ? d.folders : [],
    works: Array.isArray(d.works) ? d.works : [],
    deletedIds: d.deletedIds && typeof d.deletedIds === 'object' ? d.deletedIds : {},
    revision: Number(d.revision) || 0,
    updatedAt: Number(d.updatedAt) || 0,
  };
}

function sendJson(res, status, payload) {
  const body = JSON.stringify(payload);
  res.writeHead(status, {
    'Content-Type': 'application/json; charset=utf-8',
    'Cache-Control': 'no-store',
    'Content-Length': Buffer.byteLength(body),
  });
  res.end(body);
}

function readJsonBody(req) {
  return new Promise((resolve, reject) => {
    const chunks = [];
    let total = 0;
    req.on('data', (chunk) => {
      total += chunk.length;
      if (total > MAX_BODY_BYTES) {
        reject(Object.assign(new Error('请求体过大（上限 5MB）'), { status: 413 }));
        req.destroy();
        return;
      }
      chunks.push(chunk);
    });
    req.on('end', () => {
      if (chunks.length === 0) return resolve({});
      try {
        resolve(JSON.parse(Buffer.concat(chunks).toString('utf8')));
      } catch (_) {
        reject(Object.assign(new Error('JSON 格式无效'), { status: 400 }));
      }
    });
    req.on('error', reject);
  });
}

const server = http.createServer(async (req, res) => {
  const url = new URL(req.url || '/', `http://${req.headers.host || 'localhost'}`);
  const pathname = url.pathname;
  const method = req.method || 'GET';

  try {
    if (method === 'GET' && pathname === '/api/health') {
      return sendJson(res, 200, { ok: true, service: 'shader-sync', time: Date.now() });
    }

    if (method === 'POST' && pathname === '/api/auth') {
      const ip = getClientIp(req);
      if (isRateLimited(ip)) {
        return sendJson(res, 429, { ok: false, error: '失败次数过多，请 5 分钟后再试' });
      }
      const body = await readJsonBody(req);
      const id = String(body.id || '').trim().toLowerCase();
      const passcode = String(body.passcode || '');

      if (!ID_RE.test(id)) {
        return sendJson(res, 400, { ok: false, error: '账号 ID 需为 2~32 位小写字母、数字、下划线或短横线' });
      }
      if (passcode.length < 4 || passcode.length > 64) {
        return sendJson(res, 400, { ok: false, error: '口令长度需为 4~64 个字符' });
      }

      const fp = userFilePath(id);
      if (!fs.existsSync(fp)) {
        const { salt, hash } = hashPasscode(passcode);
        const now = Date.now();
        const user = {
          id,
          salt,
          passHash: hash,
          createdAt: now,
          data: { folders: [], works: [], deletedIds: {}, revision: 0, updatedAt: now },
        };
        writeJsonAtomic(fp, user);
        clearAuthFailure(ip);
        return sendJson(res, 200, {
          ok: true,
          created: true,
          id,
          token: signToken(id, hash),
          data: publicUserData(user),
          snapshotCount: 0,
        });
      }

      const user = JSON.parse(fs.readFileSync(fp, 'utf8'));
      if (!verifyPasscode(passcode, user.salt, user.passHash)) {
        recordAuthFailure(ip);
        return sendJson(res, 401, { ok: false, error: '口令错误（若想开新账号请换一个 ID）' });
      }
      clearAuthFailure(ip);
      return sendJson(res, 200, {
        ok: true,
        created: false,
        id,
        token: signToken(id, user.passHash),
        data: publicUserData(user),
        snapshotCount: listSnapshots(id).length,
      });
    }

    if (method === 'GET' && pathname === '/api/sync') {
      const auth = verifyToken(req.headers.authorization);
      if (!auth) return sendJson(res, 401, { ok: false, error: '登录已失效，请重新输入 ID 与口令' });
      return sendJson(res, 200, {
        ok: true,
        id: auth.user.id,
        data: publicUserData(auth.user),
        snapshotCount: listSnapshots(auth.user.id).length,
      });
    }

    if (method === 'POST' && pathname === '/api/sync') {
      const auth = verifyToken(req.headers.authorization);
      if (!auth) return sendJson(res, 401, { ok: false, error: '登录已失效，请重新输入 ID 与口令' });
      const body = await readJsonBody(req);
      const mode = body.mode === 'overwrite' ? 'overwrite' : 'merge';
      const remoteData = publicUserData(auth.user);
      const prevHash = dataFingerprint(remoteData);

      const nextCore = mode === 'overwrite'
        ? {
            folders: sanitizeArray(body.folders),
            works: sanitizeArray(body.works).sort((a, b) => (Number(b.updatedAt) || 0) - (Number(a.updatedAt) || 0)),
            deletedIds: sanitizeDeletedIds(body.deletedIds),
          }
        : mergeLibraryData(remoteData, body);

      const nextHash = dataFingerprint(nextCore);
      const changed = nextHash !== prevHash;
      if (changed) {
        if (remoteData.revision > 0 || remoteData.works.length > 0 || remoteData.folders.length > 0) {
          saveSnapshot(auth.user.id, remoteData);
        }
        auth.user.data = {
          ...nextCore,
          revision: remoteData.revision + 1,
          updatedAt: Date.now(),
        };
        writeJsonAtomic(auth.filePath, auth.user);
      }
      return sendJson(res, 200, {
        ok: true,
        id: auth.user.id,
        changed,
        data: publicUserData(auth.user),
        snapshotCount: listSnapshots(auth.user.id).length,
      });
    }

    if (method === 'GET' && pathname === '/api/snapshots') {
      const auth = verifyToken(req.headers.authorization);
      if (!auth) return sendJson(res, 401, { ok: false, error: '登录已失效，请重新输入 ID 与口令' });
      return sendJson(res, 200, {
        ok: true,
        id: auth.user.id,
        snapshots: listSnapshots(auth.user.id),
      });
    }

    if (method === 'POST' && pathname === '/api/snapshots/restore') {
      const auth = verifyToken(req.headers.authorization);
      if (!auth) return sendJson(res, 401, { ok: false, error: '登录已失效，请重新输入 ID 与口令' });
      const body = await readJsonBody(req);
      const name = String(body.name || '');
      if (!SNAPSHOT_NAME_RE.test(name)) {
        return sendJson(res, 400, { ok: false, error: '快照文件名无效' });
      }
      const snapPath = path.join(userSnapshotDir(auth.user.id), name);
      if (!fs.existsSync(snapPath)) {
        return sendJson(res, 404, { ok: false, error: '快照不存在' });
      }
      const snap = JSON.parse(fs.readFileSync(snapPath, 'utf8'));
      const remoteData = publicUserData(auth.user);
      saveSnapshot(auth.user.id, remoteData);
      auth.user.data = {
        folders: sanitizeArray(snap.folders),
        works: sanitizeArray(snap.works),
        deletedIds: sanitizeDeletedIds(snap.deletedIds),
        revision: remoteData.revision + 1,
        updatedAt: Date.now(),
      };
      writeJsonAtomic(auth.filePath, auth.user);
      return sendJson(res, 200, {
        ok: true,
        id: auth.user.id,
        data: publicUserData(auth.user),
        snapshotCount: listSnapshots(auth.user.id).length,
      });
    }

    return sendJson(res, 404, { ok: false, error: 'Not found' });
  } catch (err) {
    const status = err && err.status ? err.status : 500;
    if (status >= 500) console.error('[sync-server error]', err);
    return sendJson(res, status, { ok: false, error: (err && err.message) || '服务器内部错误' });
  }
});

server.listen(PORT, HOST, () => {
  console.log(`[shader-sync] listening on http://${HOST}:${PORT} (data: ${DATA_DIR})`);
});
