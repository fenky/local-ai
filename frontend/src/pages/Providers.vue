<script setup>
// 供應商管理：key 設定、连通性測試、模型清單
import { ref, onMounted } from 'vue'

const providers = ref([])
const loading = ref(true)
const testing = ref({})          // { [id]: true } 測試中
const testResults = ref({})      // { [id]: {ok, message} }
const editing = ref(null)        // 正在編輯 key 的供應商 id
const keyInput = ref('')
const saving = ref(false)

async function load() {
  loading.value = true
  try {
    const res = await fetch('/api/providers')
    providers.value = await res.json()
  } finally {
    loading.value = false
  }
}

async function test(id) {
  testing.value[id] = true
  try {
    const res = await fetch(`/api/providers/${id}/test`, { method: 'POST' })
    testResults.value[id] = await res.json()
  } catch (e) {
    testResults.value[id] = { ok: false, message: e.message }
  } finally {
    testing.value[id] = false
  }
}

function startEdit(p) {
  editing.value = p.id
  keyInput.value = ''
}

async function saveKey(id) {
  saving.value = true
  try {
    await fetch(`/api/providers/${id}/key`, {
      method: 'PUT',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ key: keyInput.value })
    })
    editing.value = null
    await load()
  } finally {
    saving.value = false
  }
}

async function clearKey(id) {
  await fetch(`/api/providers/${id}/key`, {
    method: 'PUT',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ key: '' })
  })
  await load()
}

onMounted(load)
</script>

<template>
  <div>
    <div class="page-head">
      <h1>供應商管理</h1>
      <button class="btn btn-secondary" @click="load" :disabled="loading">重新整理</button>
    </div>
    <p class="hint">key 儲存在本地 data/keys.json，不會顯示明文。免 key 供應商（如 BlockRun）可直接測試。</p>

    <div v-if="loading" class="card">載入中…</div>
    <div v-else class="list">
      <div v-for="p in providers" :key="p.id" class="card provider-row">
        <div class="row-main">
          <div class="row-title">
            <span class="provider-name">{{ p.name }}</span>
            <span class="badge" :class="p.has_key ? 'badge-green' : p.key_env ? 'badge-yellow' : 'badge-blue'">
              {{ p.has_key ? (p.key_source === 'env' ? 'ENV key' : '已設 key') : p.key_env ? '未設定' : '免 key' }}
            </span>
            <span v-if="p.has_key" class="masked tabular">{{ p.masked_key }}</span>
          </div>
          <div class="row-meta tabular">base_url: {{ p.base_url }}</div>
          <div class="row-meta">{{ p.notes }}</div>

          <div v-if="editing === p.id" class="key-editor">
            <input
              v-model="keyInput"
              class="input"
              type="password"
              placeholder="貼上 API key…"
              @keyup.enter="saveKey(p.id)"
            />
            <button class="btn btn-primary" @click="saveKey(p.id)" :disabled="saving">儲存</button>
            <button class="btn btn-secondary" @click="editing = null">取消</button>
          </div>

          <div v-if="testResults[p.id]" class="test-result" :class="testResults[p.id].ok ? 'ok' : 'fail'">
            {{ testResults[p.id].ok ? '連線成功' : '連線失敗' }}：{{ testResults[p.id].message }}
          </div>
        </div>

        <div class="row-actions">
          <button class="btn btn-secondary" @click="startEdit(p)" :disabled="!p.key_env">
            {{ p.has_key ? '變更 key' : '設定 key' }}
          </button>
          <button v-if="p.has_key" class="btn btn-danger" @click="clearKey(p.id)">清除</button>
          <button class="btn btn-primary" @click="test(p.id)" :disabled="testing[p.id]">
            {{ testing[p.id] ? '測試中…' : '測試連線' }}
          </button>
        </div>

        <details class="models-details">
          <summary>模型（{{ p.models?.length || 0 }}）</summary>
          <ul>
            <li v-for="m in p.models" :key="m.id" class="tabular">
              <span class="mono">{{ m.id }}</span>
              <span class="badge badge-gray">{{ m.type }}</span>
            </li>
          </ul>
        </details>
      </div>
    </div>
  </div>
</template>

<style scoped>
.page-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: var(--space-sm);
}

.page-head h1 { font-size: 24px; }

.hint {
  color: var(--color-muted-foreground);
  font-size: 13px;
  margin-bottom: var(--space-lg);
}

.list {
  display: flex;
  flex-direction: column;
  gap: var(--space-md);
}

.provider-row {
  display: flex;
  flex-wrap: wrap;
  gap: var(--space-md);
  align-items: flex-start;
}

.row-main { flex: 1; min-width: 260px; }

.row-title {
  display: flex;
  align-items: center;
  gap: var(--space-sm);
  flex-wrap: wrap;
  margin-bottom: var(--space-xs);
}

.provider-name {
  font-family: var(--font-heading);
  font-weight: 600;
  font-size: 16px;
}

.masked {
  font-family: var(--font-heading);
  font-size: 12px;
  color: var(--color-muted-foreground);
}

.row-meta {
  font-size: 13px;
  color: var(--color-muted-foreground);
  word-break: break-all;
}

.row-actions {
  display: flex;
  gap: var(--space-sm);
  flex-wrap: wrap;
}

.key-editor {
  display: flex;
  gap: var(--space-sm);
  margin-top: var(--space-md);
  flex-wrap: wrap;
}

.key-editor .input { flex: 1; min-width: 200px; }

.test-result {
  margin-top: var(--space-md);
  padding: var(--space-sm) var(--space-md);
  border-radius: var(--radius-md);
  font-size: 13px;
}

.test-result.ok { background: var(--color-accent-soft); color: var(--color-accent); }
.test-result.fail { background: var(--color-destructive-soft); color: var(--color-destructive); }

.models-details {
  width: 100%;
  border-top: 1px solid var(--color-border);
  padding-top: var(--space-md);
}

.models-details summary {
  cursor: pointer;
  color: var(--color-muted-foreground);
  font-size: 13px;
  min-height: 32px;
  display: flex;
  align-items: center;
}

.models-details ul {
  list-style: none;
  margin-top: var(--space-sm);
  display: flex;
  flex-direction: column;
  gap: var(--space-xs);
}

.models-details li {
  display: flex;
  align-items: center;
  gap: var(--space-sm);
  font-size: 13px;
}

.mono { font-family: var(--font-heading); }
</style>
