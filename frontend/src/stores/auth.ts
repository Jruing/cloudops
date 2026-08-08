import { defineStore } from 'pinia'
import { authApi } from '@/api'

interface UserInfo {
  id: number
  username: string
  display_name: string
  email: string
  is_active: boolean
  must_change_password: boolean
  roles: string[]
}

export const useAuthStore = defineStore('auth', {
  state: () => ({
    token: localStorage.getItem('token') || '',
    user: JSON.parse(localStorage.getItem('user') || 'null') as UserInfo | null,
    permissions: JSON.parse(localStorage.getItem('permissions') || '[]') as string[],
  }),
  getters: {
    isLoggedIn: (state) => !!state.token,
    hasPermission: (state) => (code: string) => state.permissions.includes(code),
  },
  actions: {
    async login(username: string, password: string) {
      const data = await authApi.login({ username, password })
      this.token = data.access_token
      localStorage.setItem('token', data.access_token)
      await this.fetchMe()
    },
    async fetchMe() {
      const data = await authApi.me()
      this.user = data.user
      this.permissions = data.permissions
      localStorage.setItem('user', JSON.stringify(data.user))
      localStorage.setItem('permissions', JSON.stringify(data.permissions))
      return data
    },
    logout() {
      this.token = ''
      this.user = null
      this.permissions = []
      localStorage.removeItem('token')
      localStorage.removeItem('user')
      localStorage.removeItem('permissions')
    },
  },
})
