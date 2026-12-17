<script setup>
// 主控台：供應商狀態總覽與快速入口
import { ref, onMounted, computed } from 'vue'

const providers = ref([])
const loading = ref(true)
const error = ref('')

const stats = computed(() => ({
  total: providers.value.length,
  ready: providers.value.filter((p) => p.has_key || !p.key_env).length
}))

async function load() {
  loading.value = true
  error.value = ''
  try {
    const res = await fetch('/api/providers')
    providers.value = await res.json()
  } catch (e) {
    error.value = `載入失敗：${e.message}`
  } finally {
    loading.value = false
  }
}

onMounted(load)
</script>

<template>
  <div>
    <div class="page-head">
      <h1>主控台</h1>
      <button class="btn btn-secondary" @click="load" :disabled="loading">重新整理</button>
    </div>

    <div class="stat-row">
      <div class="card stat-card">
        <div class="stat-label">供應商總數</div>
        <div class="stat-value tabular">{{ stats.total }}</div>
      </div>
      <div class="card stat-card">
        <div class="stat-label">可立即使用</div>
        <div class="stat-value tabular accent">{{ stats.ready }}</div>
      </div>
      <div class="card stat-card">
        <div class="stat-label">待設定 key</div>
        <div class="stat-value tabular warn">{{ stats.total - stats.ready }}</div>
      </div>
    </div>

    <p v-if="error" class="error-text">{{ error }}</p>

    <div v-if="loading" class="card">載入中…</div>
    <div v-else class="provider-grid">
      <RouterLink
        v-for="p in providers"
        :key="p.id"
        to="/providers"
        class="card provider-card"
      >
        <div class="provider-head">
          <span class="provider-name">{{ p.name }}</span>
          <span class="badge" :class="p.has_key || !p.key_env ? 'badge-green' : 'badge-yellow'">
            {{ p.has_key || !p.key_env ? '就緒' : '待設 key' }}
          </span>
        </div>
        <div class="provider-meta tabular">{{ p.models?.length || 0 }} 個模型</div>
        <div class="provider-notes">{{ p.notes }}</div>
      </RouterLink>
    </div>
  </div>
</template>

<style scoped>
.page-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: var(--space-lg);
}

.page-head h1 {
  font-size: 24px;
}

.stat-row {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(180px, 1fr));
  gap: var(--space-md);
  margin-bottom: var(--space-lg);
}

.stat-card {
  padding: var(--space-md);
}

.stat-label {
  font-size: 13px;
  color: var(--color-muted-foreground);
  margin-bottom: var(--space-xs);
}

.stat-value {
  font-family: var(--font-heading);
  font-size: 32px;
  font-weight: 700;
}

.stat-value.accent { color: var(--color-accent); }
.stat-value.warn { color: var(--color-warning); }

.error-text {
  color: var(--color-destructive);
  margin-bottom: var(--space-md);
}

.provider-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(280px, 1fr));
  gap: var(--space-md);
}

.provider-card {
  text-decoration: none;
  color: inherit;
  cursor: pointer;
  transition: border-color var(--transition-normal), transform var(--transition-normal);
}

.provider-card:hover {
  border-color: var(--color-accent);
  transform: translateY(-2px);
}

.provider-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: var(--space-sm);
}

.provider-name {
  font-family: var(--font-heading);
  font-weight: 600;
  font-size: 15px;
}

.provider-meta {
  font-size: 13px;
  color: var(--color-muted-foreground);
  margin-bottom: var(--space-xs);
}

.provider-notes {
  font-size: 13px;
  color: var(--color-muted-foreground);
}
</style>
