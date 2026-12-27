<script setup lang="ts">
import { ref, onMounted } from 'vue'
import { useRoute } from 'vue-router'
import Courses from '../components/Courses.vue'
import { api, useStore } from '../api'
import Library from '../components/Library.vue'
import Review from '../components/Review.vue'
import Settings from '../components/Settings.vue'
import Devices from '../components/Devices.vue'
import Invitations from '../components/Invitations.vue'
const store = useStore(),
  route = useRoute(),
  sid = ref(Number(route.query.sid) || 1)
const tab = ref(
  ['devices', 'invitations', 'courses'].includes(String(route.query.tab))
    ? String(route.query.tab)
    : 'files',
)
const tabs: Record<string, string> = {
  courses: '课程管理',
  review: '知识维护',
  files: '上传与任务',
  bank: '题库',
  invitations: '邀请管理',
  accounts: '账号管理',
  devices: '设备审批',
  ai: 'AI 与用量',
}
const courses = ref<any[]>([]),
  ready = ref(false)
async function refresh(id?: number) {
  courses.value = await api('/admin/subjects')
  const next = id || sid.value
  sid.value =
    courses.value.find((s) => s.id === next)?.id || courses.value[0]?.id || 0
  if (!sid.value && ['files', 'review', 'bank'].includes(tab.value))
    tab.value = 'courses'
  await store.load()
  ready.value = true
}
function open(id: number, key: string) {
  sid.value = id
  tab.value = key
}
function selectTab(k: string) {
  tab.value = k
  if (k === 'courses') refresh()
}
onMounted(() => refresh())
</script>
<template>
  <div class="stack admin-desk" v-if="ready">
    <div class="row spread">
      <div>
        <small>// ADMINISTRATION</small>
        <h1>课程管理</h1>
      </div>
      <select
        v-if="
          !['courses', 'accounts', 'devices', 'invitations', 'ai'].includes(tab)
        "
        aria-label="管理科目"
        class="fit"
        v-model="sid"
      >
        <option v-for="s in courses" :value="s.id">
          {{ s.name }} / {{ s.english }}
        </option>
      </select>
    </div>
    <div class="row tools">
      <button
        class="ef-btn"
        v-for="(v, k) in tabs"
        :aria-pressed="tab === k"
        :disabled="!sid && ['review', 'files', 'bank'].includes(String(k))"
        @click="selectTab(String(k))"
      >
        {{ v }}
      </button>
    </div>
    <Courses
      v-if="tab === 'courses'"
      :courses="courses"
      @open="open"
      @refresh="refresh"
    />
    <Library v-else-if="tab === 'files'" :key="sid" :sid="sid" />
    <Review
      v-else-if="tab === 'review' || tab === 'bank'"
      :key="tab + sid"
      :sid="sid"
      :bank="tab === 'bank'"
    />
    <Devices v-else-if="tab === 'devices'" />
    <Invitations v-else-if="tab === 'invitations'" />
    <Settings
      v-else
      :key="tab"
      :ai="tab === 'ai'"
      @invite="tab = 'invitations'"
    />
  </div>
</template>
<style scoped>
.tools {
  background: var(--ef-ink);
  padding: 10px;
  gap: 6px;
}
.tools button {
  color: white;
  background: transparent;
}
.tools button:hover,
.tools button[aria-pressed='true'] {
  background: var(--ef-signal);
  color: var(--ef-ink);
}
@media (max-width: 650px) {
  .tools button {
    flex: 1 0 auto;
    font-size: 13px;
    padding-inline: 10px;
  }
}
</style>
