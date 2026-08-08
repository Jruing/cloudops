<template>
  <div>
    <el-card>
      <el-form inline class="filter-bar">
        <el-form-item label="名称">
          <el-input v-model="filters.name" placeholder="按名称过滤" clearable style="width: 160px" @keyup.enter="load" />
        </el-form-item>
        <el-form-item label="状态">
          <el-select v-model="filters.status" placeholder="全部" clearable style="width: 120px">
            <el-option label="启用" value="active" />
            <el-option label="停用" value="inactive" />
          </el-select>
        </el-form-item>
        <el-form-item>
          <el-button type="primary" @click="load">查询</el-button>
          <el-button @click="resetFilters">重置</el-button>
        </el-form-item>
      </el-form>
      <div class="toolbar">
        <el-button type="primary" v-permission="'service:create'" @click="openDialog()">新建服务</el-button>
        <el-button @click="load">刷新</el-button>
      </div>
      <el-table :data="services" v-loading="loading" border stripe>
        <el-table-column prop="id" label="ID" width="60" />
        <el-table-column prop="name" label="名称" min-width="140" />
        <el-table-column prop="code" label="编码" width="160" />
        <el-table-column prop="port" label="端口" width="90" />
        <el-table-column prop="status" label="状态" width="90" />
        <el-table-column label="关联服务器" min-width="180">
          <template #default="{ row }">
            <el-tag v-for="s in row.servers" :key="s.id" size="small" style="margin-right: 4px">
              {{ s.name }}({{ s.ip }})
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column label="操作" width="230" fixed="right">
          <template #default="{ row }">
            <div class="op-cell">
              <el-button size="small" v-permission="'service:update'" @click="openDialog(row)">编辑</el-button>
              <el-button size="small" v-permission="'service:update'" @click="openBind(row)">绑服务器</el-button>
              <el-button size="small" type="danger" v-permission="'service:delete'" @click="remove(row)">删除</el-button>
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

    <el-dialog v-model="dialogVisible" :title="form.id ? '编辑服务' : '新建服务'" width="480px">
      <el-form ref="formRef" :model="form" :rules="formRules" label-width="90px">
        <el-form-item label="名称" prop="name">
          <el-input v-model="form.name" placeholder="请输入服务名称" />
        </el-form-item>
        <el-form-item label="编码" prop="code">
          <el-input v-model="form.code" :disabled="!!form.id" placeholder="如 order-service" />
        </el-form-item>
        <el-form-item label="端口" prop="port">
          <el-input-number v-model="form.port" :min="0" :max="65535" />
        </el-form-item>
        <el-form-item label="描述">
          <el-input v-model="form.description" type="textarea" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="dialogVisible = false">取消</el-button>
        <el-button type="primary" @click="save">保存</el-button>
      </template>
    </el-dialog>

    <el-dialog v-model="bindVisible" title="绑定服务器" width="480px">
      <el-select v-model="bindServerIds" multiple filterable style="width: 100%" placeholder="选择服务器">
        <el-option v-for="s in allServers" :key="s.id" :label="`${s.name} (${s.ip})`" :value="s.id" />
      </el-select>
      <template #footer>
        <el-button @click="bindVisible = false">取消</el-button>
        <el-button type="primary" @click="saveBind">保存</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { onMounted, reactive, ref } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { serviceApi, serverApi } from '@/api'

const services = ref<any[]>([])
const allServers = ref<any[]>([])
const loading = ref(false)
const dialogVisible = ref(false)
const bindVisible = ref(false)
const bindTarget = ref<any>(null)
const bindServerIds = ref<number[]>([])

// 查询条件 + 分页
const filters = ref<Record<string, string>>({ name: '', status: '' })
const total = ref(0)
const page = ref(1)
const pageSize = ref(20)
const form = reactive<any>({ id: 0, name: '', code: '', description: '', port: 0 })

const formRef = ref()
const formRules = {
  name: [{ required: true, message: '请输入服务名称', trigger: 'blur' }],
  code: [
    { required: true, message: '请输入服务编码', trigger: 'blur' },
    { pattern: /^[a-zA-Z0-9_-]+$/, message: '编码仅支持字母/数字/下划线/连字符', trigger: 'blur' },
  ],
  port: [
    { type: 'number', min: 0, max: 65535, message: '端口范围 0-65535', trigger: 'change' },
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
    const data = await serviceApi.list(params)
    services.value = data.items || []
    total.value = data.total || 0
    allServers.value = await serverApi.list()
  } finally {
    loading.value = false
  }
}

function resetFilters() {
  filters.value = { name: '', status: '' }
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
    id: row?.id || 0, name: row?.name || '', code: row?.code || '',
    description: row?.description || '', port: row?.port || 0,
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
    await serviceApi.update(form.id, { name: form.name, description: form.description, port: form.port })
  } else {
    await serviceApi.create({ ...form })
  }
  ElMessage.success('保存成功')
  dialogVisible.value = false
  load()
}

async function remove(row: any) {
  await ElMessageBox.confirm(`确定删除服务「${row.name}」？`, '提示', { type: 'warning' })
  await serviceApi.remove(row.id)
  ElMessage.success('已删除')
  load()
}

function openBind(row: any) {
  bindTarget.value = row
  bindServerIds.value = (row.servers || []).map((s: any) => s.id)
  bindVisible.value = true
}

async function saveBind() {
  await serviceApi.bindServers(bindTarget.value.id, bindServerIds.value)
  ElMessage.success('绑定成功')
  bindVisible.value = false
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
