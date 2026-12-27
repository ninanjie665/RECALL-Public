import axios from 'axios'
import { defineStore } from 'pinia'
import { ref } from 'vue'
import { browserProof, syncClock } from './browserKey'
const http = axios.create({ baseURL: '/api', headers: { 'X-Recall': '1' } })
http.interceptors.request.use(async (config) => {
  const proof = await browserProof(
    config.method || 'get',
    config.url || '/',
    config.data,
  )
  if (proof) config.headers.set('X-Recall-Proof', proof)
  return config
})
http.interceptors.response.use(
  (response) => {
    syncClock(response.headers['x-recall-time'])
    return response
  },
  (err) => {
    syncClock(err.response?.headers['x-recall-time'])
    throw err
  },
)
export const error = ref('')
export const notice = ref('')
let timer: number
export function flash(s: string) {
  notice.value = s
  clearTimeout(timer)
  timer = window.setTimeout(() => (notice.value = ''), 2600)
}
export async function downloadOriginal(id: number, name: string) {
  try {
    const response = await http.get('/sources/' + id + '/file', {
      responseType: 'blob',
    })
    const link = document.createElement('a')
    link.href = URL.createObjectURL(response.data)
    link.download = name
    document.body.appendChild(link)
    link.click()
    link.remove()
    window.setTimeout(() => URL.revokeObjectURL(link.href), 60000)
  } catch (e: any) {
    if (e.response?.status === 401) location.assign('/login')
    else error.value = '原件下载失败，请刷新后重试。'
  }
}
export async function api(
  path: string,
  body?: unknown,
  method = body === undefined ? 'get' : 'post',
  timeout?: number,
) {
  try {
    return (await http.request({ url: path, data: body, method, timeout })).data
  } catch (e: any) {
    if (
      e.response?.status === 401 &&
      !['/me', '/login', '/register'].includes(path)
    )
      location.assign('/login')
    if (path != '/me')
      error.value =
        e.response?.data?.detail || '请求未完成，请检查连接或稍后重试。'
    throw e
  }
}
export const useStore = defineStore('app', () => {
  const user = ref<any>(),
    subjects = ref<any[]>([])
  async function load() {
    subjects.value = await api('/subjects')
  }
  async function init() {
    try {
      user.value = await api('/me')
      await load()
    } catch {}
  }
  return { user, subjects, init, load }
})
