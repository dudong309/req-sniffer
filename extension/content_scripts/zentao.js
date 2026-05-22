/**
 * 禅道需求获取 - AsyncFetcher 扩展 content_script
 *
 * 注入禅道需求页面，提取需求标题、描述、验收标准等文本内容。
 * 推送到服务端后走纯文本解析路径（无需文件解析）。
 */

(function () {
  'use strict';

  const PLUGIN_ID = 'req-sniffer-zentao';


  // ── 需求列表提取 ──────────────────────

  function extractRequirementList() {
    const requirements = [];

    // 禅道需求列表页：提取表格中的需求条目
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

    // 标题：禅道详情页标题
    const titleEl = document.querySelector('.detail-title, .page-title, h2, .modal-header .title');
    if (titleEl) {
      detail.title = titleEl.innerText?.trim() || '';
    }

    // 内容区域
    const contentEl = document.querySelector('.detail-content, .article-content, .content-block, .tab-content');
    if (contentEl) {
      detail.content = contentEl.innerText?.trim() || '';
    }

    // 验收标准区域（禅道常见字段名）
    const acceptanceEl = document.querySelector('[data-field="verify"], [data-field="acceptance"], .verify-field');
    if (acceptanceEl) {
      detail.acceptance = acceptanceEl.innerText?.trim() || '';
    }

    // 如果无法定位特定区域，提取整个页面文本
    if (!detail.content) {
      const mainContent = document.querySelector('#mainContent, .main-content, .panel-body, main');
      if (mainContent) {
        detail.content = mainContent.innerText?.trim() || '';
      }
    }

    // 拼接完整需求文本
    let fullText = '';
    if (detail.title) fullText += `需求标题：${detail.title}\n\n`;
    if (detail.content) fullText += `需求描述：\n${detail.content}\n\n`;
    if (detail.acceptance) fullText += `验收标准：\n${detail.acceptance}\n`;
    detail.fullText = fullText;

    return detail;
  }


  // ── 统一提取入口 ──────────────────────

  function extractZentao() {
    const url = window.location.href;

    // 判断是列表页还是详情页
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

    // 列表页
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

    // 兜底：提取页面文本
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

  chrome.runtime.onMessage.addListener((msg, sender, sendResponse) => {
    if (msg.action === 'EXTRACT_ZENTAO') {
      const data = extractZentao();
      sendResponse({ success: true, data: data });
      return false;
    }

    if (msg.action === 'PING') {
      sendResponse({ success: true, pluginId: PLUGIN_ID });
      return false;
    }
  });


  // ── 初始化 ──────────────────────────────

  console.log('[AsyncFetcher-禅道] 初始化完成，禅道需求获取模式');

})();
