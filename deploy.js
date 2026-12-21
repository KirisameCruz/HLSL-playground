#!/usr/bin/env node
/**
 * Zero-dependency atomic deployment script for hlsl-playground.html -> shader.drunk-with-kirisame.xyz
 * Steps: Validate inline JS -> gzip compress -> 10KB base64 chunk upload with retry -> SHA256 verify -> atomic mv
 */
const fs = require('fs');
const path = require('path');
const os = require('os');
const zlib = require('zlib');
const crypto = require('crypto');
const { execFileSync } = require('child_process');

const HTML_FILE = path.join(__dirname, 'hlsl-playground.html');
const ASSETS_DIR = path.join(__dirname, 'assets');
const HOST = 'ubuntu@168.110.44.212';
const REMOTE_ROOT = '/var/www/shader';
const REMOTE_BACKUP_DIR = '/var/www/shader_backups';
const REMOTE_TARGET = `${REMOTE_ROOT}/index.html`;
const CHUNK_SIZE = 16 * 1024; // 16KB base64 chunks
const MAX_RETRIES = 4;

function findSshKey() {
  const sshDir = path.join(os.homedir(), '.ssh');
  const candidates = [
    path.join(sshDir, 'oci_sillytavern_arm_ed25519'),
    path.join(sshDir, 'oci_sillytavern_ed25519'),
  ];
  for (const p of candidates) {
    if (fs.existsSync(p)) return p;
  }
  throw new Error(`No OCI SSH key found in ${sshDir} (checked: ${candidates.join(', ')})`);
}

function sshRun(keyPath, remoteCmd, stdinData) {
  const args = [
    '-o', 'BatchMode=yes',
    '-o', 'ConnectTimeout=12',
    '-o', 'ServerAliveInterval=10',
    '-i', keyPath,
    HOST,
    remoteCmd,
  ];
  return execFileSync('ssh', args, {
    input: stdinData,
    encoding: 'utf8',
    stdio: ['pipe', 'pipe', 'pipe'],
  }).trim();
}

function sshRetry(keyPath, remoteCmd, stdinData, label) {
  let lastErr = null;
  for (let attempt = 1; attempt <= MAX_RETRIES; attempt++) {
    try {
      return sshRun(keyPath, remoteCmd, stdinData);
    } catch (err) {
      lastErr = err;
      console.warn(`[retry ${attempt}/${MAX_RETRIES}] ${label}: ${err.message.split('\n')[0]}`);
    }
  }
  throw lastErr;
}

function validateInlineJS(html) {
  const scripts = [...html.matchAll(/<script([^>]*)>([\s\S]*?)<\/script>/gi)]
    .filter(m => !/importmap/i.test(m[1]) && !/\bsrc=/i.test(m[1]));
  if (scripts.length === 0) throw new Error('No inline script found to validate');
  scripts.forEach((m, i) => {
    new Function(m[2]);
    console.log(`[1/5] Inline script #${i} syntax OK (${m[2].length} chars)`);
  });
}

function syncFileAtomic(keyPath, localPath, remotePath, label) {
  const rawBuf = fs.readFileSync(localPath);
  const localSha = crypto.createHash('sha256').update(rawBuf).digest('hex');

  // Check if remote already matches SHA256 to skip redundant asset upload
  const existingSha = sshRetry(
    keyPath,
    `[ -f "${remotePath}" ] && sha256sum "${remotePath}" | awk '{print $1}' || echo MISSING`,
    undefined,
    `check ${label}`
  );
  if (existingSha === localSha) {
    console.log(`[skip] ${label} already up-to-date (${localSha.slice(0, 16)}...)`);
    return;
  }

  const gzBuf = zlib.gzipSync(rawBuf, { level: 9 });
  const b64 = gzBuf.toString('base64');
  console.log(`[upload] ${label}: ${rawBuf.length} B, gzipped: ${gzBuf.length} B, SHA256: ${localSha.slice(0, 16)}...`);

  const tmpBase = `/tmp/shader_deploy_${Date.now()}_${Math.random().toString(36).slice(2, 6)}`;
  const tmpB64 = `${tmpBase}.gz.b64`;
  const tmpFile = `${tmpBase}.bin`;

  sshRetry(keyPath, `rm -f ${tmpB64} ${tmpFile} && : > ${tmpB64}`, undefined, `init ${label}`);
  const totalChunks = Math.ceil(b64.length / CHUNK_SIZE);
  for (let i = 0; i < totalChunks; i++) {
    const chunk = b64.slice(i * CHUNK_SIZE, (i + 1) * CHUNK_SIZE);
    sshRetry(keyPath, `cat >> ${tmpB64}`, chunk, `${label} chunk ${i + 1}/${totalChunks}`);
    process.stdout.write(`      ${label} ${i + 1}/${totalChunks}\r`);
  }
  console.log('');

  const remoteSha = sshRetry(
    keyPath,
    `base64 -d ${tmpB64} | gzip -dc > ${tmpFile} && sha256sum ${tmpFile} | awk '{print $1}'`,
    undefined,
    `verify ${label}`
  );
  if (remoteSha !== localSha) {
    sshRun(keyPath, `rm -f ${tmpB64} ${tmpFile}`);
    throw new Error(`${label} SHA256 mismatch! local=${localSha} remote=${remoteSha}`);
  }

  const remoteDir = path.posix.dirname(remotePath);
  if (remotePath === REMOTE_TARGET) {
    sshRetry(
      keyPath,
      `if [ -f "${remotePath}" ]; then sudo mkdir -p "${REMOTE_BACKUP_DIR}" && sudo cp -p "${remotePath}" "${REMOTE_BACKUP_DIR}/index_$(date +%Y%m%d_%H%M%S).html" && ls -1t "${REMOTE_BACKUP_DIR}"/index_*.html 2>/dev/null | tail -n +11 | xargs -r sudo rm -f; fi`,
      undefined,
      `backup ${label}`
    );
    console.log(`[backup] remote backup saved under ${REMOTE_BACKUP_DIR} (keeping latest 10)`);
  }
  sshRetry(
    keyPath,
    `sudo mkdir -p "${remoteDir}" && chmod 644 ${tmpFile} && sudo mv -f ${tmpFile} "${remotePath}" && rm -f ${tmpB64} && ls -lh "${remotePath}"`,
    undefined,
    `install ${label}`
  );
  console.log(`[ok] ${label} synced (${remoteSha.slice(0, 16)}...)`);
}

function pullIndexFromRemote(keyPath) {
  console.log(`[pull] Fetching ${REMOTE_TARGET} ...`);
  const remoteSha = sshRetry(
    keyPath,
    `sha256sum "${REMOTE_TARGET}" | awk '{print $1}'`,
    undefined,
    'check remote sha'
  );
  const b64 = sshRetry(
    keyPath,
    `gzip -9c "${REMOTE_TARGET}" | base64 -w0`,
    undefined,
    'download index.html'
  );
  const rawBuf = zlib.gunzipSync(Buffer.from(b64, 'base64'));
  const pulledSha = crypto.createHash('sha256').update(rawBuf).digest('hex');
  if (pulledSha !== remoteSha) {
    throw new Error(`Pull SHA256 mismatch! remote=${remoteSha} pulled=${pulledSha}`);
  }
  if (fs.existsSync(HTML_FILE)) {
    const bakPath = path.join(__dirname, 'hlsl-playground.local.bak.html');
    fs.copyFileSync(HTML_FILE, bakPath);
    console.log(`[backup] Saved existing local file to ${bakPath}`);
  }
  fs.writeFileSync(HTML_FILE, rawBuf);
  console.log(`[ok] Pulled ${rawBuf.length} B (SHA256: ${pulledSha.slice(0, 16)}...) -> ${HTML_FILE}`);
}

function main() {
  const keyPath = findSshKey();
  console.log(`Using SSH key: ${keyPath}`);

  if (process.argv.includes('--pull')) {
    pullIndexFromRemote(keyPath);
    return;
  }

  if (!fs.existsSync(HTML_FILE)) {
    throw new Error(`File not found: ${HTML_FILE}`);
  }
  const html = fs.readFileSync(HTML_FILE, 'utf8');
  validateInlineJS(html);

  syncFileAtomic(keyPath, HTML_FILE, REMOTE_TARGET, 'index.html');

  if (fs.existsSync(ASSETS_DIR)) {
    for (const name of fs.readdirSync(ASSETS_DIR)) {
      const localAsset = path.join(ASSETS_DIR, name);
      if (fs.statSync(localAsset).isFile()) {
        syncFileAtomic(keyPath, localAsset, `${REMOTE_ROOT}/assets/${name}`, `assets/${name}`);
      }
    }
  }

  console.log('Deploy succeeded! Live at: https://shader.drunk-with-kirisame.xyz');
}

main();
