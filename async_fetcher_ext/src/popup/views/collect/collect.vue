<template>
  <div class="P-collect-section">
    <el-row>
      <el-col :span="24">
        <div class="status-bar">
          <span :class="statusDotClass"></span>
          <span class="status-text">{{ statusText }}</span>
        </div>
      </el-col>
    </el-row>
    <el-row>
      <el-col :offset="1" :span="22">
        <el-button type="primary" @click="extractCurrentPage" :disabled="!canExtract" style="width: 100%">
          采集当前页面需求
        </el-button>
      </el-col>
    </el-row>
    <el-row style="margin-top: 10px">
      <el-col :offset="1" :span="22">
        <el-button @click="pushToServer" :disabled="!extractData" style="width: 100%">
          推送到服务端
        </el-button>
      </el-col>
    </el-row>
    <el-row style="margin-top: 10px">
      <el-col :offset="1" :span="22">
        <el-button type="text" @click="openAdmin" style="width: 100%">
          打开管理后台
        </el-button>
      </el-col>
    </el-row>
    <!-- 采集结果展示 -->
    <el-row v-if="extractData" style="margin-top: 15px">
      <el-col :offset="1" :span="22">
        <el-card shadow="always">
          <div class="result-row">
            <span class="result-label">来源</span>
            <span class="result-value">{{ sourceLabel }}</span>
          </div>
          <div class="result-row">
            <span class="result-label">标题</span>
            <span class="result-value">{{ extractData.title || '无标题' }}</span>
          </div>
          <div class="result-row" v-if="extractData.downloadUrl">
            <span class="result-label">CDN 链接</span>
            <span class="result-value">已捕获</span>
          </div>
          <div class="result-row" v-if="extractData.htmlLength">
            <span class="result-label">HTML 大小</span>
            <span class="result-value">{{ extractData.htmlLength.toLocaleString() }} 字符</span>
          </div>
          <div class="result-row" v-if="extractData.contentLength">
            <span class="result-label">内容长度</span>
            <span class="result-value">{{ extractData.contentLength.toLocaleString() }} 字符</span>
          </div>
        </el-card>
      </el-col>
    </el-row>
  </div>
</template>

<script setup>
import { ref, onMounted, computed } from 'vue'

const pageType = ref('unknown')
const pageLabel = ref('未知页面')
const statusText = ref('就绪，等待操作')
const statusType = ref('idle') // idle / ok / warn
const extractData = ref(null)

const statusDotClass = computed(() => {
  return {
    'status-dot': true,
    'ok': statusType.value === 'ok',
    'warn': statusType.value === 'warn',
    'idle': statusType.value === 'idle',
  }
})

const canExtract = computed(() => pageType.value !== 'unknown')

const sourceLabel = computed(() => {
  const labels = {
    'tencent_doc': '📄 腾讯文档',
    'mockplus_axure': '🎨 摹客/Axure',
    'zentao_requirement': '📋 禅道需求',
  }
  return labels[extractData.value?.source] || '—'
})

onMounted(async () => {
  const tab = await getCurrentTab()
  if (!tab) return
  const url = tab.url || ''

  if (url.includes('docs.qq.com/doc') || url.includes('docs.qq.com/sheet')) {
    pageType.value = 'tencent_doc'
    pageLabel.value = '📄 腾讯文档'
  } else if (url.includes('mockplus.cn') || url.includes('modao.cc')) {
    pageType.value = 'mockplus'
    pageLabel.value = '🎨 摹客 / Axure 原型'
  } else if (url.match(/zentao|chandao/i)) {
    pageType.value = 'zentao'
    pageLabel.value = '📋 禅道需求'
  }

  // 检测 content_script 是否注入
  chrome.tabs.sendMessage(tab.id, { action: 'PING' }, (resp) => {
    if (chrome.runtime.lastError) {
      statusType.value = 'warn'
      statusText.value = 'content_script 未注入，请刷新页面'
    } else {
      statusType.value = 'ok'
      statusText.value = pageLabel.value + ' — 就绪'
    }
  })
})

async function extractCurrentPage() {
  statusType.value = 'idle'
  statusText.value = '正在采集...'

  const tab = await getCurrentTab()
  if (!tab) return

  const actionMap = {
    'tencent_doc': 'EXTRACT_TENCENT_DOC',
    'mockplus': 'EXTRACT_MOCKPLUS',
    'zentao': 'EXTRACT_ZENTAO',
  }

  chrome.tabs.sendMessage(tab.id, { action: actionMap[pageType.value] }, (response) => {
    if (chrome.runtime.lastError) {
      statusType.value = 'warn'
      statusText.value = '❌ 页面未就绪，请刷新后重试'
      return
    }

    if (response?.success && response.data) {
      extractData.value = response.data
      statusType.value = 'ok'
      statusText.value = '✅ 采集成功'
    } else {
      statusType.value = 'warn'
      statusText.value = '⚠️ 采集失败：' + (response?.error || '未能提取内容')
    }
  })
}

async function pushToServer() {
  if (!extractData.value) return
  statusType.value = 'idle'
  statusText.value = '正在推送服务端...'

  const cfg = await new Promise(resolve => {
    chrome.storage.sync.get(['serverUrl', 'pluginToken'], resolve)
  })
  const serverUrl = (cfg.serverUrl || 'http://localhost:8000').replace(/\/+$/, '')
  const token = cfg.pluginToken || 'req-sniffer-2026'
  const data = extractData.value

  try {
    // 腾讯文档：推送 CDN 链接
    if (data.hasDownloadUrl || data.downloadUrl) {
      const resp = await fetch(`${serverUrl}/api/upload`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json', 'X-Plugin-Token': token },
        body: JSON.stringify({
          source_type: 'tencent_doc',
          title: data.title || '',
          download_url: data.downloadUrl || '',
          file_id: data.fileId || '',
          url: data.url || '',
        }),
      })
      const result = await resp.json()
      statusType.value = result.ok ? 'ok' : 'warn'
      statusText.value = result.ok ? '✅ 推送成功' : '❌ 推送失败'
    }
    // 摹客：上传 HTML
    else if (data.hasHtml) {
      const tab = await getCurrentTab()
      chrome.tabs.sendMessage(tab.id, { action: 'UPLOAD_HTML' }, (resp) => {
        if (resp?.success) {
          statusType.value = 'ok'
          statusText.value = '✅ HTML 已上传到服务端'
        } else {
          statusType.value = 'warn'
          statusText.value = '❌ 上传失败：' + (resp?.error || '未知错误')
        }
      })
    }
    // 禅道：推送纯文本
    else if (data.content) {
      const resp = await fetch(`${serverUrl}/api/upload`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json', 'X-Plugin-Token': token },
        body: JSON.stringify({
          source_type: 'zentao_requirement',
          title: data.title || '',
          content: data.content || '',
          url: data.url || '',
        }),
      })
      const result = await resp.json()
      statusType.value = result.ok ? 'ok' : 'warn'
      statusText.value = result.ok ? '✅ 推送成功' : '❌ 推送失败'
    } else {
      statusType.value = 'warn'
      statusText.value = '⚠️ 无有效内容可推送'
    }
  } catch (err) {
    statusType.value = 'warn'
    statusText.value = '❌ 推送失败：' + err.message
  }
}

function openAdmin() {
  chrome.storage.sync.get(['serverUrl'], (cfg) => {
    const url = (cfg.serverUrl || 'http://localhost:8000').replace(/\/api$/, '')
    chrome.tabs.create({ url: `${url}/admin/queue` })
  })
}

function getCurrentTab() {
  return new Promise(resolve => {
    chrome.tabs.query({ active: true, currentWindow: true }, (tabs) => {
      resolve(tabs[0])
    })
  })
}
</script>

<style scoped lang="scss">
.status-bar {
  display: flex;
  align-items: center;
  gap: 8px;
  margin: 12px 0;
  padding: 0 12px;
}
.status-dot {
  width: 8px;
  height: 8px;
  border-radius: 50%;
  flex-shrink: 0;
  &.ok { background: #07c160; }
  &.warn { background: #fa5151; }
  &.idle { background: #c0c0c0; }
}
.status-text {
  font-size: 12px;
  color: #666;
}
.result-row {
  display: flex;
  justify-content: space-between;
  padding: 4px 0;
  font-size: 13px;
}
.result-label { color: #999; }
.result-value { color: #333; font-weight: 500; }
</style>
