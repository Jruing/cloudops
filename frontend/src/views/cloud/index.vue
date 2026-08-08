<template>
  <div>
    <el-card>
      <div class="toolbar">
        <el-button type="primary" v-permission="'cloud:create'" @click="openDialog()">添加云账号</el-button>
        <el-button @click="load">刷新</el-button>
      </div>
      <el-table :data="accounts" v-loading="loading" border stripe>
        <el-table-column prop="id" label="ID" width="60" />
        <el-table-column prop="provider" label="云厂商" width="110">
          <template #default="{ row }">
            <el-tag :type="providerTag(row.provider)">{{ providerName(row.provider) }}</el-tag>
          </template>
        </el-table-column>
        <el-table-column prop="name" label="名称" min-width="140" />
        <el-table-column prop="regions" label="地域" min-width="140" />
        <el-table-column prop="enabled" label="启用" width="80">
          <template #default="{ row }">
            <el-tag :type="row.enabled ? 'success' : 'info'">{{ row.enabled ? '是' : '否' }}</el-tag>
          </template>
        </el-table-column>
        <el-table-column prop="last_sync_at" label="上次同步" width="180" />
        <el-table-column label="操作" width="260" fixed="right">
          <template #default="{ row }">
            <div class="op-cell">
              <el-button size="small" type="success" v-permission="'cloud:sync'" :loading="syncingId === row.id" @click="sync(row)">同步</el-button>
              <el-button size="small" v-permission="'cloud:update'" @click="openDialog(row)">编辑</el-button>
              <el-button size="small" type="danger" v-permission="'cloud:delete'" @click="remove(row)">删除</el-button>
            </div>
          </template>
        </el-table-column>
      </el-table>
    </el-card>

    <el-dialog v-model="dialogVisible" :title="form.id ? '编辑云账号' : '添加云账号'" width="500px">
      <el-form ref="formRef" :model="form" :rules="formRules" label-width="100px">
        <el-form-item label="云厂商" prop="provider">
          <el-select v-model="form.provider" :disabled="!!form.id">
            <el-option label="阿里云" value="aliyun" />
            <el-option label="腾讯云" value="tencent" />
            <el-option label="AWS" value="aws" />
          </el-select>
        </el-form-item>
        <el-form-item label="名称" prop="name">
          <el-input v-model="form.name" placeholder="请输入账号名称" />
        </el-form-item>
        <el-form-item :label="keyLabel1" prop="access_key">
          <el-input v-model="form.access_key" type="password" show-password :placeholder="form.id ? '留空则不修改' : ''" />
        </el-form-item>
        <el-form-item :label="keyLabel2" prop="secret_key">
          <el-input v-model="form.secret_key" type="password" show-password :placeholder="form.id ? '留空则不修改' : ''" />
        </el-form-item>
        <el-form-item label="地域">
          <el-input v-model="form.regions" placeholder="逗号分隔，如 cn-hangzhou,cn-beijing" />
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
import { computed, onMounted, reactive, ref } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { cloudApi } from '@/api'
const accounts = ref<any[]>([])
const loading = ref(false)
const dialogVisible = ref(false)
const syncingId = ref<number | null>(null)

// 各云厂商 API 密钥字段名
const KEY_LABELS: Record<string, [string, string]> = {
  aliyun: ['AccessKeyId', 'AccessKeySecret'],
  tencent: ['SecretId', 'SecretKey'],
  aws: ['Access Key ID', 'Secret Access Key'],
}
const keyLabel1 = computed(() => KEY_LABELS[form.provider]?.[0] ?? 'AccessKey')
const keyLabel2 = computed(() => KEY_LABELS[form.provider]?.[1] ?? 'SecretKey')
const form = reactive<any>({
  id: 0, provider: 'aliyun', name: '', access_key: '', secret_key: '', regions: '',
})

const formRef = ref()
const formRules = {
  provider: [{ required: true, message: '请选择云厂商', trigger: 'change' }],
  name: [{ required: true, message: '请输入账号名称', trigger: 'blur' }],
  access_key: [
    {
      validator: (_rule: unknown, value: string, callback: (err?: Error) => void) => {
        if (!form.id && !value) {
          callback(new Error(`请输入 ${keyLabel1.value}`))
        } else {
          callback()
        }
      },
      trigger: 'blur',
    },
  ],
  secret_key: [
    {
      validator: (_rule: unknown, value: string, callback: (err?: Error) => void) => {
        if (!form.id && !value) {
          callback(new Error(`请输入 ${keyLabel2.value}`))
        } else {
          callback()
        }
      },
      trigger: 'blur',
    },
  ],
}
async function load() {
  loading.value = true
  try {
    accounts.value = await cloudApi.list()
  } finally {
    loading.value = false
  }
}

function providerName(p: string) {
  return { aliyun: '阿里云', tencent: '腾讯云', aws: 'AWS' }[p] || p
}
function providerTag(p: string) {
  return { aliyun: '', tencent: 'warning', aws: 'danger' }[p] || 'info'
}

function openDialog(row?: any) {
  Object.assign(form, {
    id: row?.id || 0, provider: row?.provider || 'aliyun', name: row?.name || '',
    access_key: '', secret_key: '', regions: row?.regions || '',
  })
  dialogVisible.value = true
}

async function save() {
  try {
    await formRef.value.validate()
  } catch {
    return // 验证未通过，阻止提交
  }
  const payload = {
    provider: form.provider, name: form.name, regions: form.regions,
    access_key: form.access_key || undefined, secret_key: form.secret_key || undefined,
  }
  if (form.id) {
    await cloudApi.update(form.id, payload)
  } else {
    await cloudApi.create(payload)
  }
  ElMessage.success('保存成功')
  dialogVisible.value = false
  load()
}

async function remove(row: any) {
  await ElMessageBox.confirm(`确定删除云账号「${row.name}」？`, '提示', { type: 'warning' })
  await cloudApi.remove(row.id)
  ElMessage.success('已删除')
  load()
}

async function sync(row: any) {
  syncingId.value = row.id
  try {
    const result = await cloudApi.sync(row.id)
    ElMessage.success(`同步完成：新增 ${result.created}，更新 ${result.updated}，共 ${result.total} 台`)
    load()
  } finally {
    syncingId.value = null
  }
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
