<script setup>
// 模型型錄：搜尋與篩選免費模型
import { ref, onMounted, computed } from 'vue'

const allModels = ref([])
const loading = ref(true)
const search = ref('')
const typeFilter = ref('')

const types = [
  { value: '', label: '全部' },
  { value: 'chat', label: '對話' },
  { value: 'reasoning', label: '推理' },
  { value: 'embedding', label: '嵌入' },
  { value: 'vision', label: '視覺' }
]

const filtered = computed(() => {
  let list = allModels.value
  if (typeFilter.value) list = list.filter((m) => m.type === typeFilter.value)
  if (search.value) {
    const q = search.value.toLowerCase()
    list = list.filter(
      (m) =>
        m.name.toLowerCase().includes(q) ||
        m.id.toLowerCase().includes(q) ||
        m.provider_name.toLowerCase().includes(q)
    )
  }
  return list
})

async function load() {
  loading.value = true
  try {
    const res = await fetch('/api/models')
    const data = await res.json()
    allModels.value = data.items
  } finally {
    loading.value = false
  }
}

onMounted(load)
</script>

<template>
  <div>
    <div class="page-head">
      <h1>模型型錄</h1>
      <span class="count tabular">{{ filtered.length }} / {{ allModels.length }} 個模型</span>
    </div>

    <div class="toolbar">
      <input v-model="search" class="input" type="search" placeholder="搜尋模型名稱、ID 或供應商…" aria-label="搜尋模型" />
      <div class="filter-chips" role="group" aria-label="類型篩選">
        <button
          v-for="t in types"
          :key="t.value"
          class="chip"
          :class="{ active: typeFilter === t.value }"
          @click="typeFilter = t.value"
        >
          {{ t.label }}
        </button>
      </div>
    </div>

    <div v-if="loading" class="card">載入中…</div>
    <table v-else class="model-table">
      <thead>
        <tr>
          <th>模型</th>
          <th>模型 ID</th>
          <th>供應商</th>
          <th>類型</th>
        </tr>
      </thead>
      <tbody>
        <tr v-for="m in filtered" :key="m.provider_id + m.id">
          <td class="model-name">{{ m.name }}</td>
          <td class="mono tabular">{{ m.id }}</td>
          <td>{{ m.provider_name }}</td>
          <td><span class="badge badge-gray">{{ m.type }}</span></td>
        </tr>
      </tbody>
    </table>
    <p v-if="!loading && filtered.length === 0" class="empty">沒有符合的模型</p>
  </div>
</template>

<style scoped>
.page-head {
  display: flex;
  align-items: baseline;
  justify-content: space-between;
  margin-bottom: var(--space-lg);
}

.page-head h1 { font-size: 24px; }

.count {
  color: var(--color-muted-foreground);
  font-size: 13px;
}

.toolbar {
  display: flex;
  gap: var(--space-md);
  margin-bottom: var(--space-lg);
  flex-wrap: wrap;
  align-items: center;
}

.toolbar .input { max-width: 420px; }

.filter-chips {
  display: flex;
  gap: var(--space-sm);
  flex-wrap: wrap;
}

.chip {
  min-height: 36px;
  padding: 6px 14px;
  border-radius: 999px;
  border: 1px solid var(--color-border);
  background: transparent;
  color: var(--color-muted-foreground);
  font-size: 13px;
  cursor: pointer;
  transition: all var(--transition-fast);
}

.chip:hover { color: var(--color-foreground); border-color: var(--color-border-strong); }

.chip.active {
  background: var(--color-accent-soft);
  color: var(--color-accent);
  border-color: var(--color-accent);
}

.chip:focus-visible { outline: 2px solid var(--color-ring); outline-offset: 2px; }

.model-table {
  width: 100%;
  border-collapse: collapse;
  font-size: 14px;
}

.model-table th {
  text-align: left;
  padding: var(--space-sm) var(--space-md);
  color: var(--color-muted-foreground);
  font-size: 12px;
  font-weight: 600;
  text-transform: uppercase;
  letter-spacing: 0.05em;
  border-bottom: 1px solid var(--color-border-strong);
}

.model-table td {
  padding: var(--space-sm) var(--space-md);
  border-bottom: 1px solid var(--color-border);
}

.model-table tr:hover td { background: var(--color-card); }

.model-name { font-weight: 500; }

.mono { font-family: var(--font-heading); font-size: 13px; }

.empty {
  text-align: center;
  color: var(--color-muted-foreground);
  padding: var(--space-2xl);
}

@media (max-width: 768px) {
  .model-table th:nth-child(2), .model-table td:nth-child(2) { display: none; }
}
</style>
