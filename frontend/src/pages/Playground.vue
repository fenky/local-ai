<script setup>
// Chat Playground：選供應商與模型、SSE 串流對話、failover 開關
import { ref, onMounted, nextTick, computed } from 'vue'

const providers = ref([])
const selectedProvider = ref('')
const selectedModel = ref('')
const failover = ref(true)
const input = ref('')
const messages = ref([])        // { role, content, pending? }
const streaming = ref(false)
const abortRef = ref(null)
const listRef = ref(null)

const currentProvider = computed(() =>
  providers.value.find((p) => p.id === selectedProvider.value)
)

async function loadProviders() {
  const res = await fetch('/api/providers')
  providers.value = await res.json()
  // 預選第一個可用（已設 key 或免 key）的供應商
  const first = providers.value.find((p) => p.has_key || !p.key_env)
  if (first) {
    selectedProvider.value = first.id
    selectedModel.value = first.models?.[0]?.id || ''
  }
}

function onProviderChange() {
  selectedModel.value = currentProvider.value?.models?.[0]?.id || ''
}

async function scrollToBottom() {
  await nextTick()
  if (listRef.value) listRef.value.scrollTop = listRef.value.scrollHeight
}

async function send() {
  const text = input.value.trim()
  if (!text || streaming.value || !selectedProvider.value) return

  messages.value.push({ role: 'user', content: text })
  messages.value.push({ role: 'assistant', content: '', pending: true })
  input.value = ''
  streaming.value = true
  await scrollToBottom()

  const controller = new AbortController()
  abortRef.value = controller

  try {
    const res = await fetch('/api/chat', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      signal: controller.signal,
      body: JSON.stringify({
        provider_id: selectedProvider.value,
        model: selectedModel.value || undefined,
        messages: messages.value
          .filter((m) => !m.pending)
          .map((m) => ({ role: m.role, content: m.content })),
        failover: failover.value,
        stream: true
      })
    })

    const reader = res.body.getReader()
    const decoder = new TextDecoder()
    const assistantMsg = messages.value[messages.value.length - 1]
    let buffer = ''

    while (true) {
      const { done, value } = await reader.read()
      if (done) break
      buffer += decoder.decode(value, { stream: true })

      // 解析 SSE data 行
      const lines = buffer.split('\n')
      buffer = lines.pop() || ''
      for (const line of lines) {
        if (!line.startsWith('data:')) continue
        const payload = line.slice(5).trim()
        if (payload === '[DONE]') continue
        try {
          const obj = JSON.parse(payload)
          if (obj.error) {
            assistantMsg.content += `\n⚠ ${obj.error}`
          } else {
            const delta = obj.choices?.[0]?.delta?.content || ''
            assistantMsg.content += delta
          }
        } catch {
          // 忽略非 JSON 行
        }
        await scrollToBottom()
      }
    }
    assistantMsg.pending = false
  } catch (e) {
    if (e.name !== 'AbortError') {
      messages.value[messages.value.length - 1].content += `\n⚠ 連線錯誤：${e.message}`
    }
    messages.value[messages.value.length - 1].pending = false
  } finally {
    streaming.value = false
    abortRef.value = null
  }
}

function stop() {
  abortRef.value?.abort()
  streaming.value = false
}

function clearChat() {
  messages.value = []
}

onMounted(loadProviders)
</script>

<template>
  <div class="playground">
    <div class="page-head">
      <h1>Chat 測試</h1>
      <button class="btn btn-secondary" @click="clearChat">清空對話</button>
    </div>

    <div class="controls card">
      <div class="control-group">
        <label for="provider-select">供應商</label>
        <select id="provider-select" v-model="selectedProvider" class="input" @change="onProviderChange">
          <option v-for="p in providers" :key="p.id" :value="p.id">
            {{ p.name }}{{ p.has_key || !p.key_env ? '' : '（未設 key）' }}
          </option>
        </select>
      </div>
      <div class="control-group">
        <label for="model-select">模型</label>
        <select id="model-select" v-model="selectedModel" class="input">
          <option v-for="m in currentProvider?.models || []" :key="m.id" :value="m.id">
            {{ m.name }}
          </option>
        </select>
      </div>
      <label class="failover-toggle">
        <input type="checkbox" v-model="failover" />
        自動容錯（failover）
      </label>
    </div>

    <div ref="listRef" class="chat-list card">
      <p v-if="messages.length === 0" class="placeholder">
        選擇供應商與模型，開始對話。所有请求經本地後端中轉，key 不會外洩到瀏覽器。
      </p>
      <div v-for="(m, i) in messages" :key="i" class="msg" :class="m.role">
        <div class="msg-role">{{ m.role === 'user' ? '你' : 'AI' }}</div>
        <div class="msg-content">{{ m.content }}<span v-if="m.pending" class="cursor">▌</span></div>
      </div>
    </div>

    <div class="input-bar">
      <textarea
        v-model="input"
        class="input chat-input"
        rows="2"
        placeholder="輸入訊息…（Enter 送出，Shift+Enter 換行）"
        @keydown.enter.exact.prevent="send"
      ></textarea>
      <button v-if="!streaming" class="btn btn-primary" @click="send" :disabled="!selectedProvider">送出</button>
      <button v-else class="btn btn-danger" @click="stop">停止</button>
    </div>
  </div>
</template>

<style scoped>
.page-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: var(--space-md);
}

.page-head h1 { font-size: 24px; }

.controls {
  display: flex;
  gap: var(--space-md);
  align-items: flex-end;
  flex-wrap: wrap;
  margin-bottom: var(--space-md);
  padding: var(--space-md);
}

.control-group {
  display: flex;
  flex-direction: column;
  gap: var(--space-xs);
  flex: 1;
  min-width: 180px;
}

.control-group label {
  font-size: 12px;
  color: var(--color-muted-foreground);
  font-weight: 600;
}

.failover-toggle {
  display: flex;
  align-items: center;
  gap: var(--space-sm);
  font-size: 14px;
  min-height: 44px;
  cursor: pointer;
}

.failover-toggle input {
  width: 18px;
  height: 18px;
  accent-color: var(--color-accent);
  cursor: pointer;
}

.chat-list {
  height: 480px;
  overflow-y: auto;
  display: flex;
  flex-direction: column;
  gap: var(--space-md);
  margin-bottom: var(--space-md);
}

.placeholder {
  color: var(--color-muted-foreground);
  text-align: center;
  margin: auto;
  max-width: 420px;
}

.msg {
  display: flex;
  flex-direction: column;
  gap: var(--space-xs);
  max-width: 85%;
}

.msg.user { align-self: flex-end; align-items: flex-end; }

.msg-role {
  font-size: 11px;
  font-family: var(--font-heading);
  color: var(--color-muted-foreground);
  text-transform: uppercase;
}

.msg-content {
  padding: var(--space-sm) var(--space-md);
  border-radius: var(--radius-lg);
  white-space: pre-wrap;
  word-break: break-word;
  font-size: 14px;
}

.msg.user .msg-content {
  background: var(--color-accent-soft);
  border: 1px solid var(--color-accent-dark);
}

.msg.assistant .msg-content {
  background: var(--color-background-deep);
  border: 1px solid var(--color-border);
}

.cursor { animation: blink 1s step-start infinite; color: var(--color-accent); }

@keyframes blink { 50% { opacity: 0; } }

.input-bar {
  display: flex;
  gap: var(--space-md);
  align-items: flex-end;
}

.chat-input {
  resize: vertical;
  min-height: 60px;
  font-family: var(--font-body);
}

.input-bar .btn { min-width: 100px; justify-content: center; }
</style>
