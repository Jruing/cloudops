import http from './http'

export const authApi = {
  login: (data: { username: string; password: string }) =>
    http.post('/auth/login', data),
  me: () => http.get('/auth/me'),
  changePassword: (data: { old_password: string; new_password: string }) =>
    http.put('/auth/password', data),
}

export const userApi = {
  list: (params?: Record<string, unknown>) => http.get('/users', { params }),
  create: (data: unknown) => http.post('/users', data),
  update: (id: number, data: unknown) => http.put(`/users/${id}`, data),
  remove: (id: number) => http.delete(`/users/${id}`),
}

export const roleApi = {
  list: (params?: Record<string, unknown>) => http.get('/roles', { params }),
  create: (data: unknown) => http.post('/roles', data),
  update: (id: number, data: unknown) => http.put(`/roles/${id}`, data),
  remove: (id: number) => http.delete(`/roles/${id}`),
  bindPermissions: (id: number, permission_ids: number[]) =>
    http.put(`/roles/${id}/permissions`, { permission_ids }),
  bindResources: (id: number, resource_type: string, resource_ids: number[]) =>
    http.put(`/roles/${id}/resources`, { resource_type, resource_ids }),
  bindCredentials: (
    id: number,
    bindings: { server_id: number; credential_ids: number[] }[],
  ) => http.put(`/roles/${id}/credentials`, { bindings }),
  permissions: () => http.get('/roles/permissions'),
}

export const serverApi = {
  list: (params?: Record<string, unknown>) => http.get('/servers', { params }),
  get: (id: number) => http.get(`/servers/${id}`),
  create: (data: unknown) => http.post('/servers', data),
  update: (id: number, data: unknown) => http.put(`/servers/${id}`, data),
  remove: (id: number) => http.delete(`/servers/${id}`),
  // SSH 账号凭据
  credentials: (id: number) => http.get(`/servers/${id}/credentials`),
  addCredential: (id: number, data: unknown) => http.post(`/servers/${id}/credentials`, data),
  updateCredential: (id: number, credId: number, data: unknown) =>
    http.put(`/servers/${id}/credentials/${credId}`, data),
  removeCredential: (id: number, credId: number) =>
    http.delete(`/servers/${id}/credentials/${credId}`),
}

export const serviceApi = {
  list: (params?: Record<string, unknown>) => http.get('/services', { params }),
  create: (data: unknown) => http.post('/services', data),
  update: (id: number, data: unknown) => http.put(`/services/${id}`, data),
  remove: (id: number) => http.delete(`/services/${id}`),
  bindServers: (id: number, server_ids: number[]) =>
    http.put(`/services/${id}/servers`, server_ids),
}

export const cloudApi = {
  list: () => http.get('/clouds'),
  create: (data: unknown) => http.post('/clouds', data),
  update: (id: number, data: unknown) => http.put(`/clouds/${id}`, data),
  remove: (id: number) => http.delete(`/clouds/${id}`),
  sync: (id: number, instanceIds?: string[]) =>
    http.post(`/clouds/${id}/sync`, { instance_ids: instanceIds || [] }),
  syncPreview: (id: number) => http.post(`/clouds/${id}/sync-preview`),
}
export const auditApi = {
  sessions: (params?: Record<string, unknown>) =>
    http.get('/webshell/sessions', { params }),
  commands: (sessionId: number) => http.get(`/webshell/sessions/${sessionId}/commands`),
  recording: (sessionId: number) => http.get(`/webshell/sessions/${sessionId}/recording`),
  remove: (sessionId: number) => http.delete(`/webshell/sessions/${sessionId}`),
}

export const sftpApi = {
  list: (params: Record<string, unknown>) => http.get('/sftp/list', { params }),
  upload: (
    serverId: number,
    credentialId: number,
    path: string,
    file: File,
    onProgress?: (percent: number) => void,
    signal?: AbortSignal,
  ) => {
    const form = new FormData()
    form.append('file', file)
    return http.post('/sftp/upload', form, {
      params: { server_id: serverId, credential_id: credentialId, path },
      timeout: 0, // 大文件上传不受默认 30s 限制（由后端 SFTP_OP_TIMEOUT 兜底）
      signal,
      onUploadProgress: (e) => {
        if (e.total && onProgress) {
          onProgress(Math.round((e.loaded / e.total) * 100))
        }
      },
    })
  },
  download: (serverId: number, credentialId: number, path: string) =>
    http.get('/sftp/download', {
      params: { server_id: serverId, credential_id: credentialId, path },
      responseType: 'blob',
      timeout: 0,
    }),
  logs: (params?: Record<string, unknown>) => http.get('/sftp/logs', { params }),
}
