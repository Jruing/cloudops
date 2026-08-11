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
  </div>
</template>

<script setup lang="ts">
import { computed } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessageBox } from 'element-plus'
import { useTabsStore } from '@/stores/tabs'
import { useAuthStore } from '@/stores/auth'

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
</script>

<style scoped>
.tabs-bar {
  background: #fff;
  border-bottom: 1px solid #eee;
  padding: 0 12px;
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
</style>
