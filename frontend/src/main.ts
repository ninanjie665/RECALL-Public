import { createApp } from 'vue'
import { createPinia } from 'pinia'
import { createRouter, createWebHistory } from 'vue-router'
import App from './App.vue'
import { useStore, error, flash } from './api'
import './styles/endfield.css'
import './styles/main.css'
const app = createApp(App)
app.use(createPinia())
const store = useStore()
import './styles/work.css'
import './styles/workspace.css'
import './styles/instruments.css'
const routes = [
  { path: '/memories', component: () => import('./views/Memories.vue') },
  { path: '/admin', component: () => import('./views/Admin.vue') },
  {
    path: '/subject/:id',
    meta: { nav: 'review' },
    component: () => import('./views/Subject.vue'),
  },
  {
    path: '/exam/:id',
    meta: { nav: 'review' },
    component: () => import('./views/Exam.vue'),
  },
  { path: '/records', component: () => import('./views/Records.vue') },
  { path: '/login', component: () => import('./views/Login.vue') },
  { path: '/register', component: () => import('./views/Register.vue') },
  { path: '/', component: () => import('./views/Home.vue') },
  { path: '/:any(.*)*', redirect: '/' },
]
const router = createRouter({
  history: createWebHistory(),
  routes,
  scrollBehavior: () => ({ top: 0 }),
})
router.beforeEach((to) => {
  error.value = ''
  if (to.path === '/register') {
    if (!store.user) return true
    flash('已登录，请退出后再打开邀请链接。')
    return '/'
  }
  if (!store.user && to.path !== '/login') {
    if (to.path === '/') return '/login'
    return { path: '/login', query: { next: to.fullPath } }
  }
  if (store.user && to.path === '/login') return '/'
  if (to.path.startsWith('/admin') && store.user?.role !== 'admin') return '/'
})
app.config.errorHandler = (e: any) => {
  if (!e.isAxiosError) {
    error.value = '页面加载失败，请刷新重试。'
    console.error(e)
  }
}
store.init().then(() => app.use(router).mount('#app'))
