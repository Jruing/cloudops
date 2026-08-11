import { createRouter, createWebHistory } from 'vue-router'
import { useAuthStore } from '@/stores/auth'

const router = createRouter({
  history: createWebHistory(),
  routes: [
    {
      path: '/login',
      name: 'login',
      component: () => import('@/views/login/index.vue'),
      meta: { public: true },
    },
    {
      path: '/',
      component: () => import('@/layouts/MainLayout.vue'),
      redirect: '/dashboard',
      children: [
        {
          path: 'dashboard',
          name: 'dashboard',
          component: () => import('@/views/dashboard/index.vue'),
          meta: { title: '首页' },
        },
        {
          path: 'servers',
          name: 'servers',
          component: () => import('@/views/server/index.vue'),
          meta: { title: '服务器管理', permission: 'menu:server' },
        },
        {
          path: 'services',
          name: 'services',
          component: () => import('@/views/service/index.vue'),
          meta: { title: '业务服务', permission: 'menu:service' },
        },
        {
          path: 'users',
          name: 'users',
          component: () => import('@/views/user/index.vue'),
          meta: { title: '用户管理', permission: 'menu:user' },
        },
        {
          path: 'roles',
          name: 'roles',
          component: () => import('@/views/role/index.vue'),
          meta: { title: '角色管理', permission: 'menu:role' },
        },
        {
          path: 'clouds',
          name: 'clouds',
          component: () => import('@/views/cloud/index.vue'),
          meta: { title: '云账号', permission: 'menu:cloud' },
        },
        {
          path: 'audit',
          name: 'audit',
          component: () => import('@/views/audit/index.vue'),
          meta: { title: '审计', permission: 'menu:audit' },
        },
        {
          path: 'terminal/:serverId',
          name: 'terminal',
          component: () => import('@/views/terminal/index.vue'),
          meta: { title: 'WebShell', tab: true },
        },
        {
          path: 'sftp/:serverId',
          name: 'sftp',
          component: () => import('@/views/sftp/index.vue'),
          meta: { title: '文件管理', tab: true },
        },
      ],
    },
  ],
})

router.beforeEach(async (to) => {
  const auth = useAuthStore()
  if (to.meta.public) {
    return true
  }
  if (!auth.isLoggedIn) {
    return { path: '/login', query: { redirect: to.fullPath } }
  }
  // 每次导航都刷新用户与权限，保证与后端最新权限同步
  // （否则 localStorage 缓存的旧权限会导致新增按钮权限不生效）
  try {
    await auth.fetchMe()
  } catch {
    auth.logout()
    return { path: '/login' }
  }
  const perm = to.meta.permission as string | undefined
  if (perm && !auth.hasPermission(perm)) {
    return { path: '/dashboard' }
  }
  return true
})

export default router
