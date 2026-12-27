<script setup lang="ts">
import { useStore, api, notice, error } from './api'

import { ref, watch, onMounted, onBeforeUnmount } from 'vue'
import { useRoute } from 'vue-router'
import { LogOut, X, ChevronDown } from 'lucide-vue-next'
import Brand from './components/Brand.vue'
const store = useStore()
const menu = ref<HTMLDetailsElement>()
function close() {
  if (menu.value) menu.value.open = false
}
watch(useRoute(), close)
async function logout() {
  await api('/logout', {})
  location.assign('/login')
}
const viewport = window.visualViewport
function resize() {
  const height =
    viewport && viewport.scale === 1 ? viewport.height : innerHeight
  document.documentElement.classList.toggle(
    'keyboard',
    innerHeight - height > 110,
  )
  document.documentElement.style.setProperty('--vh', height + 'px')
  document.documentElement.style.setProperty(
    '--kb',
    Math.max(0, innerHeight - height - (viewport?.offsetTop ?? 0)) + 'px',
  )
}
onMounted(() => {
  resize()
  viewport?.addEventListener('resize', resize)
  viewport?.addEventListener('scroll', resize)
})
onBeforeUnmount(() => {
  viewport?.removeEventListener('resize', resize)
  viewport?.removeEventListener('scroll', resize)
})
</script>
<template>
  <header class="mast">
    <div class="wrap bar">
      <RouterLink to="/" aria-label="复习首页" class="brand"
        ><Brand />RE:CALL</RouterLink
      >
      <nav v-if="store.user">
        <RouterLink
          to="/"
          active-class="here"
          :class="{ here: $route.meta.nav === 'review' }"
          :aria-current="$route.meta.nav === 'review' ? 'location' : undefined"
          ><small>HOME</small>复习总览</RouterLink
        >
        <RouterLink to="/records" active-class="here"
          ><small>RECORDS</small>个人记录</RouterLink
        >
      </nav>
      <details
        v-if="store.user"
        class="account"
        ref="menu"
        @keydown.esc="close"
        @focusout="
          !($event.currentTarget as HTMLElement).contains(
            $event.relatedTarget as Node,
          ) && close()
        "
      >
        <summary class="row">
          <b>{{ store.user.nickname || store.user.username }}</b><ChevronDown
            :size="16"
          />
        </summary>
        <div class="paper account-options">
          <RouterLink
            v-if="store.user.role === 'admin'"
            class="ef-btn"
            to="/admin?tab=courses"
            @click="close"
            >课程管理</RouterLink
          >
          <button class="ef-btn" @click="logout">
            <LogOut :size="16" />退出登录
          </button>
        </div>
      </details>
      <div v-else class="row meta">
        考试复习系统 <i class="sep"></i> EXAM REVIEW
      </div>
    </div>
  </header>
  <main class="wrap ef-contours">
    <RouterView :key="$route.fullPath" />
  </main>
  <div v-if="error" class="msg ef-notice" role="alert" data-flag="!">
    {{ error }}
    <button aria-label="关闭" class="icon" @click="error = ''">
      <X :size="18" />
    </button>
  </div>
  <div v-else-if="notice" role="status" class="msg success">{{ notice }}</div>
</template>

<style scoped>
.account {
  position: relative;
}
.account summary {
  cursor: pointer;
  list-style: none;
  min-height: 44px;
  gap: 6px;
}
.account-options {
  position: absolute;
  right: 0;
  top: 100%;
  z-index: 30;
  min-width: 166px;
  display: grid;
  gap: 8px;
  padding: 12px;
  background: var(--ef-panel);
  border: 1px solid var(--ef-rule);
}
</style>
