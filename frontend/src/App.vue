<script setup>
// 外層骨架：僅放 Logo、頂部導覽列與路由出口
import { useRoute } from 'vue-router'

const route = useRoute()

const navItems = [
  { to: '/dashboard', label: '主控台', icon: 'M3 12l9-9 9 9M5 10v10a1 1 0 001 1h3a1 1 0 001-1v-4a1 1 0 011-1h2a1 1 0 011 1v4a1 1 0 001 1h3a1 1 0 001-1V10' },
  { to: '/providers', label: '供應商', icon: 'M5 12h14M12 5l7 7-7 7' },
  { to: '/models', label: '模型型錄', icon: 'M21 16V8a2 2 0 00-1-1.73l-7-4a2 2 0 00-2 0l-7 4A2 2 0 003 8v8a2 2 0 001 1.73l7 4a2 2 0 002 0l7-4A2 2 0 0021 16z' },
  { to: '/playground', label: 'Chat 測試', icon: 'M21 15a2 2 0 01-2 2H7l-4 4V5a2 2 0 012-2h14a2 2 0 012 2z' },
  { to: '/system', label: '系統', icon: 'M12 15a3 3 0 100-6 3 3 0 000 6zM19.4 15a1.65 1.65 0 00.33 1.82l.06.06a2 2 0 01-2.83 2.83l-.06-.06a1.65 1.65 0 00-1.82-.33 1.65 1.65 0 00-1 1.51V21a2 2 0 01-4 0v-.09A1.65 1.65 0 009 19.4a1.65 1.65 0 00-1.82.33l-.06.06a2 2 0 01-2.83-2.83l.06-.06a1.65 1.65 0 00.33-1.82 1.65 1.65 0 00-1.51-1H3a2 2 0 010-4h.09A1.65 1.65 0 004.6 9a1.65 1.65 0 00-.33-1.82l-.06-.06a2 2 0 012.83-2.83l.06.06a1.65 1.65 0 001.82.33H9a1.65 1.65 0 001-1.51V3a2 2 0 014 0v.09a1.65 1.65 0 001 1.51 1.65 1.65 0 001.82-.33l.06-.06a2 2 0 012.83 2.83l-.06.06a1.65 1.65 0 00-.33 1.82V9a1.65 1.65 0 001.51 1H21a2 2 0 010 4h-.09a1.65 1.65 0 00-1.51 1z' }
]
</script>

<template>
  <div class="shell">
    <header class="topbar">
      <RouterLink to="/dashboard" class="brand">
        <svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true">
          <polygon points="13 2 3 14 12 14 11 22 21 10 12 10 13 2" />
        </svg>
        <span>ONLINE_AI</span>
      </RouterLink>
      <nav class="nav" aria-label="主選單">
        <RouterLink
          v-for="item in navItems"
          :key="item.to"
          :to="item.to"
          class="nav-link"
          :class="{ active: route.path === item.to }"
        >
          <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
            <path :d="item.icon" />
          </svg>
          {{ item.label }}
        </RouterLink>
      </nav>
    </header>
    <main class="content">
      <!-- 路由出口：meta.keepAlive 的分頁（如 Chat 測試）以 keep-alive 保留狀態，
           切換到其它分頁再回來時，串流中的對話不會重置 -->
      <RouterView v-slot="{ Component, route }">
        <keep-alive>
          <component v-if="route.meta.keepAlive" :is="Component" :key="route.path" />
        </keep-alive>
        <component v-if="!route.meta.keepAlive" :is="Component" :key="route.path" />
      </RouterView>
    </main>
  </div>
</template>

<style scoped>
.shell {
  min-height: 100vh;
  display: flex;
  flex-direction: column;
}

.topbar {
  position: sticky;
  top: 0;
  z-index: 50;
  display: flex;
  align-items: center;
  gap: var(--space-xl);
  height: 60px;
  padding: 0 var(--space-lg);
  background: var(--color-background-deep);
  border-bottom: 1px solid var(--color-border);
}

.brand {
  display: flex;
  align-items: center;
  gap: var(--space-sm);
  font-family: var(--font-heading);
  font-weight: 700;
  font-size: 16px;
  color: var(--color-accent);
  text-decoration: none;
  cursor: pointer;
}

.nav {
  display: flex;
  gap: var(--space-xs);
  flex: 1;
  overflow-x: auto;
}

.nav-link {
  display: inline-flex;
  align-items: center;
  gap: var(--space-sm);
  min-height: 44px;
  padding: 8px 14px;
  border-radius: var(--radius-md);
  color: var(--color-muted-foreground);
  text-decoration: none;
  font-size: 14px;
  font-weight: 500;
  white-space: nowrap;
  cursor: pointer;
  transition: color var(--transition-fast), background var(--transition-fast);
}

.nav-link:hover {
  color: var(--color-foreground);
  background: var(--color-muted);
}

.nav-link.active {
  color: var(--color-accent);
  background: var(--color-accent-soft);
}

.nav-link:focus-visible {
  outline: 2px solid var(--color-ring);
  outline-offset: 2px;
}

.content {
  flex: 1;
  padding: var(--space-lg);
  max-width: 1280px;
  width: 100%;
  margin: 0 auto;
}

@media (max-width: 768px) {
  .topbar {
    gap: var(--space-md);
    padding: 0 var(--space-md);
  }
  .brand span {
    display: none;
  }
}
</style>
