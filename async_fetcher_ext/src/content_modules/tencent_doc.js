/**
 * 腾讯文档采集模块 — AsyncFetcher 扩展
 *
 * 职责：
 *   1. 拦截 CDN 下载链接
 *   2. 提供文件勾选 + 下载功能
 *   3. 推送 { download_url, file_id, title } 到服务端
 */

let capturedDownloadUrl = null;
let availableFiles = [];

// ── CDN 下载链接拦截 ──────────────────────

const TENCENT_DOC_DL_PATTERNS = [
  /\/openapi\/drive\/v\d+\/files\/[^\/]+\/async-export/i,
  /\/openapi\/drive\/v\d+\/files\/export/i,
  /cdn\.docs\.qq\.com/i,
  /doc-ccs\.qq\.com/i,
  /export.*\.qq\.com/i,
];

function isDownloadUrl(url) {
  if (!url || typeof url !== 'string') return false;
  return TENCENT_DOC_DL_PATTERNS.some(p => p.test(url));
}

function extractFileId(url) {
  const m = url.match(/\/(doc|sheet|slide|form)\/([A-Za-z0-9_$]+)/);
  return m ? m[2] : '';
}

function setupFetchIntercept() {
  const _origFetch = window.fetch;
  window.fetch = function (...args) {
    const url = typeof args[0] === 'string' ? args[0] : (args[0]?.url || '');

    if (isDownloadUrl(url)) {
      return _origFetch.apply(this, args).then(async (resp) => {
        try {
          const cloned = resp.clone();
          const bodyText = await cloned.text();
          let json = null;
          try { json = JSON.parse(bodyText); } catch {}

          if (json?.data?.url) {
            capturedDownloadUrl = {
              url: json.data.url,
              fileId: extractFileId(window.location.href),
              title: document.title.replace(/[\s\-]+腾讯文档$/g, '').trim(),
              capturedAt: Date.now(),
            };
            chrome.runtime.sendMessage({
              action: 'TENCENT_DOC_DOWNLOAD_CAPTURED',
              downloadUrl: json.data.url,
              fileId: capturedDownloadUrl.fileId,
              title: capturedDownloadUrl.title,
            }).catch(() => {});
          } else if (json?.data?.operationId) {
            capturedDownloadUrl = {
              operationId: json.data.operationId,
              fileId: extractFileId(window.location.href),
              title: document.title.replace(/[\s\-]+腾讯文档$/g, '').trim(),
              capturedAt: Date.now(),
              needPoll: true,
            };
          }
        } catch (e) {}
        return resp;
      });
    }

    return _origFetch.apply(this, args);
  };
}

function setupXHRIntercept() {
  const _origXHROpen = XMLHttpRequest.prototype.open;
  XMLHttpRequest.prototype.open = function (method, url, ...rest) {
    this._snifferUrl = url || '';
    return _origXHROpen.call(this, method, url, ...rest);
  };

  const _origXHRSend = XMLHttpRequest.prototype.send;
  XMLHttpRequest.prototype.send = function (...args) {
    const url = this._snifferUrl || '';
    if (isDownloadUrl(url)) {
      const origOnLoad = this.onload;
      this.onload = async function (...loadArgs) {
        try {
          const text = this.responseText;
          let json = null;
          try { json = JSON.parse(text); } catch {}
          if (json?.data?.url) {
            capturedDownloadUrl = {
              url: json.data.url,
              fileId: extractFileId(window.location.href),
              title: document.title.replace(/[\s\-]+腾讯文档$/g, '').trim(),
              capturedAt: Date.now(),
            };
            chrome.runtime.sendMessage({
              action: 'TENCENT_DOC_DOWNLOAD_CAPTURED',
              downloadUrl: json.data.url,
              fileId: capturedDownloadUrl.fileId,
              title: capturedDownloadUrl.title,
            }).catch(() => {});
          }
        } catch (e) {}
        if (origOnLoad) return origOnLoad.apply(this, loadArgs);
      };
    }
    return _origXHRSend.apply(this, args);
  };
}


// ── 文件勾选 + 下载功能 ──────────────────

function getAvailableFiles() {
  const files = [];
  if (capturedDownloadUrl?.url) {
    files.push({
      id: capturedDownloadUrl.fileId,
      title: capturedDownloadUrl.title || '腾讯文档',
      downloadUrl: capturedDownloadUrl.url,
      selected: true,
    });
  }
  return files;
}

function downloadFile(downloadUrl, filename) {
  const a = document.createElement('a');
  a.href = downloadUrl;
  a.download = filename || 'document';
  a.target = '_blank';
  document.body.appendChild(a);
  a.click();
  document.body.removeChild(a);
}


// ── 统一提取入口 ──────────────────────────

function extractTencentDoc() {
  availableFiles = getAvailableFiles();

  return {
    title: document.title.replace(/[\s\-]+腾讯文档$/g, '').trim(),
    url: window.location.href,
    fileId: extractFileId(window.location.href),
    downloadUrl: capturedDownloadUrl?.url || null,
    hasDownloadUrl: !!capturedDownloadUrl?.url,
    files: availableFiles,
    source: 'tencent_doc',
  };
}


// ── 消息监听 ──────────────────────────────

function setupMessageListener() {
  chrome.runtime.onMessage.addListener((msg, sender, sendResponse) => {
    if (msg.action === 'EXTRACT_TENCENT_DOC') {
      if (!capturedDownloadUrl) {
        setTimeout(() => {
          sendResponse({ success: true, data: extractTencentDoc() });
        }, 2000);
        return true;
      }
      sendResponse({ success: true, data: extractTencentDoc() });
      return false;
    }

    if (msg.action === 'GET_DOWNLOAD_URL') {
      sendResponse({
        success: !!capturedDownloadUrl?.url,
        downloadUrl: capturedDownloadUrl?.url || null,
        fileId: capturedDownloadUrl?.fileId || null,
      });
      return false;
    }

    if (msg.action === 'DOWNLOAD_FILE') {
      if (capturedDownloadUrl?.url) {
        downloadFile(capturedDownloadUrl.url, capturedDownloadUrl.title || 'document');
        sendResponse({ success: true });
      } else {
        sendResponse({ success: false, error: '暂无下载链接' });
      }
      return false;
    }

    if (msg.action === 'PING') {
      sendResponse({ success: true, pluginId: 'req-sniffer-tdoc' });
      return false;
    }
  });
}


// ── 导出初始化函数 ──────────────────────────

export function initTencentDocModule() {
  setupFetchIntercept();
  setupXHRIntercept();
  setupMessageListener();
  console.log('[AsyncFetcher-腾讯文档] 模块初始化完成，CDN 链接拦截已启动');
}
