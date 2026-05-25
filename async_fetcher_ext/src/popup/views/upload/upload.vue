<template>
  <div class="P-upload-section">
    <el-row style="margin-top: 20px">
      <el-col :offset="1" :span="22">
        <el-upload
          drag
          :auto-upload="false"
          :on-change="handleFileChange"
          :limit="1"
          accept=".docx,.pdf,.html,.htm,.txt"
        >
          <div class="el-upload__text">
            点击或拖拽文件上传
          </div>
          <template #tip>
            <div class="el-upload__tip">支持 .docx .pdf .html .txt</div>
          </template>
        </el-upload>
      </el-col>
    </el-row>
    <el-row style="margin-top: 10px">
      <el-col :offset="1" :span="22">
        <el-button type="primary" @click="uploadFile" :disabled="!selectedFile" style="width: 100%">
          上传到服务端
        </el-button>
      </el-col>
    </el-row>
    <el-row v-if="uploadStatus" style="margin-top: 10px">
      <el-col :offset="1" :span="22">
        <span :style="{ color: uploadSuccess ? '#07c160' : '#fa5151', fontSize: '12px' }">
          {{ uploadStatus }}
        </span>
      </el-col>
    </el-row>
  </div>
</template>

<script setup>
import { ref } from 'vue'

const selectedFile = ref(null)
const uploadStatus = ref('')
const uploadSuccess = ref(false)

function handleFileChange(file) {
  selectedFile.value = file.raw
  uploadStatus.value = ''
}

async function uploadFile() {
  if (!selectedFile.value) return
  uploadStatus.value = `正在上传：${selectedFile.value.name}...`
  uploadSuccess.value = false

  const cfg = await new Promise(resolve => {
    chrome.storage.sync.get(['serverUrl', 'pluginToken'], resolve)
  })
  const serverUrl = (cfg.serverUrl || 'http://localhost:8000').replace(/\/+$/, '')
  const token = cfg.pluginToken || 'req-sniffer-2026'

  const formData = new FormData()
  formData.append('file', selectedFile.value)
  formData.append('source_type', 'manual_upload')
  formData.append('title', selectedFile.value.name)

  try {
    const resp = await fetch(`${serverUrl}/api/upload/file`, {
      method: 'POST',
      headers: { 'X-Plugin-Token': token },
      body: formData,
    })
    const result = await resp.json()
    if (result.ok) {
      uploadStatus.value = `✅ 上传成功：${selectedFile.value.name}`
      uploadSuccess.value = true
    } else {
      uploadStatus.value = `❌ 上传失败：${result.message || '未知错误'}`
    }
  } catch (err) {
    uploadStatus.value = `❌ 上传失败：${err.message}`
  }
}
</script>

<style scoped lang="scss">
.P-upload-section {
  padding: 0 0 20px;
}
</style>
