import { createRouter, createWebHistory } from 'vue-router'

// 前端總路由：每個主選單分頁皆為獨立檔案
import Dashboard from '../pages/Dashboard.vue'
import Providers from '../pages/Providers.vue'
import Models from '../pages/Models.vue'
import Playground from '../pages/Playground.vue'
import System from '../pages/System.vue'

const router = createRouter({
  history: createWebHistory(),
  routes: [
    { path: '/', redirect: '/dashboard' },
    { path: '/dashboard', name: 'dashboard', component: Dashboard, meta: { title: '主控台' } },
    { path: '/providers', name: 'providers', component: Providers, meta: { title: '供應商' } },
    { path: '/models', name: 'models', component: Models, meta: { title: '模型型錄' } },
    // keepAlive：切換分頁時保留元件狀態（串流中的對話不中斷）
    { path: '/playground', name: 'playground', component: Playground, meta: { title: 'Chat 測試', keepAlive: true } },
    { path: '/system', name: 'system', component: System, meta: { title: '系統' } }
  ]
})

router.afterEach((to) => {
  document.title = `${to.meta.title || 'ONLINE_AI'} — ONLINE_AI`
})

export default router
