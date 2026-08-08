import type { Directive } from 'vue'
import { useAuthStore } from '@/stores/auth'

/**
 * 按钮权限指令：v-permission="'server:delete'"
 * 无权限时移除 DOM 元素；权限变化（重新登录等）时重新评估。
 *
 * 注意：元素被移除后不会自动恢复——若用户在同一页面内更新了权限
 * （如重新登录），页面级刷新（router 重新进入）会重新挂载。
 * 使用 v-if="has('code')" 可实现响应式显隐，但指令版保持简单移除语义。
 */
const permission: Directive<any, string> = {
  mounted(el, binding) {
    const auth = useAuthStore()
    const code = binding.value
    if (code && !auth.hasPermission(code)) {
      el.parentNode?.removeChild(el)
    }
  },
}

export default permission
