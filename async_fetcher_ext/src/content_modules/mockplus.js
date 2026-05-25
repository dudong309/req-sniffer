/**
 * 摹客/Axure 采集模块 — AsyncFetcher 扩展
 *
 * 职责：
 *   1. 集成 SingleFile 捕获完整网页 HTML
 *   2. 提供 HTML 下载功能
 *   3. 将 HTML 上传到服务端
 */

let capturedHtml = null;

// ── SingleFile 集成 ──────────────────────

async function captureWithSingleFile() {
  if (typeof singlefile !== 'undefined' && singlefile.getPageData) {
    try {
      const pageData = await singlefile.getPageData({
        removeHiddenElements: true,
        removeUnusedStyles: true,
        removeUnusedFonts: true,
        removeFrames: false,
        compressHTML: false,
      });
      return pageData.content || '';
    } catch (e) {
      console.warn('[AsyncFetcher-摹客] SingleFile 捕获失败，使用简易方式：', e);
    }
  }
  return document.documentElement.outerHTML;
}


// ── HTML 下载功能 ──────────────────────

function downloadHtml(htmlContent, filename) {
  const blob = new Blob([htmlContent], { type: 'text/html;charset=utf-8' });
  const url = URL.createObjectURL(blob);
  const a = document.createElement('a');
  a.href = url;
  a.download = filename || 'page_capture.html';
  document.body.appendChild(a);
  a.click();
  document.body.removeChild(a);
  URL.revokeObjectURL(url);
}


// ── 上传 HTML 到服务端 ──────────────────

async function uploadHtmlToServer(htmlContent) {
  const cfg = await new Promise(resolve => {
    chrome.storage.sync.get(['serverUrl', 'pluginToken'], resolve);
  });

  const serverUrl = (cfg.serverUrl || 'http://localhost:8000').replace(/\/+$/, '');
  const token = cfg.pluginToken || 'req-sniffer-2026';
  const title = document.title.replace(/[\s\-]+摹客.*$/, '').replace(/[\s\-]+Mockplus.*$/, '').trim() || 'mockplus_capture';

  const blob = new Blob([htmlContent], { type: 'text/html' });
  const formData = new FormData();
  formData.append('file', blob, `${title}.html`);
  formData.append('source_type', 'mockplus_axure');
  formData.append('title', title);
  formData.append('url', window.location.href);

  const resp = await fetch(`${serverUrl}/api/upload/file`, {
    method: 'POST',
    headers: { 'X-Plugin-Token': token },
    body: formData,
  });

  if (!resp.ok) {
    const text = await resp.text().catch(() => '');
    throw new Error(`Server ${resp.status}: ${text.substring(0, 200)}`);
  }

  return await resp.json();
}


// ── 统一提取入口 ──────────────────────

async function extractMockplus() {
  const htmlContent = await captureWithSingleFile();
  capturedHtml = htmlContent;

  return {
    title: document.title.replace(/[\s\-]+摹客.*$/, '').replace(/[\s\-]+Mockplus.*$/, '').trim(),
    url: window.location.href,
    source: 'mockplus_axure',
    htmlLength: htmlContent.length,
    hasHtml: htmlContent.length > 0,
  };
}


// ── 消息监听 ──────────────────────────

function setupMessageListener() {
  chrome.runtime.onMessage.addListener((msg, sender, sendResponse) => {
    if (msg.action === 'EXTRACT_MOCKPLUS') {
      extractMockplus().then(data => {
        sendResponse({ success: true, data: data });
      }).catch(err => {
        sendResponse({ success: false, error: err.message });
      });
      return true;
    }

    if (msg.action === 'GET_CAPTURED_HTML') {
      sendResponse({
        success: !!capturedHtml,
        htmlLength: capturedHtml?.length || 0,
      });
      return false;
    }

    if (msg.action === 'DOWNLOAD_HTML') {
      if (capturedHtml) {
        const title = document.title.replace(/[\s\-]+摹客.*$/, '').trim() || 'mockplus_capture';
        downloadHtml(capturedHtml, `${title}.html`);
        sendResponse({ success: true });
      } else {
        sendResponse({ success: false, error: '请先采集页面' });
      }
      return false;
    }

    if (msg.action === 'UPLOAD_HTML') {
      if (capturedHtml) {
        uploadHtmlToServer(capturedHtml)
          .then(result => sendResponse({ success: true, data: result }))
          .catch(err => sendResponse({ success: false, error: err.message }));
        return true;
      } else {
        sendResponse({ success: false, error: '请先采集页面' });
        return false;
      }
    }

    if (msg.action === 'PING') {
      sendResponse({ success: true, pluginId: 'req-sniffer-mockplus' });
      return false;
    }
  });
}


// ── 导出初始化函数 ──────────────────────────

export function initMockplusModule() {
  setupMessageListener();
  console.log('[AsyncFetcher-摹客] 模块初始化完成，SingleFile 捕获模式');
}
