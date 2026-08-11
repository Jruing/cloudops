<template>
  <div v-if="tabsStore.tabs.length > 0" class="tabs-bar">
    <el-tabs
      v-model="activeTab"
      type="card"
      closable
      class="tabs"
      @tab-remove="onClose"
    >
      <el-tab-pane
        v-for="tab in tabsStore.tabs"
        :key="tab.key"
        :name="tab.key"
        :label="tab.title"
      />
    </el-tabs>
    <el-button
      class="tab-add"
      type="primary"
      size="small"
      circle
      :icon="Plus"
      title="新建连接"
      @click="openNew"
    />
  </div>

  <!-- 新建连接：选择服务器 / 类型 / 账号，打开新标签 -->
  <el-dialog v-model="newVisible" title="新建连接" width="440px">
    <el-form label-width="70px">
      <el-form-item label="服务器">
        <el-select
          v-model="newServerId"
          filterable
          placeholder="选择服务器"
          style="width: 100%"
          @change="onNewServerChange"
        >
          <el-option
            v-for="s in newServers"
            :key="s.id"
            :value="s.id"
            :label="`${s.name}（${s.ip || ''}）`"
          />
        </el-select>
      </el-form-item>
      <el-form-item label="类型">
        <el-radio-group v-model="newType">
          <el-radio value="terminal">WebShell</el-radio>
          <el-radio value="sftp">文件管理</el-radio>
        </el-radio-group>
      </el-form-item>
      <el-form-item label="账号">
        <el-select v-model="newCredId" placeholder="选择账号" style="width: 100%">
          <el-option label="主账号" :value="0" />
          <el-option
            v-for="c in newCreds"
            :key="c.id"
            :value="c.id"
            :label="`${c.username}（${c.credential_type === 'private_key' ? '私钥' : '密码'}）`"
          />
        </el-select>
      </el-form-item>
    </el-form>
    <template #footer>
      <el-button @click="newVisible = false">取消</el-button>
      <el-button @click="confirmNewTab">新标签页打开</el-button>
      <el-button type="primary" @click="confirmNew">打开</el-button>
    </template>
  </el-dialog>
</template>

<script setup lang="ts">
import { computed, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage, ElMessageBox } from 'element-plus'
import { Plus } from '@element-plus/icons-vue'
import { useTabsStore } from '@/stores/tabs'
import { useAuthStore } from '@/stores/auth'
import { serverApi } from '@/api'
import { nextTabId } from '@/utils/tab'

const route = useRoute()
const router = useRouter()
const tabsStore = useTabsStore()
const auth = useAuthStore()

// 激活标签 = 当前路由 fullPath；点击标签时导航到该标签
// （fullPath 保留 _t / credential_id query，避免切换丢失多开参数）
const activeTab = computed({
  get: () => route.fullPath,
  set: (key: string | number) => {
    const k = String(key)
    const tab = tabsStore.tabs.find((t) => t.key === k)
    if (tab && tab.fullPath !== route.fullPath) {
      router.push(tab.fullPath)
    }
  },
})

async function onClose(key: string | number) {
  const k = String(key)
  const tab = tabsStore.tabs.find((t) => t.key === k)
  const kind = tab?.type === 'terminal' ? 'WebShell' : '文件管理'
  try {
    await ElMessageBox.confirm(
      `关闭「${tab?.title ?? kind}」后将断开该会话/中断文件操作，确定关闭？`,
      '关闭标签',
      { type: 'warning', confirmButtonText: '关闭', cancelButtonText: '取消' },
    )
  } catch {
    return // 用户取消关闭
  }
  const isCurrent = k === route.fullPath
  const next = tabsStore.closeTab(k)
  if (isCurrent) {
    if (next) {
      router.push(next)
    } else {
      // 最后一个标签被关闭：回到普通管理页
      router.push(auth.hasPermission('menu:server') ? '/servers' : '/dashboard')
    }
  }
}

// ── 新建连接 ──────────────────────────────────────────────────────────
const newVisible = ref(false)
const newServers = ref<any[]>([])
const newServerId = ref<number | null>(null)
const newType = ref<'terminal' | 'sftp'>('terminal')
const newCreds = ref<any[]>([])
const newCredId = ref<number>(0)

async function openNew() {
  newVisible.value = true
  newServerId.value = null
  newType.value = 'terminal'
  newCredId.value = 0
  newCreds.value = []
  try {
    newServers.value = await serverApi.list()
  } catch {
    newServers.value = []
  }
}

async function onNewServerChange() {
  newCredId.value = 0
  newCreds.value = []
  if (!newServerId.value) return
  try {
    newCreds.value = await serverApi.credentials(newServerId.value)
    // 默认选 is_default 凭据，无则主账号
    newCredId.value = newCreds.value.find((c) => c.is_default)?.id ?? newCreds.value[0]?.id ?? 0
  } catch {
    newCreds.value = []
  }
}

function confirmNew() {
  if (!newServerId.value) {
    ElMessage.warning('请选择服务器')
    return
  }
  const prefix = newType.value === 'terminal' ? 'terminal' : 'sftp'
  const credId = newCredId.value || 0
  newVisible.value = false
  router.push(`/${prefix}/${newServerId.value}?credential_id=${credId}&_t=${nextTabId()}`)
}

/** 在浏览器原生新标签页中打开（同源共享登录态，独立 WS 连接） */
function confirmNewTab() {
  if (!newServerId.value) {
    ElMessage.warning('请选择服务器')
    return
  }
  const prefix = newType.value === 'terminal' ? 'terminal' : 'sftp'
  const credId = newCredId.value || 0
  newVisible.value = false
  // 同步调用 window.open，避免被浏览器弹窗拦截
  window.open(`/${prefix}/${newServerId.value}?credential_id=${credId}&_t=${nextTabId()}`, '_blank')
}
</script>

<style scoped>
.tabs-bar {
  display: flex;
  align-items: center;
  background: #fff;
  border-bottom: 1px solid #eee;
  padding: 0 12px;
}
.tabs {
  flex: 1;
  min-width: 0;
}
.tabs-bar :deep(.el-tabs__header) {
  margin: 0;
}
.tabs-bar :deep(.el-tabs__content) {
  display: none;
}
.tabs-bar :deep(.el-tabs__nav-wrap) {
  overflow-x: auto;
}
.tab-add {
  flex-shrink: 0;
  margin-left: 8px;
}
</style>
