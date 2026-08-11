<template>
  <div>
    <el-card>
      <el-tabs v-model="activeTab">
        <!-- 会话审计 -->
        <el-tab-pane label="会话审计" name="sessions">
          <el-form inline class="filter-bar">
            <el-form-item label="IP">
              <el-input v-model="filters.ip" placeholder="按 IP 过滤" clearable style="width: 160px" @keyup.enter="load" />
            </el-form-item>
            <el-form-item label="用户名">
              <el-input v-model="filters.username" placeholder="按用户名过滤" clearable style="width: 160px" @keyup.enter="load" />
            </el-form-item>
            <el-form-item label="开始时间">
              <el-date-picker
                v-model="timeRange" type="datetimerange"
                range-separator="至" start-placeholder="开始" end-placeholder="结束"
                value-format="YYYY-MM-DD HH:mm:ss" style="width: 360px"
              />
            </el-form-item>
            <el-form-item>
              <el-button type="primary" @click="load">查询</el-button>
              <el-button @click="resetFilters">重置</el-button>
            </el-form-item>
          </el-form>
          <el-table :data="sessions" v-loading="loading" border stripe>
            <el-table-column prop="id" label="会话ID" width="90" />
            <el-table-column prop="username" label="平台用户" width="110" />
            <el-table-column prop="ssh_username" label="登录用户" width="110" />
            <el-table-column prop="server_name" label="服务器" min-width="140" />
            <el-table-column prop="server_ip" label="IP" width="140" />
            <el-table-column prop="started_at" label="开始时间" width="190" />
            <el-table-column prop="ended_at" label="结束时间" width="190" />
            <el-table-column prop="status" label="状态" width="90">
              <template #default="{ row }">
                <el-tag size="small" :type="row.status === 'active' ? 'success' : 'info'">{{ row.status }}</el-tag>
              </template>
            </el-table-column>
            <el-table-column label="操作" width="260" fixed="right">
              <template #default="{ row }">
                <div class="op-cell">
                  <el-button size="small" @click="showCommands(row)">命令</el-button>
                  <el-button size="small" type="primary" @click="showRecording(row)">回放</el-button>
                  <el-button size="small" type="danger" v-permission="'audit:delete'" @click="removeSession(row)">删除</el-button>
                </div>
              </template>
            </el-table-column>
          </el-table>
          <div class="pager">
            <el-pagination
              background layout="total, prev, pager, next, sizes"
              :total="total" :page-size="pageSize" :current-page="page"
              :page-sizes="[10, 20, 50, 100]"
              @current-change="onPageChange" @size-change="onSizeChange"
            />
          </div>
        </el-tab-pane>

        <!-- 文件传输 -->
        <el-tab-pane label="文件传输" name="transfers">
          <el-table :data="transfers" v-loading="transferLoading" border stripe>
            <el-table-column prop="id" label="ID" width="80" />
            <el-table-column prop="username" label="平台用户" width="110" />
            <el-table-column prop="ssh_username" label="SSH用户" width="110" />
            <el-table-column prop="server_name" label="服务器" min-width="140" />
            <el-table-column prop="server_ip" label="IP" width="140" />
            <el-table-column label="方向" width="90">
              <template #default="{ row }">
                <el-tag size="small" :type="row.direction === 'upload' ? 'primary' : 'success'">
                  {{ row.direction === 'upload' ? '上传' : '下载' }}
                </el-tag>
              </template>
            </el-table-column>
            <el-table-column prop="filename" label="文件名" min-width="160" />
            <el-table-column prop="path" label="远端路径" min-width="220" show-overflow-tooltip />
            <el-table-column label="大小" width="110">
              <template #default="{ row }">{{ formatSize(row.size) }}</template>
            </el-table-column>
            <el-table-column label="结果" width="90">
              <template #default="{ row }">
                <el-tag size="small" :type="row.status === 'success' ? 'success' : 'danger'">
                  {{ row.status === 'success' ? '成功' : '失败' }}
                </el-tag>
              </template>
            </el-table-column>
            <el-table-column prop="error" label="错误信息" min-width="150" show-overflow-tooltip />
            <el-table-column prop="created_at" label="时间" width="180" />
          </el-table>
          <div class="pager">
            <el-pagination
              background layout="total, prev, pager, next, sizes"
              :total="transferTotal" :page-size="transferPageSize" :current-page="transferPage"
              :page-sizes="[10, 20, 50, 100]"
              @current-change="onTransferPageChange" @size-change="onTransferSizeChange"
            />
          </div>
        </el-tab-pane>
      </el-tabs>
    </el-card>

    <el-dialog v-model="cmdVisible" :title="`命令日志 - 会话 #${cmdSession?.id}`" width="680px">
      <el-table :data="commands" max-height="420" size="small" border stripe>
        <el-table-column type="index" label="#" width="60" />
        <el-table-column prop="executed_at" label="时间" width="190" />
        <el-table-column prop="command" label="命令" />
      </el-table>
      <template #footer>
        <span class="cmd-total">共 {{ commands.length }} 条命令</span>
        <el-button @click="cmdVisible = false">关闭</el-button>
      </template>
    </el-dialog>

    <el-dialog v-model="recVisible" :title="`终端回放 - 会话 #${recSession?.id}`" width="860px" @closed="stopReplay">
      <div ref="replayBox" class="replay-box"></div>
      <div class="replay-controls">
        <el-button-group>
          <el-button size="small" :disabled="replayState !== 'playing'" @click="pauseReplay">
            <el-icon><VideoPause /></el-icon>
          </el-button>
          <el-button size="small" :disabled="replayState === 'playing'" @click="resumeReplay">
            <el-icon><VideoPlay /></el-icon>
          </el-button>
          <el-button size="small" @click="stopReplay">
            <el-icon><CircleClose /></el-icon>
          </el-button>
        </el-button-group>
        <el-slider
          class="replay-slider"
          :min="0" :max="replayTotal" :model-value="replayPos"
          :format-tooltip="formatPos" :disabled="!replayReady"
          @input="seekReplay"
        />
        <el-select v-model="replaySpeed" size="small" style="width: 90px">
          <el-option v-for="s in [0.5, 1, 2, 4]" :key="s" :label="`${s}x`" :value="s" />
        </el-select>
        <span class="replay-time">{{ formatPos(replayPos) }} / {{ formatPos(replayTotal) }}</span>
      </div>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { onMounted, onBeforeUnmount, ref } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { VideoPlay, VideoPause, CircleClose } from '@element-plus/icons-vue'
import { auditApi, sftpApi } from '@/api'
import { Terminal } from 'xterm'
import { FitAddon } from '@xterm/addon-fit'
import 'xterm/css/xterm.css'

const activeTab = ref('sessions')

const sessions = ref<any[]>([])
const commands = ref<any[]>([])
const loading = ref(false)
const cmdVisible = ref(false)
const recVisible = ref(false)
const cmdSession = ref<any>(null)
const recSession = ref<any>(null)
const replayBox = ref<HTMLElement | null>(null)

// 查询条件
const filters = ref<Record<string, string>>({ ip: '', username: '' })
const timeRange = ref<[string, string] | null>(null)

// 分页（会话）
const total = ref(0)
const page = ref(1)
const pageSize = ref(20)

// 文件传输
const transfers = ref<any[]>([])
const transferLoading = ref(false)
const transferTotal = ref(0)
const transferPage = ref(1)
const transferPageSize = ref(20)

// 回放状态
const replayState = ref<'idle' | 'playing' | 'paused'>('idle')
const replaySpeed = ref(1)
const replayTotal = ref(0)
const replayPos = ref(0)
const replayReady = ref(false)
let frames: [number, string][] = []
let replayTimer: ReturnType<typeof setTimeout> | null = null
let replayStartIdx = 0
let replayElapsed = 0
let term: Terminal | null = null
let fit: FitAddon | null = null

async function load() {
  loading.value = true
  try {
    const params: Record<string, unknown> = {
      ...filters.value,
      page: page.value,
      page_size: pageSize.value,
    }
    if (timeRange.value && timeRange.value.length === 2) {
      params.start_begin = timeRange.value[0]
      params.start_end = timeRange.value[1]
    }
    const data = await auditApi.sessions(params)
    sessions.value = data.items || []
    total.value = data.total || 0
  } finally {
    loading.value = false
  }
}

function resetFilters() {
  filters.value = { ip: '', username: '' }
  timeRange.value = null
  page.value = 1
  load()
}

function onPageChange(p: number) {
  page.value = p
  load()
}

function onSizeChange(size: number) {
  pageSize.value = size
  page.value = 1
  load()
}

async function loadTransfers() {
  transferLoading.value = true
  try {
    const data = await sftpApi.logs({ page: transferPage.value, page_size: transferPageSize.value })
    transfers.value = data.items || []
    transferTotal.value = data.total || 0
  } finally {
    transferLoading.value = false
  }
}

function onTransferPageChange(p: number) {
  transferPage.value = p
  loadTransfers()
}

function onTransferSizeChange(size: number) {
  transferPageSize.value = size
  transferPage.value = 1
  loadTransfers()
}

function formatSize(bytes: number): string {
  if (!bytes && bytes !== 0) return '-'
  if (bytes < 1024) return `${bytes} B`
  const units = ['KB', 'MB', 'GB', 'TB']
  let v = bytes
  let i = -1
  do {
    v /= 1024
    i++
  } while (v >= 1024 && i < units.length - 1)
  return `${v.toFixed(1)} ${units[i]}`
}

async function showCommands(row: any) {
  cmdSession.value = row
  commands.value = await auditApi.commands(row.id)
  cmdVisible.value = true
}

async function removeSession(row: any) {
  await ElMessageBox.confirm(
    `确定删除会话 #${row.id} 的审计记录（含命令日志与录屏）？删除后不可恢复。`,
    '删除审计',
    { type: 'warning' }
  )
  await auditApi.remove(row.id)
  ElMessage.success('已删除')
  load()
}

function formatPos(v: number) {
  const s = Math.max(0, Math.floor(v / 1000))
  const m = Math.floor(s / 60)
  const sec = String(s % 60).padStart(2, '0')
  return `${m}:${sec}`
}

// ── 回放播放器 ──────────────────────────────────────────────────────

function initTerminal() {
  if (!replayBox.value) return
  replayBox.value.innerHTML = ''
  term = new Terminal({ convertEol: true, disableStdin: true })
  fit = new FitAddon()
  term.loadAddon(fit)
  term.open(replayBox.value)
  fit.fit()
}

async function showRecording(row: any) {
  recSession.value = row
  recVisible.value = true
  await new Promise((r) => setTimeout(r, 300)) // 等 dialog 渲染
  initTerminal()
  const data = await auditApi.recording(row.id)
  frames = data.frames || []
  replayTotal.value = frames.length ? frames[frames.length - 1][0] * 1000 : 0
  replayPos.value = 0
  replayReady.value = true
  replayState.value = 'idle'
  startReplay()
}

function replayTick() {
  if (replayState.value !== 'playing') return
  replayElapsed += 40 * replaySpeed.value
  // 播放到当前时间点之前的所有帧
  while (replayStartIdx < frames.length && frames[replayStartIdx][0] * 1000 <= replayElapsed) {
    term?.write(frames[replayStartIdx][1])
    replayStartIdx++
  }
  replayPos.value = Math.min(replayElapsed, replayTotal.value)
  if (replayStartIdx >= frames.length) {
    replayPos.value = replayTotal.value
    replayState.value = 'idle'
    return
  }
  replayTimer = setTimeout(replayTick, 40)
}

function startReplay() {
  if (!replayReady.value || replayState.value === 'playing') return
  if (replayStartIdx >= frames.length) {
    // 重新开始
    term?.clear()
    replayStartIdx = 0
    replayElapsed = 0
  }
  replayState.value = 'playing'
  replayTimer = setTimeout(replayTick, 40)
}

function pauseReplay() {
  if (replayTimer) clearTimeout(replayTimer)
  replayState.value = 'paused'
}

function resumeReplay() {
  startReplay()
}

function stopReplay() {
  if (replayTimer) clearTimeout(replayTimer)
  replayTimer = null
  replayState.value = 'idle'
  replayReady.value = false
  replayStartIdx = 0
  replayElapsed = 0
  replayPos.value = 0
  term?.reset()
  term?.clear()
}

function seekReplay(v: number) {
  // 定位到指定时间点
  replayElapsed = v
  replayPos.value = v
  replayStartIdx = 0
  term?.clear()
  // 重放目标时间点之前的所有帧（瞬时）
  while (replayStartIdx < frames.length && frames[replayStartIdx][0] * 1000 <= v) {
    term?.write(frames[replayStartIdx][1])
    replayStartIdx++
  }
  if (replayState.value !== 'playing') {
    replayState.value = 'paused'
  }
}

onBeforeUnmount(() => {
  if (replayTimer) clearTimeout(replayTimer)
})

onMounted(() => {
  load()
  loadTransfers()
})
</script>

<style scoped>
.replay-box {
  height: 420px;
  background: #000;
  padding: 8px;
  border-radius: 4px;
}
.filter-bar {
  margin-bottom: 4px;
}
.filter-bar :deep(.el-form-item) {
  margin-bottom: 12px;
  margin-right: 12px;
}
.pager {
  display: flex;
  justify-content: flex-end;
  margin-top: 12px;
}
.replay-controls {
  display: flex;
  align-items: center;
  gap: 12px;
  margin-top: 12px;
}
.replay-slider {
  flex: 1;
}
.replay-time {
  color: #909399;
  font-size: 12px;
  white-space: nowrap;
}
.cmd-total {
  float: left;
  color: #909399;
  font-size: 13px;
  line-height: 32px;
}
</style>
