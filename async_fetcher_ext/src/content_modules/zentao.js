/**
 * 禅道需求获取模块 — AsyncFetcher 扩展
 *
 * 职责：
 *   1. 获取禅道需求列表/详情
 *   2. 推送需求文本到服务端
 */


// ── 需求列表提取 ──────────────────────

function extractRequirementList() {
  const requirements = [];

  const rows = document.querySelectorAll('table.table-fixed tr, table.table-bordered tr, .table-responsive tr');
  rows.forEach(row => {
    const cells = row.querySelectorAll('td');
    if (cells.length >= 3) {
      const idCell = cells[0]?.innerText?.trim() || '';
      const titleCell = cells[1]?.innerText?.trim() || '';
      const priorityCell = cells[2]?.innerText?.trim() || '';
      if (idCell && titleCell && idCell.match(/^\d+$/)) {
        requirements.push({ id: idCell, title: titleCell, priority: priorityCell });
      }
    }
  });

  return requirements;
}


// ── 需求详情提取 ──────────────────────

function extractRequirementDetail() {
  const detail = {
    title: '',
    content: '',
    acceptance: '',
    url: window.location.href,
  };

  const titleEl = document.querySelector('.detail-title, .page-title, h2, .modal-header .title');
  if (titleEl) {
    detail.title = titleEl.innerText?.trim() || '';
  }

  const contentEl = document.querySelector('.detail-content, .article-content, .content-block, .tab-content');
  if (contentEl) {
    detail.content = contentEl.innerText?.trim() || '';
  }

  const acceptanceEl = document.querySelector('[data-field="verify"], [data-field="acceptance"], .verify-field');
  if (acceptanceEl) {
    detail.acceptance = acceptanceEl.innerText?.trim() || '';
  }

  if (!detail.content) {
    const mainContent = document.querySelector('#mainContent, .main-content, .panel-body, main');
    if (mainContent) {
      detail.content = mainContent.innerText?.trim() || '';
    }
  }

  let fullText = '';
  if (detail.title) fullText += `需求标题：${detail.title}\n\n`;
  if (detail.content) fullText += `需求描述：\n${detail.content}\n\n`;
  if (detail.acceptance) fullText += `验收标准：${detail.acceptance}\n`;
  detail.fullText = fullText;

  return detail;
}


// ── 统一提取入口 ──────────────────────

function extractZentao() {
  const url = window.location.href;

  const isDetailPage = url.includes('-view-') || url.includes('/view/') || url.includes('-detail-');
  const isListPage = url.includes('-browse-') || url.includes('/browse/') || url.includes('-list-');

  if (isDetailPage) {
    const detail = extractRequirementDetail();
    return {
      source: 'zentao_requirement',
      type: 'detail',
      title: detail.title,
      url: detail.url,
      content: detail.fullText,
      contentLength: detail.fullText.length,
    };
  }

  const list = extractRequirementList();
  if (list.length > 0) {
    const text = list.map(r => `${r.id}. ${r.title}（优先级：${r.priority}）`).join('\n');
    return {
      source: 'zentao_requirement',
      type: 'list',
      title: `禅道需求列表（${list.length}条）`,
      url: url,
      content: text,
      contentLength: text.length,
    };
  }

  const bodyText = (document.body?.innerText || '').trim().substring(0, 50000);
  return {
    source: 'zentao_requirement',
    type: 'page_text',
    title: document.title?.trim() || '禅道页面',
    url: url,
    content: bodyText,
    contentLength: bodyText.length,
  };
}


// ── 消息监听 ──────────────────────────

function setupMessageListener() {
  chrome.runtime.onMessage.addListener((msg, sender, sendResponse) => {
    if (msg.action === 'EXTRACT_ZENTAO') {
      const data = extractZentao();
      sendResponse({ success: true, data: data });
      return false;
    }

    if (msg.action === 'PING') {
      sendResponse({ success: true, pluginId: 'req-sniffer-zentao' });
      return false;
    }
  });
}


// ── 导出初始化函数 ──────────────────────────

export function initZentaoModule() {
  setupMessageListener();
  console.log('[AsyncFetcher-禅道] 模块初始化完成，禅道需求获取模式');
}
