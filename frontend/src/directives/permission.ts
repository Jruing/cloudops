import type { Directive } from 'vue'
import { useAuthStore } from '@/stores/auth'

/**
 * 按钮权限指令：v-permission="'server:delete'"
 * 无权限时移除 DOM 元素。
 */
const permission: Directive = {
  mounted(el, binding) {
    const auth = useAuthStore()
    const code = binding.value as string
    if (code && !auth.hasPermission(code)) {
      el.parentNode?.removeChild(el)
    }
  },
}

export default permission
