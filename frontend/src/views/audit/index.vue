<template>
  <div>
    <el-card>
      <el-table :data="sessions" v-loading="loading" border stripe>
        <el-table-column prop="id" label="会话ID" width="90" />
        <el-table-column prop="username" label="用户" width="120" />
        <el-table-column prop="server_name" label="服务器" min-width="140" />
        <el-table-column prop="server_ip" label="IP" width="140" />
        <el-table-column prop="started_at" label="开始时间" width="190" />
        <el-table-column prop="ended_at" label="结束时间" width="190" />
        <el-table-column prop="status" label="状态" width="90">
          <template #default="{ row }">
            <el-tag size="small" :type="row.status === 'active' ? 'success' : 'info'">{{ row.status }}</el-tag>
          </template>
        </el-table-column>
        <el-table-column label="操作" width="200" fixed="right">
          <template #default="{ row }">
            <div class="op-cell">
              <el-button size="small" @click="showCommands(row)">命令</el-button>
              <el-button size="small" type="primary" @click="showRecording(row)">回放</el-button>
            </div>
          </template>
        </el-table-column>
      </el-table>
    </el-card>

    <el-dialog v-model="cmdVisible" :title="`命令日志 - 会话 #${cmdSession?.id}`" width="640px">
      <el-table :data="commands" max-height="400" size="small" border>
        <el-table-column prop="executed_at" label="时间" width="190" />
        <el-table-column prop="command" label="命令" />
      </el-table>
    </el-dialog>

    <el-dialog v-model="recVisible" :title="`终端回放 - 会话 #${recSession?.id}`" width="820px">
      <div ref="replayBox" class="replay-box"></div>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { auditApi } from '@/api'
import { Terminal } from 'xterm'
import { FitAddon } from '@xterm/addon-fit'
import 'xterm/css/xterm.css'

const sessions = ref<any[]>([])
const commands = ref<any[]>([])
const loading = ref(false)
const cmdVisible = ref(false)
const recVisible = ref(false)
const cmdSession = ref<any>(null)
const recSession = ref<any>(null)
const replayBox = ref<HTMLElement | null>(null)

async function load() {
  loading.value = true
  try {
    sessions.value = await auditApi.sessions()
  } finally {
    loading.value = false
  }
}

async function showCommands(row: any) {
  cmdSession.value = row
  commands.value = await auditApi.commands(row.id)
  cmdVisible.value = true
}

async function showRecording(row: any) {
  recSession.value = row
  recVisible.value = true
  // 等 dialog 渲染后初始化终端
  setTimeout(async () => {
    if (!replayBox.value) return
    replayBox.value.innerHTML = ''
    const term = new Terminal({ convertEol: true })
    const fit = new FitAddon()
    term.loadAddon(fit)
    term.open(replayBox.value)
    fit.fit()
    const data = await auditApi.recording(row.id)
    const frames: [number, string][] = data.frames || []
    let lastTs = 0
    for (const [ts, text] of frames) {
      await new Promise((r) => setTimeout(r, Math.min((ts - lastTs) * 40, 300)))
      lastTs = ts
      term.write(text)
    }
  }, 300)
}

onMounted(load)
</script>

<style scoped>
.replay-box {
  height: 420px;
  background: #000;
  padding: 8px;
  border-radius: 4px;
}
.op-cell {
  display: flex;
  gap: 6px;
  white-space: nowrap;
}
.op-cell :deep(.el-button) {
  flex: 1;
  min-width: 64px;
  margin-left: 0;
  padding-left: 8px;
  padding-right: 8px;
}
</style>
