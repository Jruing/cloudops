<template>
  <div>
    <el-card>
      <el-form inline class="filter-bar">
        <el-form-item label="IP">
          <el-input v-model="filters.ip" placeholder="按 IP 过滤" clearable style="width: 150px" @keyup.enter="load" />
        </el-form-item>
        <el-form-item label="云厂商">
          <el-select v-model="filters.cloud_provider" placeholder="全部" clearable style="width: 120px">
            <el-option label="手动" value="manual" />
            <el-option label="阿里云" value="aliyun" />
            <el-option label="腾讯云" value="tencent" />
            <el-option label="AWS" value="aws" />
          </el-select>
        </el-form-item>
        <el-form-item label="来源">
          <el-select v-model="filters.source" placeholder="全部" clearable style="width: 110px">
            <el-option label="同步" value="sync" />
            <el-option label="手动" value="manual" />
          </el-select>
        </el-form-item>
        <el-form-item label="状态">
          <el-select v-model="filters.status" placeholder="全部" clearable style="width: 120px">
            <el-option label="运行中" value="running" />
            <el-option label="已停止" value="stopped" />
            <el-option label="未知" value="unknown" />
          </el-select>
        </el-form-item>
        <el-form-item>
          <el-button type="primary" @click="load">查询</el-button>
          <el-button @click="resetFilters">重置</el-button>
        </el-form-item>
      </el-form>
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
        <el-table-column label="操作" width="400" fixed="right">
          <template #default="{ row }">
            <div class="op-cell">
              <el-button size="small" type="primary" v-permission="'webshell:connect'" @click="openTerminal(row)">WebShell</el-button>
              <el-button size="small" v-permission="'webshell:connect'" @click="openFile(row)">文件</el-button>
              <el-button size="small" v-permission="'server:update'" @click="openCredDialog(row)">账号</el-button>
              <el-button size="small" v-permission="'server:update'" @click="openDialog(row)">编辑</el-button>
              <el-button size="small" type="danger" v-permission="'server:delete'" @click="remove(row)">删除</el-button>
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

    <el-dialog v-model="dialogVisible" :title="form.id ? '编辑服务器' : '录入服务器'" width="680px">
      <el-radio-group v-model="entryMode" class="entry-mode" :disabled="!!form.id">
        <el-radio-button value="manual">手动录入</el-radio-button>
        <el-radio-button value="cloud">云厂商同步</el-radio-button>
      </el-radio-group>

      <!-- 手动录入 -->
      <el-form v-if="entryMode === 'manual'" ref="formRef" :model="form" :rules="formRules" label-width="100px">
        <el-form-item label="名称" prop="name">
          <el-input v-model="form.name" placeholder="请输入服务器名称" />
        </el-form-item>
        <el-form-item label="IP" prop="ip">
          <el-input v-model="form.ip" placeholder="请输入 IP 地址" />
        </el-form-item>
        <el-form-item label="云厂商" prop="cloud_provider">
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
        <el-form-item label="SSH端口" prop="ssh_port">
          <el-input-number v-model="form.ssh_port" :min="1" :max="65535" />
        </el-form-item>
        <el-form-item label="SSH用户" prop="ssh_username">
          <el-input v-model="form.ssh_username" />
        </el-form-item>
        <el-form-item label="凭据类型">
          <el-radio-group v-model="form.credential_type">
            <el-radio-button value="password">密码</el-radio-button>
            <el-radio-button value="private_key">私钥</el-radio-button>
          </el-radio-group>
        </el-form-item>
        <el-form-item v-if="form.credential_type === 'password'" label="SSH密码" prop="ssh_password">
          <el-input v-model="form.ssh_password" type="password" show-password placeholder="留空则不修改" />
        </el-form-item>
        <el-form-item v-else label="SSH私钥" prop="ssh_private_key">
          <el-input v-model="form.ssh_private_key" type="textarea" :rows="5" placeholder="粘贴 PEM 私钥内容（-----BEGIN RSA PRIVATE KEY-----...）；留空则不修改" />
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

      <!-- 云厂商同步 -->
      <div v-else class="sync-panel">
        <el-alert v-if="cloudAccounts.length === 0" type="info" :closable="false"
          title="尚未配置云账号，请先到「云账号」页面添加。" show-icon style="margin-bottom: 12px" />
        <template v-else>
          <div class="sync-row">
            <el-select v-model="selectedCloudId" placeholder="选择云账号" style="width: 240px">
              <el-option v-for="a in cloudAccounts" :key="a.id"
                :label="`${providerName(a.provider)} - ${a.name}`" :value="a.id" />
            </el-select>
            <el-button type="primary" :loading="previewLoading" @click="fetchPreview">拉取实例</el-button>
          </div>
          <el-table :data="previewInstances" v-loading="previewLoading" border stripe size="small"
            max-height="320" style="margin-top: 12px" @selection-change="onSelectChange">
            <el-table-column type="selection" width="45" :selectable="(row: any) => !row.exists" />
            <el-table-column prop="instance_id" label="实例ID" min-width="150" />
            <el-table-column prop="name" label="名称" min-width="120" />
            <el-table-column prop="ip" label="IP" width="130" />
            <el-table-column prop="region" label="地域" width="110" />
            <el-table-column prop="status" label="状态" width="90" />
            <el-table-column label="已在库" width="80">
              <template #default="{ row }">
                <el-tag size="small" :type="row.exists ? 'info' : 'success'">{{ row.exists ? '是' : '否' }}</el-tag>
              </template>
            </el-table-column>
          </el-table>
          <div v-if="previewInstances.length === 0 && !previewLoading" class="empty-hint">
            选择云账号后点击「拉取实例」查看可同步的服务器。
          </div>
        </template>
      </div>

      <template #footer>
        <el-button @click="dialogVisible = false">取消</el-button>
        <el-button v-if="entryMode === 'manual'" type="primary" @click="save">保存</el-button>
        <el-button v-else type="primary" :loading="syncLoading" @click="confirmSync">确认同步</el-button>
      </template>
    </el-dialog>

    <!-- SSH 账号管理 -->
    <el-dialog v-model="credDialogVisible" :title="`SSH 账号 - ${credServer?.name || ''}`" width="560px">
      <el-table :data="credList" size="small" border stripe>
        <el-table-column prop="username" label="用户名" min-width="110" />
        <el-table-column label="类型" width="80">
          <template #default="{ row }">
            <el-tag size="small" :type="row.credential_type === 'private_key' ? 'warning' : 'info'">
              {{ row.credential_type === 'private_key' ? '私钥' : '密码' }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column label="凭据" width="80">
          <template #default="{ row }">
            <el-tag size="small" :type="row.has_credential ? 'success' : 'danger'">
              {{ row.has_credential ? '已配置' : '未配置' }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column label="默认" width="70">
          <template #default="{ row }">
            <el-tag v-if="row.is_default" size="small" type="primary">默认</el-tag>
          </template>
        </el-table-column>
        <el-table-column label="操作" width="150">
          <template #default="{ row }">
            <el-button size="small" @click="editCred(row)">编辑</el-button>
            <el-button size="small" type="danger" @click="removeCred(row)">删除</el-button>
          </template>
        </el-table-column>
      </el-table>
      <div style="margin-top: 12px; text-align: right">
        <el-button type="primary" @click="editCred(null)">添加账号</el-button>
      </div>

      <el-divider v-if="credFormVisible" />
      <el-form v-if="credFormVisible" ref="credFormRef" :model="credForm" :rules="credFormRules" label-width="90px">
        <el-form-item label="用户名" prop="username">
          <el-input v-model="credForm.username" placeholder="如 root / deploy" />
        </el-form-item>
        <el-form-item label="凭据类型">
          <el-radio-group v-model="credForm.credential_type">
            <el-radio-button value="password">密码</el-radio-button>
            <el-radio-button value="private_key">私钥</el-radio-button>
          </el-radio-group>
        </el-form-item>
        <el-form-item v-if="credForm.credential_type === 'password'" label="密码" prop="password">
          <el-input v-model="credForm.password" type="password" show-password :placeholder="credForm.id ? '留空则不修改' : ''" />
        </el-form-item>
        <el-form-item v-else label="私钥" prop="private_key">
          <el-input v-model="credForm.private_key" type="textarea" :rows="4" :placeholder="credForm.id ? '留空则不修改' : ''" />
        </el-form-item>
        <el-form-item label="设为默认">
          <el-switch v-model="credForm.is_default" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="credDialogVisible = false">关闭</el-button>
        <el-button v-if="credFormVisible" type="primary" @click="saveCred">保存账号</el-button>
      </template>
    </el-dialog>

    <!-- WebShell 账号选择 -->
    <el-dialog v-model="termSelectVisible" :title="pendingAction === 'file' ? '选择文件管理账号' : '选择登录账号'" width="420px">
      <el-radio-group v-model="terminalCredId" class="cred-select">
        <el-radio v-for="c in terminalCreds" :key="c.id" :value="c.id">
          <span class="cred-name">{{ c.username }}</span>
          <el-tag size="small" :type="c.credential_type === 'private_key' ? 'warning' : 'info'" class="cred-tag">
            {{ c.credential_type === 'private_key' ? '私钥' : '密码' }}
          </el-tag>
          <el-tag v-if="c.is_default" size="small" type="primary" class="cred-tag">默认</el-tag>
        </el-radio>
      </el-radio-group>
      <template #footer>
        <el-button @click="termSelectVisible = false">取消</el-button>
        <el-button type="primary" @click="confirmTerminal">{{ pendingAction === 'file' ? '进入' : '连接' }}</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { onMounted, reactive, ref } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage, ElMessageBox } from 'element-plus'
import { serverApi, serviceApi, cloudApi } from '@/api'
import { nextTabId } from '@/utils/tab'
const router = useRouter()
const servers = ref<any[]>([])
const services = ref<any[]>([])
const loading = ref(false)
const dialogVisible = ref(false)
const entryMode = ref('manual')
const cloudAccounts = ref<any[]>([])
const selectedCloudId = ref<number | null>(null)
const previewInstances = ref<any[]>([])
const previewLoading = ref(false)
const syncLoading = ref(false)
const selectedIds = ref<string[]>([])

// SSH 账号管理
const credDialogVisible = ref(false)
const credServer = ref<any>(null)
const credList = ref<any[]>([])
const credFormVisible = ref(false)
const credFormRef = ref()
const credForm = reactive<any>({ id: 0, username: '', credential_type: 'password', password: '', private_key: '', is_default: false })
const credFormRules = {
  username: [{ required: true, message: '请输入用户名', trigger: 'blur' }],
  password: [
    {
      validator: (_r: unknown, v: string, cb: (e?: Error) => void) => {
        if (!credForm.id && credForm.credential_type === 'password' && !v) {
          cb(new Error('请输入密码'))
        } else {
          cb()
        }
      },
      trigger: 'blur',
    },
  ],
  private_key: [
    {
      validator: (_r: unknown, v: string, cb: (e?: Error) => void) => {
        if (!credForm.id && credForm.credential_type === 'private_key' && !v) {
          cb(new Error('请输入私钥'))
        } else {
          cb()
        }
      },
      trigger: 'blur',
    },
  ],
}

// WebShell 账号选择
const termSelectVisible = ref(false)
const terminalServer = ref<any>(null)
const terminalCreds = ref<any[]>([])
const terminalCredId = ref<number | null>(null)
const pendingAction = ref<'terminal' | 'file'>('terminal')

// 查询条件 + 分页
const filters = ref<Record<string, string>>({ ip: '', cloud_provider: '', source: '', status: '' })
const total = ref(0)
const page = ref(1)
const pageSize = ref(20)
const form = reactive<any>({
  id: 0, name: '', ip: '', cloud_provider: 'manual', region: '',
  ssh_port: 22, ssh_username: 'root', credential_type: 'password',
  ssh_password: '', ssh_private_key: '',
  service_ids: [], remark: '',
})

const formRef = ref()
const formRules = {
  name: [{ required: true, message: '请输入服务器名称', trigger: 'blur' }],
  ip: [
    { required: true, message: '请输入 IP 地址', trigger: 'blur' },
    {
      pattern: /^((25[0-5]|2[0-4]\d|1\d\d|[1-9]?\d)\.){3}(25[0-5]|2[0-4]\d|1\d\d|[1-9]?\d)$/,
      message: 'IP 格式不正确',
      trigger: 'blur',
    },
  ],
  cloud_provider: [{ required: true, message: '请选择云厂商', trigger: 'change' }],
  ssh_port: [
    { required: true, message: '请输入 SSH 端口', trigger: 'change' },
    { type: 'number', min: 1, max: 65535, message: '端口范围 1-65535', trigger: 'change' },
  ],
  ssh_username: [{ required: true, message: '请输入 SSH 用户', trigger: 'blur' }],
  ssh_password: [
    {
      validator: (_rule: unknown, value: string, callback: (err?: Error) => void) => {
        // 新建 + 密码模式时必填；编辑时留空表示不修改
        if (!form.id && form.credential_type === 'password' && !value) {
          callback(new Error('请输入 SSH 密码'))
        } else {
          callback()
        }
      },
      trigger: 'blur',
    },
  ],
  ssh_private_key: [
    {
      validator: (_rule: unknown, value: string, callback: (err?: Error) => void) => {
        if (!form.id && form.credential_type === 'private_key' && !value) {
          callback(new Error('请输入 SSH 私钥'))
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
    const params: Record<string, unknown> = {
      ...filters.value,
      page: page.value,
      page_size: pageSize.value,
    }
    const data = await serverApi.list(params)
    servers.value = data.items || []
    total.value = data.total || 0
    services.value = await serviceApi.list()
    try {
      cloudAccounts.value = await cloudApi.list()
    } catch {
      cloudAccounts.value = [] // 无 cloud:list 权限时静默
    }
  } finally {
    loading.value = false
  }
}

function resetFilters() {
  filters.value = { ip: '', cloud_provider: '', source: '', status: '' }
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
    credential_type: row?.credential_type || 'password',
    ssh_password: '', ssh_private_key: '',
    service_ids: (row?.services || []).map((s: any) => s.id),
    remark: row?.remark || '',
  })
  entryMode.value = 'manual'
  selectedCloudId.value = null
  previewInstances.value = []
  selectedIds.value = []
  dialogVisible.value = true
}

async function save() {
  try {
    await formRef.value.validate()
  } catch {
    return // 验证未通过，阻止提交
  }
  const payload: Record<string, unknown> = {
    name: form.name, ip: form.ip, cloud_provider: form.cloud_provider,
    region: form.region, ssh_port: form.ssh_port, ssh_username: form.ssh_username,
    remark: form.remark, service_ids: form.service_ids,
  }
  if (form.credential_type === 'private_key') {
    // 私钥模式：只提交私钥；切到私钥后密码字段留空
    if (form.ssh_private_key) {
      payload.ssh_private_key = form.ssh_private_key
    }
  } else {
    // 密码模式：提交密码；若从私钥切回密码且输入了新密码则覆盖
    if (form.ssh_password) {
      payload.ssh_password = form.ssh_password
    }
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

// ── SSH 账号管理 ───────────────────────────────────────────────────

async function openCredDialog(row: any) {
  credServer.value = row
  credFormVisible.value = false
  credDialogVisible.value = true
  credList.value = await serverApi.credentials(row.id)
}

function editCred(row: any | null) {
  if (row) {
    Object.assign(credForm, {
      id: row.id, username: row.username, credential_type: row.credential_type,
      password: '', private_key: '', is_default: row.is_default,
    })
  } else {
    Object.assign(credForm, {
      id: 0, username: '', credential_type: 'password', password: '', private_key: '', is_default: false,
    })
  }
  credFormVisible.value = true
}

async function saveCred() {
  try {
    await credFormRef.value.validate()
  } catch {
    return
  }
  const payload: Record<string, unknown> = {
    username: credForm.username,
    is_default: credForm.is_default,
  }
  if (credForm.credential_type === 'private_key') {
    if (credForm.private_key) payload.private_key = credForm.private_key
  } else if (credForm.password) {
    payload.password = credForm.password
  }
  if (credForm.id) {
    await serverApi.updateCredential(credServer.value.id, credForm.id, payload)
  } else {
    await serverApi.addCredential(credServer.value.id, payload)
  }
  ElMessage.success('账号已保存')
  credFormVisible.value = false
  credList.value = await serverApi.credentials(credServer.value.id)
}

async function removeCred(row: any) {
  await ElMessageBox.confirm(`确定删除账号「${row.username}」？`, '提示', { type: 'warning' })
  await serverApi.removeCredential(credServer.value.id, row.id)
  ElMessage.success('已删除')
  credList.value = await serverApi.credentials(credServer.value.id)
}

async function fetchPreview() {
  if (!selectedCloudId.value) {
    ElMessage.warning('请先选择云账号')
    return
  }
  previewLoading.value = true
  try {
    previewInstances.value = await cloudApi.syncPreview(selectedCloudId.value)
    selectedIds.value = []
  } finally {
    previewLoading.value = false
  }
}

function onSelectChange(rows: any[]) {
  selectedIds.value = rows.map((r) => r.instance_id)
}

async function confirmSync() {
  if (!selectedCloudId.value) {
    ElMessage.warning('请先选择云账号')
    return
  }
  if (selectedIds.value.length === 0) {
    ElMessage.warning('请勾选要同步的实例')
    return
  }
  syncLoading.value = true
  try {
    const result = await cloudApi.sync(selectedCloudId.value, selectedIds.value)
    ElMessage.success(`同步完成：新增 ${result.created}，更新 ${result.updated}`)
    dialogVisible.value = false
    load()
  } finally {
    syncLoading.value = false
  }
}

async function remove(row: any) {
  await ElMessageBox.confirm(`确定删除服务器「${row.name}」？`, '提示', { type: 'warning' })
  await serverApi.remove(row.id)
  ElMessage.success('已删除')
  load()
}

function pickAccount(row: any, action: 'terminal' | 'file', target: (id: number) => string) {
  // 获取该服务器的账号列表
  serverApi
    .credentials(row.id)
    .then((creds: any[]) => {
      pendingAction.value = action
      if (creds.length <= 1) {
        // 无账号或单账号：直接进入（后端缺省用主账号/唯一账号）
        const credId = creds.length === 1 ? creds[0].id : 0
        router.push(target(credId))
        return
      }
      // 多账号：弹选择器
      terminalServer.value = row
      terminalCreds.value = creds
      terminalCredId.value = creds.find((c) => c.is_default)?.id ?? creds[0].id
      termSelectVisible.value = true
    })
    .catch(() => {
      pendingAction.value = action
      router.push(target(0))
    })
}

function openTerminal(row: any) {
  pickAccount(row, 'terminal', (credId) => `/terminal/${row.id}?credential_id=${credId}&_t=${nextTabId()}`)
}

function openFile(row: any) {
  pickAccount(row, 'file', (credId) => `/sftp/${row.id}?credential_id=${credId}&_t=${nextTabId()}`)
}

function confirmTerminal() {
  const credId = terminalCredId.value || 0
  const serverId = terminalServer.value.id
  termSelectVisible.value = false
  if (pendingAction.value === 'file') {
    router.push(`/sftp/${serverId}?credential_id=${credId}&_t=${nextTabId()}`)
  } else {
    router.push(`/terminal/${serverId}?credential_id=${credId}&_t=${nextTabId()}`)
  }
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
.entry-mode {
  margin-bottom: 16px;
}
.sync-row {
  display: flex;
  gap: 8px;
  align-items: center;
}
.empty-hint {
  margin-top: 12px;
  color: #999;
  text-align: center;
}
.cred-select {
  display: flex;
  flex-direction: column;
  gap: 8px;
}
.cred-select :deep(.el-radio) {
  display: flex;
  align-items: center;
  height: 32px;
  margin-right: 0;
}
.cred-select :deep(.el-radio__label) {
  display: flex;
  align-items: center;
  flex: 1;
  overflow: hidden;
}
.cred-name {
  display: inline-block;
  width: 110px;
  text-align: left;
  font-weight: 600;
  flex-shrink: 0;
}
.cred-tag {
  margin-left: 8px;
  flex-shrink: 0;
}
</style>
