<template>
  <div>
    <el-card>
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
    </el-card>

    <el-dialog v-model="dialogVisible" :title="form.id ? '编辑服务' : '新建服务'" width="480px">
      <el-form :model="form" label-width="90px">
        <el-form-item label="名称" required>
          <el-input v-model="form.name" />
        </el-form-item>
        <el-form-item label="编码" required>
          <el-input v-model="form.code" :disabled="!!form.id" />
        </el-form-item>
        <el-form-item label="端口">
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

const form = reactive<any>({ id: 0, name: '', code: '', description: '', port: 0 })

async function load() {
  loading.value = true
  try {
    services.value = await serviceApi.list()
    allServers.value = await serverApi.list()
  } finally {
    loading.value = false
  }
}

function openDialog(row?: any) {
  Object.assign(form, {
    id: row?.id || 0, name: row?.name || '', code: row?.code || '',
    description: row?.description || '', port: row?.port || 0,
  })
  dialogVisible.value = true
}

async function save() {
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
