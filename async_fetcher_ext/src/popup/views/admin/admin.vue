<template>
  <div class="P-admin-section">
    <el-row style="margin-top: 40px">
      <el-col :offset="1" :span="22">
        <el-divider content-position="left">管理后台</el-divider>
      </el-col>
    </el-row>
    <el-row>
      <el-col :offset="1" :span="22">
        <p style="font-size: 13px; color: #666; line-height: 1.8">
          管理后台用于查看转换队列、评分确认、重新提取等操作。
        </p>
      </el-col>
    </el-row>
    <el-row style="margin-top: 15px">
      <el-col :offset="1" :span="22">
        <el-button type="primary" @click="openAdminPage" style="width: 100%">
          打开管理后台
        </el-button>
      </el-col>
    </el-row>
    <el-row style="margin-top: 10px">
      <el-col :offset="1" :span="22">
        <el-button @click="pingServer" style="width: 100%">
          测试服务端连通性
        </el-button>
      </el-col>
    </el-row>
    <el-row v-if="pingResult" style="margin-top: 10px">
      <el-col :offset="1" :span="22">
        <span :style="{ color: pingOk ? '#07c160' : '#fa5151', fontSize: '12px' }">
          {{ pingResult }}
        </span>
      </el-col>
    </el-row>
  </div>
</template>

<script setup>
import { ref } from 'vue'

const pingResult = ref('')
const pingOk = ref(false)

function openAdminPage() {
  chrome.storage.sync.get(['serverUrl'], (cfg) => {
    const url = (cfg.serverUrl || 'http://localhost:8000').replace(/\/api$/, '')
    chrome.tabs.create({ url: `${url}/admin/queue` })
  })
}

async function pingServer() {
  const cfg = await new Promise(resolve => {
    chrome.storage.sync.get(['serverUrl'], resolve)
  })
  const serverUrl = (cfg.serverUrl || 'http://localhost:8000').replace(/\/+$/, '')
  pingResult.value = '正在连接...'

  try {
    const resp = await fetch(`${serverUrl.replace(/\/api$/, '')}/health`, {
      method: 'GET',
    })
    if (resp.ok) {
      pingResult.value = '✅ 服务端连接正常'
      pingOk.value = true
    } else {
      pingResult.value = `❌ 服务端返回 ${resp.status}`
      pingOk.value = false
    }
  } catch (err) {
    pingResult.value = `❌ 连接失败：${err.message}`
    pingOk.value = false
  }
}
</script>

<style scoped lang="scss">
.P-admin-section {
  padding: 0 0 20px;
}
</style>
