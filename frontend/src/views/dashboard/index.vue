<template>
  <div>
    <el-row :gutter="16">
      <el-col :span="8">
        <el-card shadow="hover">
          <div class="stat-card">
            <el-icon class="stat-icon server"><Monitor /></el-icon>
            <div>
              <div class="stat-value">{{ stats.server_count ?? '-' }}</div>
              <div class="stat-label">服务器总数</div>
            </div>
          </div>
        </el-card>
      </el-col>
      <el-col :span="8">
        <el-card shadow="hover">
          <div class="stat-card">
            <el-icon class="stat-icon service"><Grid /></el-icon>
            <div>
              <div class="stat-value">{{ stats.service_count ?? '-' }}</div>
              <div class="stat-label">业务服务数</div>
            </div>
          </div>
        </el-card>
      </el-col>
      <el-col :span="8">
        <el-card shadow="hover">
          <div class="stat-card">
            <el-icon class="stat-icon cloud"><Connection /></el-icon>
            <div>
              <div class="stat-value">{{ stats.cloud_account_count ?? '-' }}</div>
              <div class="stat-label">云账号数</div>
            </div>
          </div>
        </el-card>
      </el-col>
    </el-row>

    <el-card v-if="auth.hasPermission('menu:server')" shadow="never" style="margin-top: 16px">
      <template #header>快速入口</template>
      <el-space wrap>
        <el-button type="primary" @click="$router.push('/servers')">服务器管理</el-button>
        <el-button v-permission="'menu:service'" @click="$router.push('/services')">业务服务</el-button>
        <el-button v-permission="'menu:cloud'" @click="$router.push('/clouds')">云账号</el-button>
        <el-button v-permission="'menu:audit'" @click="$router.push('/audit')">审计</el-button>
      </el-space>
    </el-card>
  </div>
</template>

<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { Monitor, Grid, Connection } from '@element-plus/icons-vue'
import http from '@/api/http'
import { useAuthStore } from '@/stores/auth'

const auth = useAuthStore()
const stats = ref<any>({})

onMounted(async () => {
  stats.value = await http.get('/stats')
})
</script>

<style scoped>
.stat-card {
  display: flex;
  align-items: center;
  gap: 16px;
}
.stat-icon {
  font-size: 40px;
  padding: 12px;
  border-radius: 8px;
}
.stat-icon.server {
  color: #409eff;
  background: #ecf5ff;
}
.stat-icon.service {
  color: #67c23a;
  background: #f0f9eb;
}
.stat-icon.cloud {
  color: #e6a23c;
  background: #fdf6ec;
}
.stat-value {
  font-size: 28px;
  font-weight: 700;
  line-height: 1.2;
}
.stat-label {
  color: #909399;
  font-size: 14px;
}
</style>
