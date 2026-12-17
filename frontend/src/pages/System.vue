<script setup>
// 系統頁：健康狀態、failover 優先順序設定、使用說明
import { ref, onMounted } from 'vue'

const health = ref(null)
const providers = ref([])
const failoverOrder = ref([])
const saving = ref(false)
const savedMsg = ref('')

// --- 服務埠設定 ---
const currentPort = ref('')
const portInput = ref('')
const portSaving = ref(false)
const portMsg = ref('')
const restarting = ref(false)

async function load() {
  const [h, p, s] = await Promise.all([
    fetch('/api/system/health').then((r) => r.json()),
    fetch('/api/providers').then((r) => r.json()),
    fetch('/api/system/settings').then((r) => r.json())
  ])
  health.value = h
  providers.value = p
  // 服務埠：顯示目前實際監聽的埠，預填已儲存的值
  currentPort.value = window.location.port || '80'
  portInput.value = String(s.server_port || currentPort.value)
  // failover 順序：已設定的排前面，其餘依型錄順序補上
  const order = s.failover_order || []
  const set = new Set(order)
  failoverOrder.value = [
    ...order.filter((id) => p.some((x) => x.id === id)),
    ...p.filter((x) => !set.has(x.id)).map((x) => x.id)
  ]
}

function move(index, dir) {
  const target = index + dir
  if (target < 0 || target >= failoverOrder.value.length) return
  const arr = failoverOrder.value
  ;[arr[index], arr[target]] = [arr[target], arr[index]]
}

// --- API 自我檢測：模擬 IDE 接入 /v1 端點 ---
const apiResults = ref({})
const apiRunning = ref({})

async function testModels() {
  apiRunning.value.models = true
  try {
    const r = await fetch('/v1/models')
    const data = await r.json()
    apiResults.value.models = { ok: true, msg: `${data.data.length} 個模型` }
  } catch (e) {
    apiResults.value.models = { ok: false, msg: e.message }
  } finally {
    apiRunning.value.models = false
  }
}

async function testChat() {
  apiRunning.value.chat = true
  try {
    const r = await fetch('/v1/chat/completions', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        model: 'auto',
        messages: [{ role: 'user', content: '只回覆「ok」兩個字' }],
        max_tokens: 300
      })
    })
    const data = await r.json()
    const content = data.choices?.[0]?.message?.content
    if (content) {
      apiResults.value.chat = { ok: true, msg: `回覆：${content.slice(0, 60)}` }
    } else {
      apiResults.value.chat = { ok: false, msg: JSON.stringify(data).slice(0, 120) }
    }
  } catch (e) {
    apiResults.value.chat = { ok: false, msg: e.message }
  } finally {
    apiRunning.value.chat = false
  }
}

async function saveOrder() {
  saving.value = true
  savedMsg.value = ''
  try {
    await fetch('/api/system/settings', {
      method: 'PUT',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ failover_order: failoverOrder.value })
    })
    savedMsg.value = '已儲存'
    setTimeout(() => (savedMsg.value = ''), 3000)
  } finally {
    saving.value = false
  }
}

async function savePort() {
  const port = parseInt(portInput.value, 10)
  if (!Number.isInteger(port) || port < 1 || port > 65535) {
    portMsg.value = '請輸入 1–65535 的整數埠號'
    setTimeout(() => (portMsg.value = ''), 3000)
    return
  }
  portSaving.value = true
  portMsg.value = ''
  try {
    const res = await fetch('/api/system/settings', {
      method: 'PUT',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ server_port: port })
    })
    if (res.ok) {
      portMsg.value = `已儲存，重啟 .\\start.ps1 後生效`
    } else {
      portMsg.value = '儲存失敗'
    }
    setTimeout(() => (portMsg.value = ''), 4000)
  } catch (e) {
    portMsg.value = `儲存失敗：${e.message}`
    setTimeout(() => (portMsg.value = ''), 4000)
  } finally {
    portSaving.value = false
  }
}

// --- 重新啟動：先儲存埠號，再請後端自我重啟，輪詢新埠可達後自動連線 ---
async function restartServer() {
  restarting.value = true
  portMsg.value = ''
  try {
    const port = parseInt(portInput.value, 10)
    const validPort =
      Number.isInteger(port) && port >= 1 && port <= 65535
        ? port
        : parseInt(currentPort.value, 10)
    // 先儲存目前輸入的埠號，讓重啟後的實例使用新埠
    await fetch('/api/system/settings', {
      method: 'PUT',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ server_port: validPort })
    })
    const res = await fetch('/api/system/restart', { method: 'POST' })
    if (!res.ok) throw new Error(`HTTP ${res.status}`)
    portMsg.value = '正在重新啟動，稍後自動連線…'
    // 舊程序約 1 秒退出、新程序約需數秒啟動：先等 5 秒再輪詢
    const target = `http://127.0.0.1:${validPort || currentPort.value}`
    await new Promise((r) => setTimeout(r, 5000))
    for (let i = 0; i < 20; i++) {
      try {
        const h = await fetch(`${target}/api/system/health`, { cache: 'no-store' })
        if (h.ok) {
          if (target !== window.location.origin) {
            window.location.href = `${target}/system`
          } else {
            window.location.reload()
          }
          return
        }
      } catch {
        // 尚未起來，繼續輪詢
      }
      await new Promise((r) => setTimeout(r, 1000))
    }
    portMsg.value = '重新啟動逾時，請手動重新整理頁面'
  } catch (e) {
    portMsg.value = `重新啟動失敗：${e.message}`
  } finally {
    restarting.value = false
  }
}

function providerName(id) {
  return providers.value.find((p) => p.id === id)?.name || id
}

onMounted(load)
</script>

<template>
  <div>
    <div class="page-head">
      <h1>系統</h1>
      <span v-if="health" class="badge badge-green">服務正常 v{{ health.version }}</span>
    </div>

    <section class="card section">
      <h2>服務埠</h2>
      <div class="port-row">
        <p class="hint port-hint">
          目前服務埠：<span class="tabular port-current">{{ currentPort }}</span>。
          若被其他程式占用，可在此修改；按「重新啟動」立即生效。
        </p>
        <button class="btn btn-secondary" @click="restartServer" :disabled="restarting">
          {{ restarting ? '重新啟動中…' : '重新啟動' }}
        </button>
      </div>
      <div class="save-row">
        <input
          v-model="portInput"
          type="number"
          min="1"
          max="65535"
          class="input port-input"
          aria-label="服務埠"
        />
        <button class="btn btn-primary" @click="savePort" :disabled="portSaving">
          {{ portSaving ? '儲存中…' : '變更埠號' }}
        </button>
        <span v-if="portMsg" class="saved-msg">{{ portMsg }}</span>
      </div>
    </section>

    <section class="card section">
      <h2>Failover 優先順序</h2>
      <p class="hint">Chat 未指定供應商時，依此順序嘗試；遇 429／錯誤自動換下一家。用上下箭頭調整顺序。</p>
      <ul class="order-list">
        <li v-for="(id, i) in failoverOrder" :key="id" class="order-item">
          <span class="order-num tabular">{{ i + 1 }}</span>
          <span class="order-name">{{ providerName(id) }}</span>
          <span class="order-actions">
            <button class="icon-btn" :disabled="i === 0" @click="move(i, -1)" aria-label="上移">▲</button>
            <button
              class="icon-btn"
              :disabled="i === failoverOrder.length - 1"
              @click="move(i, 1)"
              aria-label="下移"
            >▼</button>
          </span>
        </li>
      </ul>
      <div class="save-row">
        <button class="btn btn-primary" @click="saveOrder" :disabled="saving">
          {{ saving ? '儲存中…' : '儲存順序' }}
        </button>
        <span v-if="savedMsg" class="saved-msg">{{ savedMsg }}</span>
      </div>
    </section>

    <section class="card section">
      <h2>API 自我檢測（IDE 接入端點）</h2>
      <p class="hint">模擬 IDE 呼叫 /v1：先取模型清單，再送一次真實對話（auto 模式，自動選可用供應商）。全綠代表 IDE 可直接接入。</p>
      <div class="test-row">
        <button class="btn btn-secondary" :disabled="apiRunning.models" @click="testModels">
          {{ apiRunning.models ? '檢測中…' : '測試 GET /v1/models' }}
        </button>
        <button class="btn btn-secondary" :disabled="apiRunning.chat" @click="testChat">
          {{ apiRunning.chat ? '檢測中…' : '測試 POST /v1/chat/completions' }}
        </button>
      </div>
      <div v-if="apiResults.models" class="test-line" :class="apiResults.models.ok ? 'ok' : 'fail'">
        GET /v1/models → {{ apiResults.models.msg }}
      </div>
      <div v-if="apiResults.chat" class="test-line" :class="apiResults.chat.ok ? 'ok' : 'fail'">
        POST /v1/chat/completions → {{ apiResults.chat.msg }}
      </div>
    </section>

    <section class="card section">
      <h2>使用說明</h2>
      <ol class="doc-list">
        <li>到「供應商」頁面，為想用的免費供應商貼上 API key（免費申請：Google AI Studio、Groq、OpenRouter 等，免信用卡）。</li>
        <li>點「測試連線」確認 key 有效。</li>
        <li>到「Chat 測試」選供應商與模型開始對話；可開啟自動容錯。</li>
        <li>「模型型錄」可浏览所有預載的免費模型。</li>
      </ol>
      <p class="hint">key 存放於後端 data/keys.json；免費層規則變動頻繁，實際限額請以供應商官方頁面為準。</p>
    </section>
  </div>
</template>

<style scoped>
.page-head {
  display: flex;
  align-items: center;
  gap: var(--space-md);
  margin-bottom: var(--space-lg);
}

.page-head h1 { font-size: 24px; }

.section { margin-bottom: var(--space-lg); }

.test-row {
  display: flex;
  gap: var(--space-md);
  flex-wrap: wrap;
  margin-bottom: var(--space-md);
}

.test-line {
  padding: var(--space-sm) var(--space-md);
  border-radius: var(--radius-md);
  font-size: 13px;
  font-family: var(--font-heading);
  margin-top: var(--space-sm);
  word-break: break-all;
}

.test-line.ok { background: var(--color-accent-soft); color: var(--color-accent); }
.test-line.fail { background: var(--color-destructive-soft); color: var(--color-destructive); }

.section h2 {
  font-size: 16px;
  margin-bottom: var(--space-sm);
}

.hint {
  color: var(--color-muted-foreground);
  font-size: 13px;
  margin-bottom: var(--space-md);
}

.order-list {
  list-style: none;
  display: flex;
  flex-direction: column;
  gap: var(--space-xs);
  margin-bottom: var(--space-md);
}

.order-item {
  display: flex;
  align-items: center;
  gap: var(--space-md);
  padding: var(--space-sm) var(--space-md);
  background: var(--color-background-deep);
  border: 1px solid var(--color-border);
  border-radius: var(--radius-md);
}

.order-num {
  font-family: var(--font-heading);
  color: var(--color-muted-foreground);
  min-width: 24px;
}

.order-name { flex: 1; font-size: 14px; }

.order-actions { display: flex; gap: var(--space-xs); }

.icon-btn {
  width: 36px;
  height: 36px;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  background: transparent;
  border: 1px solid var(--color-border);
  border-radius: var(--radius-sm);
  color: var(--color-muted-foreground);
  cursor: pointer;
  font-size: 12px;
  transition: all var(--transition-fast);
}

.icon-btn:hover:not(:disabled) {
  color: var(--color-foreground);
  border-color: var(--color-border-strong);
}

.icon-btn:disabled { opacity: 0.3; cursor: default; }

.icon-btn:focus-visible { outline: 2px solid var(--color-ring); outline-offset: 2px; }

.save-row {
  display: flex;
  align-items: center;
  gap: var(--space-md);
}

.saved-msg { color: var(--color-accent); font-size: 14px; }

.port-current { font-weight: 700; color: var(--color-foreground); }
.port-code { font-family: var(--font-heading); }
.port-input { width: 140px; }
.port-row {
  display: flex;
  align-items: center;
  gap: var(--space-md);
  margin-bottom: var(--space-md);
}
.port-hint { margin-bottom: 0; flex: 1; }

.doc-list {
  padding-left: var(--space-lg);
  display: flex;
  flex-direction: column;
  gap: var(--space-sm);
  font-size: 14px;
  margin-bottom: var(--space-md);
}
</style>
