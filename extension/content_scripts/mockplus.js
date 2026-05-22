/**
 * 摹客/Axure - AsyncFetcher 扩展 content_script
 *
 * 集成 SingleFile 捕获完整网页 HTML → 上传服务端解析
 * 新增：HTML 下载功能
 * 已移除：data.xml 拦截、iframe 穿透读取、DOM 读取兜底
 */

(function () {
  'use strict';

  const PLUGIN_ID = 'req-sniffer-mockplus';
  let capturedHtml = null;   // 缓存 SingleFile 捕获的 HTML


  // ── SingleFile 集成 ──────────────────────

  /**
   * 调用 SingleFile 核心逻辑捕获当前页面完整 HTML。
   * SingleFile 库需要预先放入 lib/singlefile/ 目录。
   * 如果 SingleFile 不可用，则使用简易捕获（document.documentElement.outerHTML）。
   */
  async function captureWithSingleFile() {
    // 尝试使用 SingleFile 核心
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

    // 简易捕获：直接获取页面 HTML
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

  chrome.runtime.onMessage.addListener((msg, sender, sendResponse) => {
    if (msg.action === 'EXTRACT_MOCKPLUS') {
      extractMockplus().then(data => {
        sendResponse({ success: true, data: data });
      }).catch(err => {
        sendResponse({ success: false, error: err.message });
      });
      return true;  // 异步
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
      // 将捕获的 HTML 上传到服务端
      if (capturedHtml) {
        uploadHtmlToServer(capturedHtml)
          .then(result => sendResponse(result))
          .catch(err => sendResponse({ success: false, error: err.message }));
        return true;
      } else {
        sendResponse({ success: false, error: '请先采集页面' });
        return false;
      }
    }

    if (msg.action === 'PING') {
      sendResponse({ success: true, pluginId: PLUGIN_ID });
      return false;
    }
  });


  // ── 上传 HTML 到服务端 ──────────────────

  async function uploadHtmlToServer(htmlContent) {
    const cfg = await new Promise(resolve => {
      chrome.storage.sync.get(['serverUrl', 'pluginToken'], resolve);
    });

    const serverUrl = (cfg.serverUrl || 'http://localhost:8000').replace(/\/+$/, '');
    const token = cfg.pluginToken || 'req-sniffer-2026';
    const title = document.title.replace(/[\s\-]+摹客.*$/, '').trim() || 'mockplus_capture';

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


  // ── 初始化 ──────────────────────────────

  console.log('[AsyncFetcher-摹客] 初始化完成，SingleFile 捕获模式');

})();
