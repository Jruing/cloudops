<template>
  <div>
    <el-card>
      <el-form inline class="filter-bar">
        <el-form-item label="名称">
          <el-input v-model="filters.name" placeholder="按名称过滤" clearable style="width: 160px" @keyup.enter="load" />
        </el-form-item>
        <el-form-item>
          <el-button type="primary" @click="load">查询</el-button>
          <el-button @click="resetFilters">重置</el-button>
        </el-form-item>
      </el-form>
      <div class="toolbar">
        <el-button type="primary" v-permission="'role:create'" @click="openDialog()">新建角色</el-button>
        <el-button @click="load">刷新</el-button>
      </div>
      <el-table :data="roles" v-loading="loading" border stripe>
        <el-table-column prop="id" label="ID" width="60" />
        <el-table-column prop="name" label="名称" width="120" />
        <el-table-column prop="code" label="编码" width="120" />
        <el-table-column prop="description" label="描述" min-width="180" />
        <el-table-column label="内置" width="70">
          <template #default="{ row }">
            <el-tag size="small" :type="row.is_builtin ? 'warning' : 'info'">{{ row.is_builtin ? '是' : '否' }}</el-tag>
          </template>
        </el-table-column>
        <el-table-column label="权限数" width="80">
          <template #default="{ row }">{{ row.permissions?.length || 0 }}</template>
        </el-table-column>
        <el-table-column label="资源数" width="80">
          <template #default="{ row }">{{ row.resources?.length || 0 }}</template>
        </el-table-column>
        <el-table-column label="操作" width="300" fixed="right">
          <template #default="{ row }">
            <div class="op-cell">
              <el-button size="small" type="primary" v-permission="'role:bind-permission'" @click="openPerm(row)">权限</el-button>
              <el-button size="small" type="warning" v-permission="'role:bind-resource'" @click="openResource(row)">资源</el-button>
              <el-button size="small" v-permission="'role:update'" @click="openDialog(row)">编辑</el-button>
              <el-button size="small" type="danger" v-permission="'role:delete'" @click="remove(row)">删除</el-button>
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

    <el-dialog v-model="dialogVisible" :title="form.id ? '编辑角色' : '新建角色'" width="420px">
      <el-form ref="formRef" :model="form" :rules="formRules" label-width="90px">
        <el-form-item label="名称" prop="name">
          <el-input v-model="form.name" placeholder="请输入角色名称" />
        </el-form-item>
        <el-form-item label="编码" prop="code">
          <el-input v-model="form.code" :disabled="!!form.id" placeholder="小写字母/数字/_/-" />
        </el-form-item>
        <el-form-item label="描述">
          <el-input v-model="form.description" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="dialogVisible = false">取消</el-button>
        <el-button type="primary" @click="save">保存</el-button>
      </template>
    </el-dialog>

    <el-dialog v-model="permVisible" :title="`权限分配 - ${permTarget?.name}`" width="520px">
      <el-checkbox-group v-model="checkedPerms">
        <div v-for="group in permGroups" :key="group.label" style="margin-bottom: 12px">
          <div class="group-label">{{ group.label }}</div>
          <el-checkbox v-for="p in group.items" :key="p.id" :value="p.id" style="width: 33%">
            {{ p.name }}
          </el-checkbox>
        </div>
      </el-checkbox-group>
      <template #footer>
        <el-button @click="permVisible = false">取消</el-button>
        <el-button type="primary" @click="savePerms">保存</el-button>
      </template>
    </el-dialog>

    <el-dialog v-model="resourceVisible" :title="`资源绑定 - ${resourceTarget?.name}`" width="520px">
      <el-radio-group v-model="resourceType" style="margin-bottom: 12px">
        <el-radio-button value="server">服务器</el-radio-button>
        <el-radio-button value="business_service">业务服务</el-radio-button>
      </el-radio-group>
      <el-select v-model="checkedResources" multiple filterable style="width: 100%" placeholder="选择资源">
        <el-option v-for="item in resourceOptions" :key="item.id" :label="item.name" :value="item.id" />
      </el-select>
      <template #footer>
        <el-button @click="resourceVisible = false">取消</el-button>
        <el-button type="primary" @click="saveResources">保存</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, reactive, ref } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { roleApi, serverApi, serviceApi } from '@/api'

const roles = ref<any[]>([])
const allPerms = ref<any[]>([])
const servers = ref<any[]>([])
const services = ref<any[]>([])
const loading = ref(false)
const dialogVisible = ref(false)
const permVisible = ref(false)
const resourceVisible = ref(false)
const permTarget = ref<any>(null)
const resourceTarget = ref<any>(null)
const checkedPerms = ref<number[]>([])
const resourceType = ref('server')
const checkedResources = ref<number[]>([])

// 查询条件 + 分页
const filters = ref<Record<string, string>>({ name: '' })
const total = ref(0)
const page = ref(1)
const pageSize = ref(20)
const form = reactive<any>({ id: 0, name: '', code: '', description: '' })

const formRef = ref()
const formRules = {
  name: [{ required: true, message: '请输入角色名称', trigger: 'blur' }],
  code: [
    { required: true, message: '请输入角色编码', trigger: 'blur' },
    { pattern: /^[a-z0-9_-]+$/, message: '仅支持小写字母/数字/_/-', trigger: 'blur' },
  ],
}
const permGroups = computed(() => {
  const groups: Record<string, any[]> = { 其他: [] }
  for (const p of allPerms.value) {
    const key = p.code.split(':')[0] || '其他'
    const labelMap: Record<string, string> = { menu: '菜单', server: '服务器', service: '业务服务', user: '用户', role: '角色', cloud: '云账号', audit: '审计', webshell: 'WebShell' }
    const label = labelMap[key] || '其他'
    ;(groups[label] = groups[label] || []).push(p)
  }
  return Object.entries(groups).map(([label, items]) => ({ label, items }))
})

const resourceOptions = computed(() =>
  resourceType.value === 'server' ? servers.value : services.value
)

async function load() {
  loading.value = true
  try {
    const params: Record<string, unknown> = {
      ...filters.value,
      page: page.value,
      page_size: pageSize.value,
    }
    const data = await roleApi.list(params)
    roles.value = data.items || []
    total.value = data.total || 0
    allPerms.value = await roleApi.permissions()
    servers.value = await serverApi.list()
    services.value = await serviceApi.list()
  } finally {
    loading.value = false
  }
}

function resetFilters() {
  filters.value = { name: '' }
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
    id: row?.id || 0, name: row?.name || '', code: row?.code || '', description: row?.description || '',
  })
  dialogVisible.value = true
}

async function save() {
  try {
    await formRef.value.validate()
  } catch {
    return // 验证未通过，阻止提交
  }
  if (form.id) {
    await roleApi.update(form.id, { name: form.name, description: form.description })
  } else {
    await roleApi.create({ ...form })
  }
  ElMessage.success('保存成功')
  dialogVisible.value = false
  load()
}

async function remove(row: any) {
  await ElMessageBox.confirm(`确定删除角色「${row.name}」？`, '提示', { type: 'warning' })
  await roleApi.remove(row.id)
  ElMessage.success('已删除')
  load()
}

function openPerm(row: any) {
  permTarget.value = row
  checkedPerms.value = (row.permissions || []).map((p: any) => p.id)
  permVisible.value = true
}

async function savePerms() {
  await roleApi.bindPermissions(permTarget.value.id, checkedPerms.value)
  ElMessage.success('权限已更新')
  permVisible.value = false
  load()
}

function openResource(row: any) {
  resourceTarget.value = row
  resourceType.value = 'server'
  checkedResources.value = (row.resources || [])
    .filter((r: any) => r.resource_type === 'server')
    .map((r: any) => r.resource_id)
  resourceVisible.value = true
}

async function saveResources() {
  await roleApi.bindResources(resourceTarget.value.id, resourceType.value, checkedResources.value)
  ElMessage.success('资源已更新')
  resourceVisible.value = false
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
.group-label {
  font-weight: 600;
  margin-bottom: 6px;
  color: #409eff;
}
.op-cell {
  display: flex;
  gap: 6px;
  white-space: nowrap;
}
.op-cell :deep(.el-button) {
  flex: 1;
  min-width: 56px;
  margin-left: 0;
  padding-left: 8px;
  padding-right: 8px;
}
</style>
