import { createRouter, createWebHashHistory } from 'vue-router'

const routes = [
  {
    path: '/login',
    component: () => import('@/popup/views/login/login.vue'),
    exact: true
  },
  {
    path: '/',
    component: () => import('@/popup/views/entry/entry.vue'),
    children: [
      {
        path: 'collect',
        component: () => import('@/popup/views/collect/collect.vue'),
        exact: true
      },
      {
        path: 'upload',
        component: () => import('@/popup/views/upload/upload.vue'),
        exact: true
      },
      {
        path: 'setting',
        component: () => import('@/popup/views/setting/setting.vue'),
        exact: true
      },
      {
        path: 'project',
        component: () => import('@/popup/views/project/project.vue'),
        exact: true
      },
      {
        path: 'admin',
        component: () => import('@/popup/views/admin/admin.vue'),
        exact: true
      },
      // 默认重定向到采集页
      { path: '', redirect: 'collect' },
      { path: '/:pathMatch(.*)', redirect: 'collect' }
    ]
  }
]

const router = createRouter({
  history: createWebHashHistory(),
  routes
})

export default router
