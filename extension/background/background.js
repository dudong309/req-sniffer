/**
 * AsyncFetcher 扩展 - Background Service Worker
 *
 * 职责：
 *   1. 接收 content_script 消息，转发到服务端
 *   2. 三条采集路径：
 *      - 腾讯文档：CDN 链接 → /api/upload
 *      - 摹客：HTML 文件 → /api/upload/file
 *      - 禅道：纯文本 → /api/upload
 *   3. 手工上传：本地文件 → /api/upload/file
 *   4. 管理推送队列和重试
 */

// ── 配置 ────────────────────────────

let SERVER_API_BASE = 'http://localhost:8000/api';
let PLUGIN_TOKEN     = 'req-sniffer-2026';

chrome.storage.sync.get(['serverUrl', 'pluginToken'], (cfg) => {
  if (cfg.serverUrl)  SERVER_API_BASE = cfg.serverUrl;
  if (cfg.pluginToken) PLUGIN_TOKEN  = cfg.pluginToken;
});

// ── 状态 ────────────────────────────

const state = {
  pushQueue: [],
  lastPushTime: 0,
};

// ── 消息路由 ─────────────────────────

chrome.runtime.onMessage.addListener((msg, sender, sendResponse) => {
  const tabId  = sender.tab?.id;
  const tabUrl = sender.tab?.url || sender.url || '';

  // ── 腾讯文档：CDN 链接捕获 ──────────
  if (msg.action === 'TENCENT_DOC_DOWNLOAD_CAPTURED') {
    handleTencentDocDownload(msg, tabUrl)
      .then(resp => sendResponse(resp))
      .catch(err => sendResponse({ success: false, error: err.message }));
    return true;
  }

  // ── 摹客：HTML 捕获 ──────────────
  if (msg.action === 'MOCKPLUS_HTML_CAPTURED') {
    handleMockplusHtml(msg, tabUrl)
      .then(resp => sendResponse(resp))
      .catch(err => sendResponse({ success: false, error: err.message }));
    return true;
  }

  // ── Popup 请求推送 ──────────────
  if (msg.action === 'PUSH_TO_SERVER') {
    chrome.storage.sync.get(['serverUrl', 'pluginToken'], (cfg) => {
      if (cfg.serverUrl)  SERVER_API_BASE = cfg.serverUrl;
      if (cfg.pluginToken) PLUGIN_TOKEN  = cfg.pluginToken;
      pushToServer(msg.payload)
        .then(resp => sendResponse(resp))
        .catch(err => sendResponse({ success: false, error: err.message }));
    });
    return true;
  }

  // ── 手工上传文件 ──────────────
  if (msg.action === 'MANUAL_UPLOAD') {
    handleManualUpload(msg)
      .then(resp => sendResponse(resp))
      .catch(err => sendResponse({ success: false, error: err.message }));
    return true;
  }

  // ── Ping ──────────────────────────
  if (msg.action === 'PING') {
    sendResponse({ success: true, time: Date.now() });
    return false;
  }
});


// ── 事件处理 ──────────────────────────

async function handleTencentDocDownload(msg, tabUrl) {
  console.log('[background] 腾讯文档 CDN 链接已捕获', msg.downloadUrl);
  notifyPopup({ type: 'tencent_doc_download', downloadUrl: msg.downloadUrl, title: msg.title });

  const autoPush = await getSetting('autoPush', false);
  if (autoPush) {
    return await pushJsonToServer({
      source_type: 'tencent_doc',
      title: msg.title || '',
      download_url: msg.downloadUrl,
      file_id: msg.fileId || '',
      url: tabUrl,
    });
  }
  return { success: true, autoPushed: autoPush };
}

async function handleMockplusHtml(msg, tabUrl) {
  console.log('[background] 摹客 HTML 已捕获，大小:', msg.htmlLength);
  notifyPopup({ type: 'mockplus_html', htmlLength: msg.htmlLength });
  return { success: true };
}

async function handleManualUpload(msg) {
  if (!msg.file) {
    return { success: false, error: '未提供文件' };
  }

  const formData = new FormData();
  formData.append('file', msg.file, msg.filename || 'upload.txt');
  formData.append('source_type', msg.sourceType || 'manual_upload');
  formData.append('title', msg.title || msg.filename || '');

  return await pushFileToServer(formData);
}


// ── 与服务端通信 ──────────────────────────

/**
 * JSON 推送：CDN 链接 / 禅道纯文本
 */
async function pushJsonToServer(payload) {
  const url = `${SERVER_API_BASE.replace(/\/+$/, '')}/upload`;
  try {
    const resp = await fetch(url, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        'X-Plugin-Token': PLUGIN_TOKEN,
      },
      body: JSON.stringify(payload),
    });

    if (!resp.ok) {
      const text = await resp.text().catch(() => '');
      throw new Error(`Server ${resp.status}: ${text.substring(0, 200)}`);
    }

    const result = await resp.json();
    console.log('[background] JSON 推送成功:', result);
    return { success: true, ...result };
  } catch (err) {
    console.error('[background] JSON 推送失败:', err.message);
    state.pushQueue.push({ type: 'json', payload, retryCount: 0, lastError: err.message, timestamp: Date.now() });
    return { success: false, error: err.message, queued: true };
  }
}

/**
 * 文件上传：HTML / 手工上传文件
 */
async function pushFileToServer(formData) {
  const url = `${SERVER_API_BASE.replace(/\/+$/, '')}/upload/file`;
  try {
    const resp = await fetch(url, {
      method: 'POST',
      headers: { 'X-Plugin-Token': PLUGIN_TOKEN },
      body: formData,
    });

    if (!resp.ok) {
      const text = await resp.text().catch(() => '');
      throw new Error(`Server ${resp.status}: ${text.substring(0, 200)}`);
    }

    const result = await resp.json();
    console.log('[background] 文件上传成功:', result);
    return { success: true, ...result };
  } catch (err) {
    console.error('[background] 文件上传失败:', err.message);
    return { success: false, error: err.message };
  }
}

/**
 * 通用路由
 */
async function pushToServer(payload) {
  if (payload.download_url) {
    return await pushJsonToServer(payload);
  }
  if (payload.html_file) {
    return await pushFileToServer(payload.html_file);
  }
  if (payload.content) {
    // 禅道需求纯文本
    return await pushJsonToServer(payload);
  }
  return { success: false, error: '无有效推送内容' };
}


// ── Popup 通知 ──────────────────────────

let popupPort = null;

chrome.runtime.onConnect.addListener((port) => {
  if (port.name === 'popup') {
    popupPort = port;
    port.onDisconnect.addListener(() => { popupPort = null; });
    if (state.pushQueue.length > 0) {
      port.postMessage({ type: 'queue_status', count: state.pushQueue.length });
    }
  }
});

function notifyPopup(data) {
  if (popupPort) {
    try { popupPort.postMessage(data); } catch (e) {}
  }
}


// ── 设置辅助 ──────────────────────────

function getSetting(key, defaultValue) {
  return new Promise((resolve) => {
    chrome.storage.sync.get([key], (result) => {
      resolve(result[key] ?? defaultValue);
    });
  });
}


// ── 重试队列 ──────────────────────────

setInterval(async () => {
  if (state.pushQueue.length === 0) return;

  const maxRetries = 3;
  const now = Date.now();
  const nextQueue = [];

  for (const item of state.pushQueue) {
    if (item.retryCount >= maxRetries) continue;
    const backoff = Math.pow(2, item.retryCount) * 1000;
    if (now - item.timestamp < backoff) {
      nextQueue.push(item);
      continue;
    }

    try {
      let resp;
      if (item.type === 'json') {
        resp = await pushJsonToServer(item.payload);
      } else {
        resp = await pushFileToServer(item.payload);
      }
      if (!resp.success) {
        item.retryCount++;
        item.timestamp = now;
        nextQueue.push(item);
      }
    } catch (e) {
      item.retryCount++;
      item.timestamp = now;
      nextQueue.push(item);
    }
  }

  state.pushQueue = nextQueue;
}, 30 * 1000);


// ── 插件安装初始化 ──────────────────────────

chrome.runtime.onInstalled.addListener((details) => {
  console.log(`[AsyncFetcher 扩展] ${details.reason}，版本: ${chrome.runtime.getManifest().version}`);

  chrome.storage.sync.get(['autoPush', 'serverUrl', 'pluginToken'], (existing) => {
    const defaults = {};
    if (existing.autoPush  === undefined) defaults.autoPush  = false;
    if (!existing.serverUrl)              defaults.serverUrl = SERVER_API_BASE;
    if (!existing.pluginToken)            defaults.pluginToken = PLUGIN_TOKEN;
    chrome.storage.sync.set(defaults);
  });
});
