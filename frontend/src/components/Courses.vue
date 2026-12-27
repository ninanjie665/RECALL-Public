<script setup lang="ts">
import { ref, onMounted } from 'vue'
import { api, flash } from '../api'
import { langs } from '../shared'
import Cartridge from './Cartridge.vue'
const props = defineProps<{ courses: any[] }>()
const emit = defineEmits<{
  (e: 'refresh', sid?: number): void
  (e: 'open', sid: number, tab: string): void
}>()
const users = ref<any[]>([]),
  form = ref<any>(),
  saving = ref(false)
const icons = [
  '通用',
  '网络拓扑',
  '数据库',
  '芯片',
  '代码',
  '数学',
  '文档',
  '机械工程',
]
onMounted(async () => {
  users.value = (await api('/admin/users')).filter(
    (u: any) => u.role !== 'admin',
  )
})
function edit(s?: any) {
  form.value = s
    ? { ...s, user_ids: [...s.user_ids] }
    : {
        name: '',
        english: '',
        language: 'zh',
        icon: 1,
        restricted: false,
        user_ids: [],
      }
  window.scrollTo(0, 0)
}
async function save() {
  if (saving.value) return
  const { id, name, english, language, icon, restricted, user_ids } = form.value
  saving.value = true
  try {
    const saved = await api(
      '/admin/subjects' + (id ? '/' + id : ''),
      { name, english, language, icon, restricted, user_ids },
      id ? 'put' : 'post',
    )
    form.value = null
    emit('refresh', saved.id)
    flash(id ? '课程已更新' : '课程已创建，可在个人首页添加')
  } finally {
    saving.value = false
  }
}
async function remove(s: any) {
  if (
    !confirm(
      '删除课程「' +
        s.name +
        '」？所有用户将无法访问，资料和学习记录将归档保留。',
    )
  )
    return
  await api('/admin/subjects/' + s.id, undefined, 'delete')
  emit('refresh')
  flash('课程已归档')
}
</script>
<template>
  <form v-if="form" class="stack paper" @submit.prevent="save">
    <div class="row spread">
      <h2>{{ form.id ? '编辑课程' : '创建课程' }}</h2>
      <button type="button" class="ef-btn" @click="form = null">取消</button>
    </div>
    <div class="fields">
      <label
        >课程名称<input required maxlength="80" v-model.trim="form.name"
      /></label>
      <label
        >课程简称<input required maxlength="100" v-model.trim="form.english"
      /></label>
      <label
        >考试语言<select v-model="form.language">
          <option v-for="(v, k) in langs" :value="k">{{ v }}</option>
        </select></label
      >
      <label
        >访问权限<select v-model="form.restricted">
          <option :value="false">所有注册用户</option>
          <option :value="true">仅指定用户</option>
        </select></label
      >
    </div>
    <div v-if="form.restricted">
      <p class="muted">管理员始终可访问。未勾选用户时，仅管理员可见。</p>
      <div class="row">
        <label v-for="u in users" :key="u.id" class="row"
          ><input type="checkbox" :value="u.id" v-model="form.user_ids" />{{
            u.nickname || u.username
          }}
          ({{ u.username }})</label
        >
      </div>
    </div>
    <div>
      <h3>课程图案</h3>
      <div class="panels">
        <button
          v-for="(name, i) in icons"
          :key="name"
          type="button"
          :aria-pressed="form.icon === i + 1"
          class="line"
          @click="form.icon = i + 1"
        >
          <Cartridge :variant="i + 1" />{{ name }}
        </button>
      </div>
    </div>
    <button class="ef-btn go fit" :disabled="saving">保存课程</button>
  </form>
  <template v-else>
    <div class="row spread">
      <h2>平台课程 · {{ props.courses.length }}</h2>
      <button class="ef-btn go" @click="edit()">创建课程</button>
    </div>
    <section class="paper row course-row" v-for="s in courses" :key="s.id">
      <Cartridge :variant="s.icon" />
      <div class="grow">
        <small
          >NO.{{ String(s.id).padStart(2, '0') }}　/　{{ s.english }}　/　{{
            langs[s.language as keyof typeof langs]
          }}</small
        >
        <h3>{{ s.name }}</h3>
        <p class="muted">
          {{
            s.restricted
              ? '指定用户 ' + s.user_ids.length + ' 人'
              : '所有注册用户'
          }}
          · 资料 {{ s.files }} 份 · 已译题目 {{ s.translated }} 道 · 章节译文
          {{ s.lines }} 条
        </p>
      </div>
      <div class="row">
        <button class="ef-btn" @click="edit(s)">编辑</button
        ><button class="ef-btn" @click="emit('open', s.id, 'files')">
          资料与任务</button
        ><button class="ef-btn" @click="emit('open', s.id, 'review')">
          知识点</button
        ><button class="ef-btn" @click="emit('open', s.id, 'bank')">
          管理题目</button
        ><button class="ef-btn" @click="remove(s)">删除</button>
      </div>
    </section>
  </template>
</template>
<style scoped>
.panels {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(min(128px, 100%), 1fr));
  gap: 8px;
  margin-top: 12px;
}
.panels button {
  display: grid;
  text-align: center;
  justify-items: center;
  padding: 6px;
}
.panels button[aria-pressed='true'] {
  outline: 2px solid var(--ef-ink);
  background: var(--ef-signal);
}
.device {
  width: 104px;
  max-width: 100%;
}
.grow {
  min-width: 0;
  overflow-wrap: anywhere;
}
</style>
