<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { api } from '../api'
import { kinds } from '../shared'
import { useFavorites } from '../favorites'
import SaveQuestion from './SaveQuestion.vue'
const props = defineProps<{ sid: number; chapter: string }>()
const stars = useFavorites()
const questions = ref<any[]>()
const word = ref('')
onMounted(async () => {
  questions.value = await api('/subjects/' + props.sid + '/questions?view=test')
})
const tab = (q: any) =>
  ['short', 'essay', 'definition'].includes(q.kind) ? 'subjective' : 'objective'
const list = computed(() => {
  const map = new Map(questions.value?.map((q) => [q.id, q]))
  return stars.ids.value
    .map((id) => map.get(id))
    .filter(
      (q) =>
        q &&
        (!props.chapter || q.chapter_id === props.chapter) &&
        [q.question, ...(q.terms || []), ...q.options]
          .join(' ')
          .toLowerCase()
          .includes(word.value.trim().toLowerCase()),
    )
})
</script>
<template>
  <section class="paper stack">
    <small>// FAVORITES</small>
    <h2>我的收藏 · {{ list.length }}</h2>
    <input
      type="search"
      v-model="word"
      placeholder="搜索收藏题干或选项"
      aria-label="搜索收藏"
    />
    <p v-if="!questions || !stars.ready.value">正在读取收藏…</p>
    <p v-else-if="!list.length">
      {{
        word || chapter
          ? '当前筛选下没有收藏题目。'
          : '本课程暂无收藏。刷题时点击星标即可收藏。'
      }}
    </p>
    <div class="saved-row" v-for="q in list" :key="q.id">
      <RouterLink
        :to="{
          query: {
            tab: tab(q),
            q: q.id,
            chapter: chapter || undefined,
            saved: '1',
          },
        }"
      >
        <small>{{ kinds[q.kind] }}　/　{{ q.chapter_title }}</small>
        <strong>{{
          q.question.includes('$$') ? q.question.split('\n')[0] : q.question
        }}</strong>
      </RouterLink>
      <SaveQuestion :state="stars" :qid="q.id" />
    </div>
  </section>
</template>
<style scoped>
.saved-row {
  display: grid;
  grid-template-columns: minmax(0, 1fr) auto;
  align-items: center;
  gap: 12px;
  border-top: 1px solid var(--ef-rule);
  padding: 14px 0;
}
.saved-row strong {
  display: -webkit-box;
  -webkit-box-orient: vertical;
  -webkit-line-clamp: 2;
  overflow: hidden;
  overflow-wrap: anywhere;
}
.saved-row a {
  color: inherit;
  text-decoration: none;
}
.saved-row a:hover {
  text-decoration: underline;
}
</style>
