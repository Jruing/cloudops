<template>
  <div class="sftp-page">
    <el-card v-loading="loading">
      <template #header>
        <div class="header-bar">
          <span class="title">
            文件管理 - {{ server?.name || `服务器 #${serverId}` }} ({{ server?.ip || '' }})
          </span>
          <div class="header-ops">
            <el-select
              v-model="credentialId"
              size="small"
              style="width: 200px; margin-right: 8px"
              placeholder="选择账号"
              @change="onCredentialChange"
            >
              <el-option
                :label="`${server?.ssh_username || '主账号'}（主账号）`"
                :value="0"
              />
              <el-option
                v-for="c in creds"
                :key="c.id"
                :value="c.id"
                :label="`${c.username}（${c.credential_type === 'private_key' ? '私钥' : '密码'}）`"
              />
            </el-select>
            <el-button size="small" @click="$router.back()">返回</el-button>
          </div>
        </div>
      </template>

      <el-alert
        v-if="pageError"
        :title="pageError"
        type="warning"
        :closable="false"
        show-icon
        style="margin-bottom: 12px"
      />

      <template v-if="!pageError">
        <!-- 面包屑 -->
        <div class="crumb-bar">
          <el-breadcrumb separator="/">
            <el-breadcrumb-item>
              <a class="crumb-link" @click.prevent="navigateTo('/')">/</a>
            </el-breadcrumb-item>
            <el-breadcrumb-item v-for="(seg, i) in crumbs" :key="i">
              <a v-if="i < crumbs.length - 1" class="crumb-link" @click.prevent="navigateTo(seg.path)">{{ seg.name }}</a>
              <span v-else>{{ seg.name }}</span>
            </el-breadcrumb-item>
          </el-breadcrumb>
          <div class="crumb-actions">
            <el-upload
              :show-file-list="false"
              :http-request="handleUpload"
              :disabled="uploading"
              multiple
            >
              <el-button type="primary" size="small" :loading="uploading">上传文件</el-button>
            </el-upload>
            <el-button size="small" :disabled="currentPath === '/'" @click="goParent">上级</el-button>
            <el-button size="small" @click="load">刷新</el-button>
          </div>
        </div>

        <!-- 上传进度 -->
        <el-progress
          v-if="uploading"
          :percentage="uploadPercent"
          :status="uploadPercent >= 100 ? 'success' : undefined"
          style="margin: 8px 0"
        />
        <div v-if="uploading && uploadName" class="upload-name">上传中：{{ uploadName }}</div>

        <!-- 文件列表 -->
        <el-table :data="items" border stripe size="default" @row-dblclick="onRowDblClick">
          <el-table-column label="名称" min-width="240">
            <template #default="{ row }">
              <span
                v-if="row.is_dir"
                class="file-name is-dir"
                @click="navigateTo(joinPath(currentPath, row.name))"
              >
                📁 {{ row.name }}
              </span>
              <span v-else class="file-name">📄 {{ row.name }}</span>
            </template>
          </el-table-column>
          <el-table-column label="类型" width="90">
            <template #default="{ row }">
              <el-tag size="small" :type="row.is_dir ? 'primary' : 'info'">
                {{ row.is_dir ? '目录' : '文件' }}
              </el-tag>
            </template>
          </el-table-column>
          <el-table-column label="大小" width="120">
            <template #default="{ row }">{{ row.is_dir ? '-' : formatSize(row.size) }}</template>
          </el-table-column>
          <el-table-column prop="mtime" label="修改时间" width="180" />
          <el-table-column label="操作" width="160" fixed="right">
            <template #default="{ row }">
              <el-button v-if="row.is_dir" size="small" @click="navigateTo(joinPath(currentPath, row.name))">进入</el-button>
              <el-button v-else size="small" type="primary" @click="downloadFile(row)">下载</el-button>
            </template>
          </el-table-column>
        </el-table>
      </template>
    </el-card>
  </div>
</template>

<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'
import { useRoute } from 'vue-router'
import { ElMessage } from 'element-plus'
import { serverApi, sftpApi } from '@/api'
import { useTabsStore } from '@/stores/tabs'

const route = useRoute()
const tabsStore = useTabsStore()
const serverId = Number(route.params.serverId)
const credentialId = ref(Number(route.query.credential_id) || 0)

const server = ref<any>(null)
const creds = ref<any[]>([])
const items = ref<any[]>([])
const currentPath = ref('/')
const loading = ref(false)
const pageError = ref('')

// 上传状态
const uploading = ref(false)
const uploadPercent = ref(0)
const uploadName = ref('')
// 上传中断控制器集合：关闭标签（组件卸载）时全部 abort，释放后端连接
const uploadControllers = new Set<AbortController>()
// 最近一次下载生成的 objectURL：组件卸载时 revoke，避免泄漏
const downloadUrl = ref('')

onMounted(async () => {
  try {
    server.value = await serverApi.get(serverId)
    // 拉到服务器名后更新标签标题
    tabsStore.updateTitle(route.fullPath, `文件管理 - ${server.value.name}`)
    try {
      creds.value = await serverApi.credentials(serverId)
    } catch {
      creds.value = []
    }
  } catch {
    pageError.value = '无权访问该服务器或服务器不存在'
    return
  }
  await load()
})

const crumbs = computed(() => {
  const parts = currentPath.value.split('/').filter(Boolean)
  const out: { name: string; path: string }[] = []
  let acc = ''
  for (const p of parts) {
    acc += '/' + p
    out.push({ name: p, path: acc })
  }
  return out
})

function joinPath(dir: string, name: string): string {
  if (dir === '/') return '/' + name
  return dir.replace(/\/+$/, '') + '/' + name
}

function parentPath(dir: string): string {
  if (dir === '/') return '/'
  const t = dir.replace(/\/+$/, '')
  const idx = t.lastIndexOf('/')
  return idx <= 0 ? '/' : t.slice(0, idx)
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

async function load() {
  loading.value = true
  try {
    const data = await sftpApi.list({
      server_id: serverId,
      credential_id: credentialId.value,
      path: currentPath.value,
    })
    currentPath.value = data.path || currentPath.value
    items.value = data.items || []
  } catch {
    // 拦截器已提示；保留当前列表
  } finally {
    loading.value = false
  }
}

function navigateTo(path: string) {
  currentPath.value = path
  load()
}

function goParent() {
  navigateTo(parentPath(currentPath.value))
}

function onRowDblClick(row: any) {
  if (row.is_dir) navigateTo(joinPath(currentPath.value, row.name))
}

function onCredentialChange() {
  load()
}

// ── 上传 ─────────────────────────────────────────────────────────────
async function handleUpload(option: any) {
  const file: File = option.file as File
  const ctrl = new AbortController()
  uploadControllers.add(ctrl)
  uploading.value = true
  uploadPercent.value = 0
  uploadName.value = file.name
  try {
    await sftpApi.upload(serverId, credentialId.value, currentPath.value, file, (p) => {
      uploadPercent.value = p
    }, ctrl.signal)
    uploadPercent.value = 100
    ElMessage.success(`上传成功：${file.name}`)
    option.onSuccess?.({})
    load()
  } catch (err) {
    // 组件卸载导致的主动中断不提示
    if ((err as { code?: string })?.code !== 'ERR_CANCELED') {
      option.onError?.(err)
    }
  } finally {
    uploadControllers.delete(ctrl)
    uploading.value = false
    uploadName.value = ''
  }
}

// 关闭标签（组件卸载）：中断进行中的上传 + revoke 下载 objectURL
onBeforeUnmount(() => {
  uploadControllers.forEach((c) => c.abort())
  uploadControllers.clear()
  if (downloadUrl.value) {
    URL.revokeObjectURL(downloadUrl.value)
    downloadUrl.value = ''
  }
})

// ── 下载 ─────────────────────────────────────────────────────────────
async function downloadFile(row: any) {
  const path = joinPath(currentPath.value, row.name)
  try {
    const blob: Blob = (await sftpApi.download(serverId, credentialId.value, path)) as Blob
    const url = URL.createObjectURL(blob)
    downloadUrl.value = url
    const a = document.createElement('a')
    a.href = url
    a.download = row.name
    document.body.appendChild(a)
    a.click()
    a.remove()
    setTimeout(() => URL.revokeObjectURL(url), 1000)
  } catch (err: any) {
    // 下载错误响应是 blob 内 JSON，读取 detail 给出明确提示（401 已由拦截器处理并跳转登录）
    if (err?.response?.status === 401) return
    let msg = '下载失败'
    try {
      const data = err?.response?.data
      if (data instanceof Blob) {
        const text = await data.text()
        const json = JSON.parse(text)
        if (json?.detail) msg = json.detail
      }
    } catch {
      /* 非 JSON blob（如 nginx 错误页）：使用兜底提示 */
    }
    ElMessage.error(msg)
  }
}
</script>

<style scoped>
.header-bar {
  display: flex;
  justify-content: space-between;
  align-items: center;
}
.title {
  font-weight: 600;
}
.crumb-bar {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 12px;
}
.crumb-link {
  color: #409eff;
  cursor: pointer;
}
.crumb-actions {
  display: flex;
  gap: 8px;
}
.upload-name {
  color: #909399;
  font-size: 12px;
  margin-bottom: 8px;
}
.file-name {
  cursor: default;
}
.file-name.is-dir {
  cursor: pointer;
  color: #409eff;
}
</style>
