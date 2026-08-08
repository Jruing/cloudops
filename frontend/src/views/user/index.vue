<template>
  <div>
    <el-card>
      <el-form inline class="filter-bar">
        <el-form-item label="用户名">
          <el-input v-model="filters.username" placeholder="按用户名过滤" clearable style="width: 160px" @keyup.enter="load" />
        </el-form-item>
        <el-form-item>
          <el-button type="primary" @click="load">查询</el-button>
          <el-button @click="resetFilters">重置</el-button>
        </el-form-item>
      </el-form>
      <div class="toolbar">
        <el-button type="primary" v-permission="'user:create'" @click="openDialog()">新建用户</el-button>
        <el-button @click="load">刷新</el-button>
      </div>
      <el-table :data="users" v-loading="loading" border stripe>
        <el-table-column prop="id" label="ID" width="60" />
        <el-table-column prop="username" label="用户名" min-width="120" />
        <el-table-column prop="display_name" label="显示名" min-width="120" />
        <el-table-column prop="email" label="邮箱" min-width="160" />
        <el-table-column label="角色" min-width="160">
          <template #default="{ row }">
            <el-tag v-for="r in row.roles" :key="r.id" size="small" style="margin-right: 4px">{{ r.name }}</el-tag>
          </template>
        </el-table-column>
        <el-table-column prop="is_active" label="状态" width="80">
          <template #default="{ row }">
            <el-tag :type="row.is_active ? 'success' : 'danger'">{{ row.is_active ? '启用' : '禁用' }}</el-tag>
          </template>
        </el-table-column>
        <el-table-column label="操作" width="200" fixed="right">
          <template #default="{ row }">
            <div class="op-cell">
              <el-button size="small" v-permission="'user:update'" @click="openDialog(row)">编辑</el-button>
              <el-button size="small" type="danger" v-permission="'user:delete'" @click="remove(row)">删除</el-button>
            </div>
          </template>
        </el-table-column>
      </el-table>
      <div class="pager">
        <el-pagination
          background layout="total, prev, pager, next, sizes"
          :total="total" :page-size="pageSize" :current-page="page"
          :page-sizes="[10, 20, 50, 100]"
          @current-change="onPageChange" @size-change="onSizeChange"
        />
      </div>
    </el-card>

    <el-dialog v-model="dialogVisible" :title="form.id ? '编辑用户' : '新建用户'" width="480px">
      <el-form ref="formRef" :model="form" :rules="formRules" label-width="90px">
        <el-form-item label="用户名" prop="username">
          <el-input v-model="form.username" :disabled="!!form.id" placeholder="字母/数字/._-" />
        </el-form-item>
        <el-form-item label="密码" prop="password" :required="!form.id">
          <el-input v-model="form.password" type="password" show-password :placeholder="form.id ? '留空则不修改' : ''" />
        </el-form-item>
        <el-form-item label="显示名">
          <el-input v-model="form.display_name" />
        </el-form-item>
        <el-form-item label="邮箱" prop="email">
          <el-input v-model="form.email" placeholder="可选" />
        </el-form-item>
        <el-form-item label="角色">
          <el-select v-model="form.role_ids" multiple style="width: 100%">
            <el-option v-for="r in roles" :key="r.id" :label="r.name" :value="r.id" />
          </el-select>
        </el-form-item>
        <el-form-item label="启用" v-if="form.id">
          <el-switch v-model="form.is_active" />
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
import { ElMessage, ElMessageBox } from 'element-plus'
import { userApi, roleApi } from '@/api'

const users = ref<any[]>([])
const roles = ref<any[]>([])
const loading = ref(false)
const dialogVisible = ref(false)

// 查询条件 + 分页
const filters = ref<Record<string, string>>({ username: '' })
const total = ref(0)
const page = ref(1)
const pageSize = ref(20)
const form = reactive<any>({
  id: 0, username: '', password: '', display_name: '', email: '', role_ids: [], is_active: true,
})

const formRef = ref()
const formRules = {
  username: [
    { required: true, message: '请输入用户名', trigger: 'blur' },
    { pattern: /^[a-zA-Z0-9_.-]+$/, message: '仅支持字母/数字/._-', trigger: 'blur' },
  ],
  password: [
    {
      validator: (_rule: unknown, value: string, callback: (err?: Error) => void) => {
        if (!form.id && !value) {
          callback(new Error('请输入密码'))
        } else if (value && value.length < 6) {
          callback(new Error('密码至少 6 位'))
        } else {
          callback()
        }
      },
      trigger: 'blur',
    },
  ],
  email: [
    {
      type: 'email',
      message: '邮箱格式不正确',
      trigger: 'blur',
    },
  ],
}
async function load() {
  loading.value = true
  try {
    const params: Record<string, unknown> = {
      ...filters.value,
      page: page.value,
      page_size: pageSize.value,
    }
    const data = await userApi.list(params)
    users.value = data.items || []
    total.value = data.total || 0
    roles.value = await roleApi.list()
  } finally {
    loading.value = false
  }
}

function resetFilters() {
  filters.value = { username: '' }
  page.value = 1
  load()
}

function onPageChange(p: number) {
  page.value = p
  load()
}

function onSizeChange(size: number) {
  pageSize.value = size
  page.value = 1
  load()
}

function openDialog(row?: any) {
  Object.assign(form, {
    id: row?.id || 0, username: row?.username || '', password: '',
    display_name: row?.display_name || '', email: row?.email || '',
    role_ids: (row?.roles || []).map((r: any) => r.id),
    is_active: row?.is_active ?? true,
  })
  dialogVisible.value = true
}

async function save() {
  try {
    await formRef.value.validate()
  } catch {
    return // 验证未通过，阻止提交
  }
  const payload: any = {
    username: form.username,
    display_name: form.display_name,
    email: form.email,
    role_ids: form.role_ids,
  }
  if (form.password) {
    payload.password = form.password
  }
  if (form.id) {
    payload.is_active = form.is_active
    await userApi.update(form.id, payload)
  } else {
    payload.password = form.password || '123456'
    await userApi.create(payload)
  }
  ElMessage.success('保存成功')
  dialogVisible.value = false
  load()
}

async function remove(row: any) {
  await ElMessageBox.confirm(`确定删除用户「${row.username}」？`, '提示', { type: 'warning' })
  await userApi.remove(row.id)
  ElMessage.success('已删除')
  load()
}

onMounted(load)
</script>

<style scoped>
.toolbar {
  margin-bottom: 12px;
}
.filter-bar :deep(.el-form-item) {
  margin-bottom: 12px;
  margin-right: 12px;
}
.pager {
  display: flex;
  justify-content: flex-end;
  margin-top: 12px;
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
