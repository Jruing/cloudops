import axios from 'axios'
import { ElMessage } from 'element-plus'
import router from '@/router'

const http = axios.create({
  baseURL: '/api',
  timeout: 30000,
})

http.interceptors.request.use((config) => {
  const token = localStorage.getItem('token')
  if (token) {
    config.headers.Authorization = `Bearer ${token}`
  }
  return config
})

http.interceptors.response.use(
  (response) => {
    const data = response.data
    // 统一响应格式 {code, message, data}
    if (data && typeof data === 'object' && 'code' in data) {
      if (data.code !== 0) {
        ElMessage.error(data.message || '请求失败')
        return Promise.reject(new Error(data.message))
      }
      return data.data
    }
    return data
  },
  (error) => {
    // 主动中断（如关闭标签时 abort 进行中的上传）静默取消，不弹错误提示
    if ((error as { code?: string })?.code === 'ERR_CANCELED') {
      return Promise.reject(error)
    }
    const status = error.response?.status
    if (status === 401) {
      localStorage.removeItem('token')
      localStorage.removeItem('user')
      router.push('/login')
      ElMessage.error('登录已失效，请重新登录')
    } else if (error.response?.data instanceof Blob) {
      // 二进制响应（文件下载）错误：blob 内为 JSON detail，由调用方读取提示
      return Promise.reject(error)
    } else {
      // nginx 超限返回 HTML 错误页（无 JSON detail），给出明确中文提示
      const msg =
        error.response?.data?.detail ||
        (status === 413 ? '文件大小超过上传限制' : error.message) ||
        '网络错误'
      ElMessage.error(typeof msg === 'string' ? msg : JSON.stringify(msg))
    }
    return Promise.reject(error)
  }
)

export default http
