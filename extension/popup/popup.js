/**
 * Popup 交互逻辑 - AsyncFetcher 扩展
 *
 * 三条路径：
 *   - 腾讯文档：CDN 链接 → /api/upload (JSON)
 *   - 摹客：HTML 文件 → /api/upload/file (multipart)
 *   - 禅道：纯文本 → /api/upload (JSON)
 *   - 手工上传：本地文件 → /api/upload/file (multipart)
 */

let currentExtractData = null;
let currentTab = 'collect';

// ── Tab 切换 ─────────────────────────

document.querySelectorAll('.tab').forEach(tab => {
  tab.addEventListener('click', () => {
    currentTab = tab.dataset.tab;
    document.querySelectorAll('.tab').forEach(t => t.classList.remove('active'));
    tab.classList.add('active');
    document.getElementById('panel-collect').classList.toggle('hidden', currentTab !== 'collect');
    document.getElementById('panel-upload').classList.toggle('hidden', currentTab !== 'upload');
    document.getElementById('panel-config').classList.toggle('hidden', currentTab !== 'config');
    if (currentTab === 'config') loadConfig();
  });
});


// ── 页面加载时：检测当前页面类型 ───────

chrome.tabs.query({ active: true, currentWindow: true }, (tabs) => {
  const tab = tabs[0];
  if (!tab) return;
  const url = tab.url || '';

  let pageType = 'unknown';
  let pageLabel = '未知页面';

  if (url.includes('docs.qq.com/doc') || url.includes('docs.qq.com/sheet')) {
    pageType = 'tencent_doc';
    pageLabel = '📄 腾讯文档';
  } else if (url.includes('mockplus.cn') || url.includes('modao.cc')) {
    pageType = 'mockplus';
    pageLabel = '🎨 摹客 / Axure 原型';
  } else if (url.match(/zentao|chandao/i)) {
    pageType = 'zentao';
    pageLabel = '📋 禅道需求';
  }

  document.getElementById('page-info').textContent = pageLabel;
  document.getElementById('btn-extract').disabled = (pageType === 'unknown');

  // 检测 content_script
  chrome.tabs.sendMessage(tab.id, { action: 'PING' }, (resp) => {
    if (chrome.runtime.lastError) {
      setStatus('warn', 'content_script 未注入，请刷新页面');
    } else {
      setStatus('ok', '就绪，点击按钮开始采集');
    }
  });
});


// ── 按钮：采集 ─────────────────────────

document.getElementById('btn-extract').addEventListener('click', () => {
  setStatus('idle', '正在采集...');
  document.getElementById('btn-extract').disabled = true;

  chrome.tabs.query({ active: true, currentWindow: true }, (tabs) => {
    const tab = tabs[0];
    const url = tab.url || '';

    let actionName = 'EXTRACT_TENCENT_DOC';
    if (url.includes('mockplus.cn') || url.includes('modao.cc')) {
      actionName = 'EXTRACT_MOCKPLUS';
    } else if (url.match(/zentao|chandao/i)) {
      actionName = 'EXTRACT_ZENTAO';
    }

    chrome.tabs.sendMessage(tab.id, { action: actionName }, (response) => {
      document.getElementById('btn-extract').disabled = false;

      if (chrome.runtime.lastError) {
        setStatus('warn', '❌ 页面未就绪，请刷新后重试');
        return;
      }

      if (response?.success && response.data) {
        currentExtractData = response.data;
        showExtractResult(response.data);
        setStatus('ok', '✅ 采集成功');
        document.getElementById('btn-push').disabled = false;
      } else {
        setStatus('warn', '⚠️ 采集失败：' + (response?.error || '未能提取内容'));
      }
    });
  });
});


// ── 按钮：推送到服务端 ─────────────────

document.getElementById('btn-push').addEventListener('click', () => {
  if (!currentExtractData) return;
  setStatus('idle', '正在推送服务端...');
  document.getElementById('btn-push').disabled = true;

  chrome.storage.sync.get(['serverUrl', 'pluginToken'], (cfg) => {
    const serverUrl = (cfg.serverUrl || 'http://localhost:8000').replace(/\/+$/, '');
    const token = cfg.pluginToken || 'req-sniffer-2026';

    // 腾讯文档：推送 CDN 链接
    if (currentExtractData.hasDownloadUrl || currentExtractData.downloadUrl) {
      fetch(`${serverUrl}/api/upload`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json', 'X-Plugin-Token': token },
        body: JSON.stringify({
          source_type: 'tencent_doc',
          title: currentExtractData.title || '',
          download_url: currentExtractData.downloadUrl || '',
          file_id: currentExtractData.fileId || '',
          url: currentExtractData.url || '',
        }),
      }).then(r => r.json()).then(resp => {
        document.getElementById('btn-push').disabled = false;
        setStatus(resp.ok ? 'ok' : 'warn', resp.ok ? '✅ 推送成功' : '❌ 推送失败：' + (resp.message || ''));
      }).catch(err => {
        document.getElementById('btn-push').disabled = false;
        setStatus('warn', '❌ 推送失败：' + err.message);
      });
    }
    // 摹客：上传 HTML 文件
    else if (currentExtractData.hasHtml) {
      chrome.tabs.query({ active: true, currentWindow: true }, (tabs) => {
        chrome.tabs.sendMessage(tabs[0].id, { action: 'UPLOAD_HTML' }, (resp) => {
          document.getElementById('btn-push').disabled = false;
          if (resp?.success) {
            setStatus('ok', '✅ HTML 已上传到服务端');
          } else {
            setStatus('warn', '❌ 上传失败：' + (resp?.error || '未知错误'));
          }
        });
      });
    }
    // 禅道：推送纯文本
    else if (currentExtractData.content) {
      fetch(`${serverUrl}/api/upload`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json', 'X-Plugin-Token': token },
        body: JSON.stringify({
          source_type: 'zentao_requirement',
          title: currentExtractData.title || '',
          content: currentExtractData.content || '',
          url: currentExtractData.url || '',
        }),
      }).then(r => r.json()).then(resp => {
        document.getElementById('btn-push').disabled = false;
        setStatus(resp.ok ? 'ok' : 'warn', resp.ok ? '✅ 推送成功' : '❌ 推送失败');
      }).catch(err => {
        document.getElementById('btn-push').disabled = false;
        setStatus('warn', '❌ 推送失败：' + err.message);
      });
    }
    else {
      document.getElementById('btn-push').disabled = false;
      setStatus('warn', '⚠️ 无有效内容可推送');
    }
  });
});


// ── 按钮：管理后台 ─────────────────────────

document.getElementById('btn-admin').addEventListener('click', () => {
  chrome.storage.sync.get(['serverUrl'], (cfg) => {
    const url = (cfg.serverUrl || 'http://localhost:8000').replace(/\/api$/, '');
    chrome.tabs.create({ url: `${url}/admin/queue` });
  });
});


// ── 手工上传面板 ──────────────────────────

document.getElementById('upload-area').addEventListener('click', () => {
  document.getElementById('file-input').click();
});

document.getElementById('file-input').addEventListener('change', async (e) => {
  const file = e.target.files[0];
  if (!file) return;

  const statusEl = document.getElementById('upload-status');
  statusEl.textContent = `正在上传：${file.name}...`;
  statusEl.style.color = '#0052d9';

  chrome.storage.sync.get(['serverUrl', 'pluginToken'], async (cfg) => {
    const serverUrl = (cfg.serverUrl || 'http://localhost:8000').replace(/\/+$/, '');
    const token = cfg.pluginToken || 'req-sniffer-2026';

    const formData = new FormData();
    formData.append('file', file);
    formData.append('source_type', 'manual_upload');
    formData.append('title', file.name);

    try {
      const resp = await fetch(`${serverUrl}/api/upload/file`, {
        method: 'POST',
        headers: { 'X-Plugin-Token': token },
        body: formData,
      });
      const result = await resp.json();
      if (result.ok) {
        statusEl.textContent = `✅ 上传成功：${file.name}`;
        statusEl.style.color = '#07c160';
      } else {
        statusEl.textContent = `❌ 上传失败：${result.message || '未知错误'}`;
        statusEl.style.color = '#fa5151';
      }
    } catch (err) {
      statusEl.textContent = `❌ 上传失败：${err.message}`;
      statusEl.style.color = '#fa5151';
    }
  });
});


// ── 设置面板 ──────────────────────────────

function loadConfig() {
  chrome.storage.sync.get(['serverUrl', 'pluginToken', 'autoPush'], (cfg) => {
    document.getElementById('cfg-server-url').value = cfg.serverUrl || 'http://localhost:8000/api';
    document.getElementById('cfg-token').value = cfg.pluginToken || 'req-sniffer-2026';
    document.getElementById('cfg-auto-push').checked = cfg.autoPush || false;
  });
}

document.getElementById('btn-save-config').addEventListener('click', () => {
  const serverUrl = document.getElementById('cfg-server-url').value.trim();
  const pluginToken = document.getElementById('cfg-token').value.trim();
  const autoPush = document.getElementById('cfg-auto-push').checked;

  chrome.storage.sync.set({ serverUrl, pluginToken, autoPush }, () => {
    const st = document.getElementById('config-status');
    st.textContent = '✅ 保存成功';
    st.style.color = '#07c160';
    setTimeout(() => { st.textContent = ''; }, 2000);
  });
});


// ── UI 辅助 ──────────────────────────────

function setStatus(type, text) {
  const dot = document.getElementById('status-dot');
  const txt = document.getElementById('status-text');
  dot.className = 'status-dot ' + (type === 'ok' ? 'ok' : type === 'warn' ? 'warn' : 'idle');
  txt.textContent = text;
}

function showExtractResult(data) {
  const box = document.getElementById('result-box');
  box.classList.remove('hidden');

  const sourceLabels = {
    'tencent_doc': '📄 腾讯文档',
    'mockplus_axure': '🎨 摹客/Axure',
    'zentao_requirement': '📋 禅道需求',
  };

  document.getElementById('result-source').textContent = sourceLabels[data.source] || data.source || '—';
  document.getElementById('result-chars').textContent = (data.contentLength || data.htmlLength || 0).toLocaleString() + ' 字符';
  document.getElementById('result-title').textContent = (data.title || '无标题').substring(0, 30);
}

function escapeHtml(str) {
  const div = document.createElement('div');
  div.textContent = str || '';
  return div.innerHTML;
}
