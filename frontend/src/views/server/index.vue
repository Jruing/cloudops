<template>
  <div>
    <el-card>
      <div class="toolbar">
        <el-button type="primary" v-permission="'server:create'" @click="openDialog()">录入服务器</el-button>
        <el-button @click="load">刷新</el-button>
      </div>
      <el-table :data="servers" v-loading="loading" border stripe>
        <el-table-column prop="id" label="ID" width="60" />
        <el-table-column prop="name" label="名称" min-width="140" />
        <el-table-column prop="ip" label="IP" width="140" />
        <el-table-column prop="cloud_provider" label="云厂商" width="100">
          <template #default="{ row }">
            <el-tag size="small" :type="providerTag(row.cloud_provider)">{{ providerName(row.cloud_provider) }}</el-tag>
          </template>
        </el-table-column>
        <el-table-column prop="source" label="来源" width="90">
          <template #default="{ row }">
            <el-tag size="small" :type="row.source === 'sync' ? 'success' : 'info'">
              {{ row.source === 'sync' ? '同步' : '手动' }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column prop="region" label="地域" width="120" />
        <el-table-column prop="status" label="状态" width="90">
          <template #default="{ row }">
            <el-tag size="small" :type="row.status === 'running' ? 'success' : 'warning'">{{ row.status }}</el-tag>
          </template>
        </el-table-column>
        <el-table-column prop="ssh_username" label="SSH用户" width="100" />
        <el-table-column label="凭据" width="80">
          <template #default="{ row }">
            <el-tag size="small" :type="row.has_credential ? 'success' : 'danger'">
              {{ row.has_credential ? '已配置' : '未配置' }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column label="业务服务" min-width="140">
          <template #default="{ row }">
            <el-tag v-for="sv in row.services" :key="sv.id" size="small" style="margin-right: 4px">{{ sv.name }}</el-tag>
          </template>
        </el-table-column>
        <el-table-column label="操作" width="260" fixed="right">
          <template #default="{ row }">
            <div class="op-cell">
              <el-button size="small" type="primary" v-permission="'webshell:connect'" @click="openTerminal(row)">WebShell</el-button>
              <el-button size="small" v-permission="'server:update'" @click="openDialog(row)">编辑</el-button>
              <el-button size="small" type="danger" v-permission="'server:delete'" @click="remove(row)">删除</el-button>
            </div>
          </template>
        </el-table-column>
      </el-table>
    </el-card>

    <el-dialog v-model="dialogVisible" :title="form.id ? '编辑服务器' : '录入服务器'" width="560px">
      <el-form :model="form" label-width="100px">
        <el-form-item label="名称" required>
          <el-input v-model="form.name" />
        </el-form-item>
        <el-form-item label="IP" required>
          <el-input v-model="form.ip" />
        </el-form-item>
        <el-form-item label="云厂商">
          <el-select v-model="form.cloud_provider">
            <el-option label="手动" value="manual" />
            <el-option label="阿里云" value="aliyun" />
            <el-option label="腾讯云" value="tencent" />
            <el-option label="AWS" value="aws" />
          </el-select>
        </el-form-item>
        <el-form-item label="地域">
          <el-input v-model="form.region" />
        </el-form-item>
        <el-form-item label="SSH端口">
          <el-input-number v-model="form.ssh_port" :min="1" :max="65535" />
        </el-form-item>
        <el-form-item label="SSH用户">
          <el-input v-model="form.ssh_username" />
        </el-form-item>
        <el-form-item label="SSH密码">
          <el-input v-model="form.ssh_password" type="password" show-password placeholder="留空则不修改" />
        </el-form-item>
        <el-form-item label="关联服务">
          <el-select v-model="form.service_ids" multiple filterable style="width: 100%">
            <el-option v-for="s in services" :key="s.id" :label="s.name" :value="s.id" />
          </el-select>
        </el-form-item>
        <el-form-item label="备注">
          <el-input v-model="form.remark" type="textarea" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="dialogVisible = false">取消</el-button>
        <el-button type="primary" @click="save">保存</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { onMounted, reactive, ref } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage, ElMessageBox } from 'element-plus'
import { serverApi, serviceApi } from '@/api'

const router = useRouter()
const servers = ref<any[]>([])
const services = ref<any[]>([])
const loading = ref(false)
const dialogVisible = ref(false)

const form = reactive<any>({
  id: 0, name: '', ip: '', cloud_provider: 'manual', region: '',
  ssh_port: 22, ssh_username: 'root', ssh_password: '',
  service_ids: [], remark: '',
})

async function load() {
  loading.value = true
  try {
    servers.value = await serverApi.list()
    services.value = await serviceApi.list()
  } finally {
    loading.value = false
  }
}

function providerName(p: string) {
  return { aliyun: '阿里云', tencent: '腾讯云', aws: 'AWS', manual: '手动' }[p] || p
}
function providerTag(p: string) {
  return { aliyun: '', tencent: 'warning', aws: 'danger', manual: 'info' }[p] || 'info'
}

function openDialog(row?: any) {
  Object.assign(form, {
    id: row?.id || 0, name: row?.name || '', ip: row?.ip || '',
    cloud_provider: row?.cloud_provider || 'manual', region: row?.region || '',
    ssh_port: row?.ssh_port || 22, ssh_username: row?.ssh_username || 'root',
    ssh_password: '', service_ids: (row?.services || []).map((s: any) => s.id),
    remark: row?.remark || '',
  })
  dialogVisible.value = true
}

async function save() {
  const payload = {
    name: form.name, ip: form.ip, cloud_provider: form.cloud_provider,
    region: form.region, ssh_port: form.ssh_port, ssh_username: form.ssh_username,
    ssh_password: form.ssh_password || undefined, remark: form.remark,
    service_ids: form.service_ids,
  }
  if (form.id) {
    await serverApi.update(form.id, payload)
  } else {
    await serverApi.create(payload)
  }
  ElMessage.success('保存成功')
  dialogVisible.value = false
  load()
}

async function remove(row: any) {
  await ElMessageBox.confirm(`确定删除服务器「${row.name}」？`, '提示', { type: 'warning' })
  await serverApi.remove(row.id)
  ElMessage.success('已删除')
  load()
}

function openTerminal(row: any) {
  router.push(`/terminal/${row.id}`)
}

onMounted(load)
</script>

<style scoped>
.toolbar {
  margin-bottom: 12px;
}
.op-cell {
  display: flex;
  gap: 6px;
  white-space: nowrap;
}
.op-cell :deep(.el-button) {
  flex: 1;
  min-width: 64px;
  margin-left: 0;
  padding-left: 8px;
  padding-right: 8px;
}
</style>
