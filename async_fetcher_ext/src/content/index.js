import { createApp } from 'vue'
import ElementPlus from 'element-plus'
import '@/content/element-plus.scss'
import zhCn from 'element-plus/dist/locale/zh-cn.mjs'
import Content from '@/content/content.vue'
import { getGlobalListenerSwitch } from '@/common/js/utils.js'
import { sendMessageToBackground } from '@/api/storage'

// === 需求嗅探业务模块（静态 import） ===
import { initTencentDocModule } from '@/content_modules/tencent_doc.js'
import { initMockplusModule } from '@/content_modules/mockplus.js'
import { initZentaoModule } from '@/content_modules/zentao.js'

// === 保留原有 XHR 监听逻辑 ===
document.addEventListener('listenInterfaceEvent', async function (e) {
  setTimeout(async () => {
    const result = await getGlobalListenerSwitch()
    if (result === 1) {
      sendMessageToBackground({ greeting: 'add_xhr', http: e.detail })
    }
  }, 0)
})
sendMessageToBackground({ greeting: 'reset_page', value: 1 })

// === 保留原有 insert.js 注入 ===
var s = document.createElement('script')
s.src = chrome.runtime.getURL('insert.js')
s.onload = function () {
  this.remove()
}
;(document.head || document.documentElement).appendChild(s)

// === 保留原有 Vue3 悬浮窗 ===
document.addEventListener('DOMContentLoaded', function () {
  const apApp = document.createElement('div')
  apApp.id = 'AP-container'
  document.body.appendChild(apApp)
  const app = createApp(Content)
  app.use(ElementPlus, {
    locale: zhCn
  })
  app.mount('#AP-container')
})

// === 按页面类型条件加载业务模块 ===
const currentUrl = window.location.href;

function isTencentDoc(url) {
  return url.includes('docs.qq.com/doc') || url.includes('docs.qq.com/sheet') || url.includes('docs.qq.com/slide');
}

function isMockplus(url) {
  return url.includes('mockplus.cn') || url.includes('modao.cc');
}

function isZentao(url) {
  return /zentao|chandao/i.test(url);
}

function loadContentModules() {
  if (isTencentDoc(currentUrl)) {
    initTencentDocModule();
  } else if (isMockplus(currentUrl)) {
    initMockplusModule();
  } else if (isZentao(currentUrl)) {
    initZentaoModule();
  }
}

// 页面就绪后加载业务模块
if (document.readyState === 'complete') {
  loadContentModules();
} else {
  window.addEventListener('load', () => setTimeout(loadContentModules, 1000));
}
