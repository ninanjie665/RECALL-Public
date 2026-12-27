<script setup lang="ts">
import { ref, onMounted, computed } from 'vue'
import { api, flash, useStore } from '../api'
import { date } from '../shared'
const store = useStore(),
  rows = ref<any[]>([]),
  sid = ref(0),
  word = ref(''),
  busy = ref(false)
const visible = computed(() =>
  rows.value.filter(
    (m) =>
      (!sid.value || sid.value === m.subject_id) &&
      [m.title, m.content, m.question, m.category]
        .join(' ')
        .toLowerCase()
        .includes(word.value.toLowerCase()),
  ),
)
async function load() {
  rows.value = await api('/memories')
}
onMounted(load)
async function save(m: any) {
  await api('/memories/' + m.id, { content: m.content, shared: false }, 'put')
  flash('记忆已更新')
  await load()
}
async function remove(m: any) {
  if (!confirm('删除这条记忆？')) return
  await api('/memories/' + m.id, undefined, 'delete')
  await load()
}
async function generate(m: any) {
  busy.value = true
  try {
    const action =
      (
        {
          简化: 'simplify',
          解释概念: 'explain',
          核心记忆点: 'memory',
          必背关键词: 'keywords',
          答题提纲: 'outline',
          分析逻辑: 'logic',
          辨析概念: 'compare',
          记忆口诀: 'mnemonic',
        } as Record<string, string>
      )[m.category] || 'memory'
    const r = await api('/assistant', {
      point_id: m.point_id,
      question_id: m.question_id,
      action,
    })
    m.content = [r.answer, ...r.core, ...r.auxiliary].join('\n')
    flash('已生成新稿，保存后才会替换原内容')
  } finally {
    busy.value = false
  }
}
</script>
<template>
  <div class="stack">
    <div class="row spread">
      <div>
        <small>// SAVED MEMORIES</small>
        <h1>个人记忆库</h1>
      </div>
      <RouterLink class="ef-btn" to="/records">个人记录</RouterLink>
    </div>
    <div class="row">
      <select aria-label="选择科目" class="fit" v-model="sid">
        <option :value="0">全部科目</option>
        <option v-for="s in store.subjects" :value="s.id">
          {{ s.name }}
        </option></select
      ><input
        class="grow"
        type="search"
        v-model.trim="word"
        placeholder="搜索记忆点、题目或个人注解"
      />
    </div>
    <p v-if="!visible.length" class="paper">
      暂无匹配内容。打开知识点或主观题，在助手中选择「保存记忆」。
    </p>
    <section class="paper stack" v-for="m in visible" :key="m.id">
      <div class="row spread">
        <small>{{ m.chapter }} / {{ m.category }} / {{ date(m.updated) }}</small
        ><span class="ef-state">仅自己可见</span>
      </div>
      <h2>{{ m.question || m.title }}</h2>
      <textarea
        v-if="m.own"
        rows="6"
        v-model="m.content"
        aria-label="记忆内容"
      />
      <p class="prose" v-else>{{ m.content }}</p>
      <div class="row">
        <template v-if="m.own"
          ><button
            class="ef-btn go"
            :disabled="!m.content.trim()"
            @click="save(m)"
          >
            保存修改</button
          ><button class="ef-btn" :disabled="busy" @click="generate(m)">
            重新生成</button
          ><button class="ef-btn" @click="remove(m)">删除</button></template
        ><RouterLink
          :to="
            '/subject/' +
            m.subject_id +
            '?tab=' +
            (m.question_id
              ? 'subjective&q=' + m.question_id
              : 'points&point=' + m.point_id)
          "
          class="ef-btn"
          >回到原文</RouterLink
        >
      </div>
    </section>
  </div>
</template>
