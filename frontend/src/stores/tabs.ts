import { defineStore } from 'pinia'
import type { RouteLocationNormalized } from 'vue-router'

export interface TabItem {
  key: string // 唯一键 = 完整 URL（含 _t），如 /terminal/5?_t=1699...
  path: string // 路由 path（不含 query）
  fullPath: string // 含 query 的完整路径（切换/相邻跳转用，保留 credential_id 与 _t）
  title: string // 显示标题：WebShell - 服务器名 / 文件管理 - 服务器名
  type: 'terminal' | 'sftp'
  closable: boolean // 恒 true（本任务无固定标签）
}

/** 从路由构造标签；非 tab 页面（meta.tab !== true）返回 null */
function buildTab(route: RouteLocationNormalized): TabItem | null {
  if (route.meta.tab !== true) return null
  const serverId = (route.params.serverId as string | string[] | undefined) ?? ''
  const serverIdStr = Array.isArray(serverId) ? serverId[0] ?? '' : serverId
  const isTerminal = route.name === 'terminal'
  return {
    key: route.fullPath,
    path: route.path,
    fullPath: route.fullPath,
    title: isTerminal ? `WebShell #${serverIdStr}` : `文件管理 #${serverIdStr}`,
    type: isTerminal ? 'terminal' : 'sftp',
    closable: true,
  }
}

export const useTabsStore = defineStore('tabs', {
  state: () => ({
    tabs: [] as TabItem[],
  }),
  actions: {
    /** 不存在同 key 时追加 */
    addTab(tab: TabItem) {
      if (!this.tabs.some((t) => t.key === tab.key)) {
        this.tabs.push(tab)
      }
    },
    /** 从路由添加标签（meta.tab 页面才会生成） */
    addTabFromRoute(route: RouteLocationNormalized) {
      const tab = buildTab(route)
      if (tab) this.addTab(tab)
    },
    /**
     * 删除标签并返回相邻标签的跳转目标（被删项左侧优先，无则右侧），
     * 无剩余标签时返回 null。
     */
    closeTab(key: string): string | null {
      const idx = this.tabs.findIndex((t) => t.key === key)
      if (idx === -1) return null
      this.tabs.splice(idx, 1)
      if (this.tabs.length === 0) return null
      // 被删项左侧优先（AC5：关闭当前标签切换到左侧相邻），无左侧（关第一个）则取右侧
      return this.tabs[Math.min(Math.max(idx - 1, 0), this.tabs.length - 1)].fullPath
    },
    /** 页面加载到服务器名后回调更新标题 */
    updateTitle(key: string, title: string) {
      const tab = this.tabs.find((t) => t.key === key)
      if (tab) tab.title = title
    },
    /** 刷新后从当前路由重建标签（历史标签不持久化 —— WebShell 会话刷新即断） */
    reset(route: RouteLocationNormalized) {
      this.tabs = []
      this.addTabFromRoute(route)
    },
  },
})
