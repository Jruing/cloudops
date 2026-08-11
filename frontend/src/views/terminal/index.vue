<template>
  <div class="terminal-page">
    <el-card>
      <template #header>
        <div class="header-bar">
          <span>WebShell - {{ server?.name || `服务器 #${serverId}` }} ({{ server?.ip || '' }})</span>
          <div>
            <el-tag size="small" :type="connected ? 'success' : 'danger'">
              {{ connected ? '已连接' : statusText }}
            </el-tag>
            <el-button size="small" style="margin-left: 8px" @click="disconnect">断开</el-button>
            <el-button size="small" @click="$router.back()">返回</el-button>
          </div>
        </div>
      </template>
      <div ref="termBox" class="term-box"></div>
    </el-card>
  </div>
</template>

<script setup lang="ts">
import { onBeforeUnmount, onMounted, ref } from 'vue'
import { useRoute } from 'vue-router'
import { ElMessage } from 'element-plus'
import { Terminal } from 'xterm'
import { FitAddon } from '@xterm/addon-fit'
import 'xterm/css/xterm.css'
import { serverApi } from '@/api'
import { useTabsStore } from '@/stores/tabs'

const route = useRoute()
const tabsStore = useTabsStore()
const serverId = Number(route.params.serverId)
const credentialId = Number(route.query.credential_id) || 0
const server = ref<any>(null)
const termBox = ref<HTMLElement | null>(null)
const connected = ref(false)
const statusText = ref('未连接')
let term: Terminal | null = null
let fit: FitAddon | null = null
let ws: WebSocket | null = null

onMounted(async () => {
  try {
    server.value = await serverApi.get(serverId)
    // 拉到服务器名后更新标签标题
    tabsStore.updateTitle(route.fullPath, `WebShell - ${server.value.name}`)
  } catch {
    // 无权限或不存在
  }
  initTerminal()
  connect()
})

onBeforeUnmount(() => {
  disconnect()
  term?.dispose()
})

function initTerminal() {
  if (!termBox.value) return
  term = new Terminal({
    cursorBlink: true,
    fontSize: 13,
    theme: { background: '#1e1e1e' },
  })
  fit = new FitAddon()
  term.loadAddon(fit)
  term.open(termBox.value)
  fit.fit()

  term.onData((data) => {
    if (ws && ws.readyState === WebSocket.OPEN) {
      ws.send(JSON.stringify({ type: 'input', data }))
    }
  })

  term.onResize(({ cols, rows }) => {
    if (ws && ws.readyState === WebSocket.OPEN) {
      ws.send(JSON.stringify({ type: 'resize', cols, rows }))
    }
  })
}

function connect() {
  const token = localStorage.getItem('token') || ''
  const proto = location.protocol === 'https:' ? 'wss' : 'ws'
  ws = new WebSocket(`${proto}://${location.host}/api/webshell/connect?server_id=${serverId}&token=${encodeURIComponent(token)}&credential_id=${credentialId}`)
  ws.onopen = () => {
    connected.value = true
    statusText.value = '已连接'
    if (term && fit) {
      ws?.send(JSON.stringify({ type: 'resize', cols: term.cols, rows: term.rows }))
    }
  }

  ws.onmessage = (ev) => {
    term?.write(ev.data as string)
  }

  ws.onclose = (ev) => {
    connected.value = false
    if (ev.code === 4403) {
      statusText.value = '无权访问该服务器'
      ElMessage.error('无权访问该服务器')
    } else if (ev.code === 4404) {
      statusText.value = '服务器不存在'
    } else if (ev.code === 4429) {
      statusText.value = '并发会话数已达上限'
    } else {
      statusText.value = '连接已断开'
    }
    term?.write(`\r\n\x1b[31m[连接断开: ${statusText.value}]\x1b[0m\r\n`)
  }

  ws.onerror = () => {
    statusText.value = '连接错误'
  }
}

function disconnect() {
  if (ws) {
    ws.close()
    ws = null
  }
}
</script>

<style scoped>
.terminal-page {
  height: calc(100vh - 140px);
}
.header-bar {
  display: flex;
  justify-content: space-between;
  align-items: center;
}
.term-box {
  height: calc(100vh - 220px);
  background: #1e1e1e;
  border-radius: 4px;
  padding: 6px;
}
</style>
