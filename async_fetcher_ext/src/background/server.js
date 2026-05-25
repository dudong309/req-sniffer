/**
 * 服务端通信模块 — AsyncFetcher 扩展
 *
 * 职责：
 *   1. JSON 推送：CDN 链接 / 禅道文本 → POST /api/upload
 *   2. 文件上传：HTML / 手工上传文件 → POST /api/upload/file
 *   3. 配置管理：从 chrome.storage 读取服务端地址和 Token
 */

let SERVER_API_BASE = 'http://localhost:8000/api';
let PLUGIN_TOKEN = 'req-sniffer-2026';

/**
 * 从 chrome.storage 加载服务端配置
 */
export async function loadConfig() {
  return new Promise((resolve) => {
    chrome.storage.sync.get(['serverUrl', 'pluginToken'], (cfg) => {
      if (cfg.serverUrl) SERVER_API_BASE = cfg.serverUrl;
      if (cfg.pluginToken) PLUGIN_TOKEN = cfg.pluginToken;
      resolve({ serverUrl: SERVER_API_BASE, token: PLUGIN_TOKEN });
    });
  });
}

/**
 * 获取当前服务端配置（同步，用于已加载的场景）
 */
export function getServerConfig() {
  return { serverUrl: SERVER_API_BASE, token: PLUGIN_TOKEN };
}

/**
 * JSON 推送：CDN 链接 / 禅道纯文本
 */
export async function pushJson(payload) {
  await loadConfig();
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
    console.log('[server] JSON 推送成功:', result);
    return result;
  } catch (err) {
    console.error('[server] JSON 推送失败:', err.message);
    throw err;
  }
}

/**
 * 文件上传：HTML / 手工上传文件
 * @param {FormData} formData - 已构建好的 FormData 对象
 */
export async function pushFile(formData) {
  await loadConfig();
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
    console.log('[server] 文件上传成功:', result);
    return result;
  } catch (err) {
    console.error('[server] 文件上传失败:', err.message);
    throw err;
  }
}
