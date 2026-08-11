<template>
  <el-container class="layout">
    <el-aside width="210px" class="aside">
      <div class="logo">运维管理平台</div>
      <el-menu :default-active="$route.path" router background-color="#001529" text-color="#bbb" active-text-color="#fff">
        <el-menu-item index="/dashboard">首页</el-menu-item>
        <el-menu-item v-if="has('menu:server')" index="/servers">服务器管理</el-menu-item>
        <el-menu-item v-if="has('menu:service')" index="/services">业务服务</el-menu-item>
        <el-menu-item v-if="has('menu:cloud')" index="/clouds">云账号</el-menu-item>
        <el-menu-item v-if="has('menu:audit')" index="/audit">审计</el-menu-item>
        <el-menu-item v-if="has('menu:user')" index="/users">用户管理</el-menu-item>
        <el-menu-item v-if="has('menu:role')" index="/roles">角色管理</el-menu-item>
      </el-menu>
    </el-aside>
    <el-container>
      <el-header class="header">
        <span class="page-title">{{ $route.meta.title || '' }}</span>
        <el-dropdown @command="onCommand">
          <span class="user-info">
            {{ auth.user?.display_name || auth.user?.username }}
            <el-icon><ArrowDown /></el-icon>
          </span>
          <template #dropdown>
            <el-dropdown-menu>
              <el-dropdown-item command="password">修改密码</el-dropdown-item>
              <el-dropdown-item command="logout" divided>退出登录</el-dropdown-item>
            </el-dropdown-menu>
          </template>
        </el-dropdown>
      </el-header>
      <TabsBar />
      <el-main class="main">
        <router-view :key="route.fullPath" />
      </el-main>
    </el-container>
  </el-container>

  <el-dialog v-model="pwdDialog" title="修改密码" width="420px">
    <el-form :model="pwdForm" label-width="90px">
      <el-form-item label="原密码">
        <el-input v-model="pwdForm.old_password" type="password" show-password />
      </el-form-item>
      <el-form-item label="新密码">
        <el-input v-model="pwdForm.new_password" type="password" show-password />
      </el-form-item>
    </el-form>
    <template #footer>
      <el-button @click="pwdDialog = false">取消</el-button>
      <el-button type="primary" @click="submitPwd">确定</el-button>
    </template>
  </el-dialog>
</template>

<script setup lang="ts">
import { onMounted, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import { ArrowDown } from '@element-plus/icons-vue'
import { useAuthStore } from '@/stores/auth'
import { useTabsStore } from '@/stores/tabs'
import { authApi } from '@/api'
import TabsBar from '@/components/TabsBar.vue'

const auth = useAuthStore()
const router = useRouter()
const route = useRoute()
const tabsStore = useTabsStore()
const has = (code: string) => auth.hasPermission(code)

const pwdDialog = ref(false)
const pwdForm = ref({ old_password: '', new_password: '' })

// 刷新后从当前路由重建标签（历史标签不持久化 —— WebShell 会话刷新即断）
onMounted(() => {
  tabsStore.reset(route)
})

// 访问 WebShell/文件管理页面自动生成标签；普通管理页不生成
watch(
  () => route.fullPath,
  () => {
    tabsStore.addTabFromRoute(route)
  },
)

function onCommand(cmd: string) {
  if (cmd === 'logout') {
    auth.logout()
    router.push('/login')
  } else if (cmd === 'password') {
    pwdForm.value = { old_password: '', new_password: '' }
    pwdDialog.value = true
  }
}

async function submitPwd() {
  try {
    await authApi.changePassword(pwdForm.value)
    ElMessage.success('密码已修改')
    pwdDialog.value = false
  } catch {
    // 错误提示由拦截器处理
  }
}
</script>

<style scoped>
.layout {
  height: 100vh;
}
.aside {
  background: #001529;
}
.logo {
  height: 56px;
  line-height: 56px;
  text-align: center;
  color: #fff;
  font-size: 16px;
  font-weight: 600;
  background: #002140;
}
.aside :deep(.el-menu) {
  border-right: none;
}
.header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  background: #fff;
  border-bottom: 1px solid #eee;
}
.page-title {
  font-size: 16px;
  font-weight: 600;
}
.user-info {
  cursor: pointer;
  display: flex;
  align-items: center;
  gap: 4px;
}
.main {
  background: #f0f2f5;
}
</style>
