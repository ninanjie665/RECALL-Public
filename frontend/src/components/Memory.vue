<script setup lang="ts">
import { defineAsyncComponent as lazyFormula } from 'vue'
const RichText = lazyFormula(() => import('../components/RichText.vue'))
import SaveQuestion from './SaveQuestion.vue'
import { useFavorites } from '../favorites'
const stars = useFavorites()
import { ref, computed, onMounted, watch } from 'vue'
import { useRoute } from 'vue-router'
import { api, flash } from '../api'
import QuestionInput from './QuestionInput.vue'
import Feedback from './Feedback.vue'
import { kinds, origins } from '../shared'
const props = defineProps<{
  sid: number
  chapter: string
  points: any[]
  records: any
}>()
const route = useRoute(),
  questions = ref<any[]>([]),
  mode = ref('理解'),
  id = ref(Number(route.query.q) || 0),
  revealed = ref(false),
  busy = ref(false),
  value = ref(''),
  answer = ref<any>(),
  gaps = ref<string[]>([])
const group = ref('short')
const list = computed(() =>
  questions.value.filter(
    (q) =>
      (!props.chapter || q.chapter_id === props.chapter) &&
      (!group.value || q.kind === group.value),
  ),
)
const q = computed(
  () => list.value.find((q) => q.id === id.value) || list.value[0],
)
const p = computed(() => props.points.find((p) => p.id === q.value?.point_id))
const card = computed(() =>
  props.records.cards.find((x: any) => x.question_id === q.value?.id),
)
const split = computed(() => {
  if (!q.value) return []
  const words = q.value.essential_keywords as string[]
  const text =
    mode.value === '填空'
      ? p.value.original_definition
      : q.value.standard_answer
  const hits = words
    .flatMap((w) => {
      const pos = text.toLowerCase().indexOf(w.toLowerCase())
      return pos < 0 ? [] : [{ pos, w }]
    })
    .sort((a, b) => a.pos - b.pos)
  let end = 0,
    parts: string[] = []
  hits.forEach(({ pos, w }) => {
    if (pos < end) return
    parts.push(text.slice(end, pos), text.slice(pos, pos + w.length))
    end = pos + w.length
  })
  if (!end) {
    const match = text.match(/[A-Za-z]{5,}|[\u3400-\u9fff]{2,5}/)
    if (match)
      return [
        text.slice(0, match.index),
        match[0],
        text.slice((match.index || 0) + match[0].length),
      ]
    return ['', text, '']
  }
  return [...parts, text.slice(end)]
})
function priority(q: any) {
  let prog = props.records.progress.find((x: any) => x.point_id === q.point_id)
  let card = props.records.cards.find((x: any) => x.question_id === q.id)
  return (
    (card && !card.known ? 10 : 0) +
    (prog?.ready ? 5 : !prog ? 3 : 0) +
    (prog ? 1 - prog.correct / prog.attempts : 0)
  )
}
onMounted(async () => {
  questions.value = await api('/subjects/' + props.sid + '/questions')
  const found =
    questions.value.find((q) => q.id === id.value) ||
    questions.value.find((q) => q.point_id === Number(route.query.point))
  if (found) {
    id.value = found.id
    group.value = found.kind
  } else if (!list.value.length) group.value = ''
  if (found && route.query.q) mode.value = '复习'
})
watch([mode, q], () => {
  value.value = ''
  revealed.value = false
  answer.value = null
  gaps.value = []
  if (mode.value === '复习')
    questions.value.sort((a, b) => priority(b) - priority(a))
})
function selectMode(m: string) {
  mode.value = m
  if (m === '复习')
    id.value = [...list.value].sort((a, b) => priority(b) - priority(a))[0]?.id
}
function next() {
  const i = list.value.indexOf(q.value)
  id.value = list.value[(i + 1) % list.value.length]?.id
  revealed.value = false
  value.value = ''
  gaps.value = []
  answer.value = null
}
async function mark(known: boolean) {
  await api('/cards/' + q.value.id, { known })
  flash(known ? '已记录掌握情况' : '已加入重点复习')
  next()
}
async function grade() {
  busy.value = true
  try {
    const e = await api('/exams', {
      subject_id: props.sid,
      mode: 'memory',
      question_id: q.value.id,
      count: 1,
    })
    const a = (await api('/exams/' + e.id)).answers[0]
    answer.value = (
      await api('/exams/' + e.id + '/submit', [
        { id: a.id, value: value.value },
      ])
    ).answers[0]
    revealed.value = true
  } finally {
    busy.value = false
  }
}
</script>
<template>
  <div class="paper stack article">
    <div class="row spread">
      <div>
        <small>// ACTIVE RECALL</small>
        <h2>简答与记忆</h2>
      </div>
      <select v-model="group" aria-label="训练题型" class="fit">
        <option value="">全部题型</option>
        <option v-for="(v, k) in kinds" :value="k">{{ v }}</option>
      </select>
    </div>
    <div class="row memory-modes">
      <button
        v-for="m in ['理解', '关键词', '填空', '提纲', '默写', '复习']"
        :aria-pressed="mode === m"
        class="ef-chip"
        @click="selectMode(m)"
      >
        {{ m }}
      </button>
    </div>
    <template v-if="q">
      <select
        :value="q.id"
        @change="id = Number(($event.target as HTMLSelectElement).value)"
        aria-label="选择题目"
      >
        <option v-for="(t, i) in list" :value="t.id">
          {{ i + 1 }} /
          {{ points.find((p) => p.id === t.point_id)?.chapter_id }} /
          {{ t.question.slice(0, 50) }}
        </option>
      </select>
      <div class="section">
        <small
          >{{ kinds[q.kind] }} / {{ origins[q.origin] }} /
          {{ list.indexOf(q) + 1 }} OF {{ list.length }}</small
        >
        <SaveQuestion :state="stars" :qid="q.id" />
        <RichText v-if="q.question.includes('$$')" :text="q.question" />
        <h2 v-else>{{ q.question }}</h2>
      </div>
      <div v-if="mode === '理解'">
        <p>{{ p.original_definition }}</p>
        <details>
          <summary>中文解释</summary>
          {{ q.chinese_help || p.simplified_explanation }}
        </details>
      </div>
      <div v-if="mode === '提纲'">
        <p v-for="(t, i) in q.answer_structure">
          {{ Number(i) + 1 }} / {{ t }}
        </p>
      </div>
      <div v-if="['关键词', '填空'].includes(mode)" class="cloze">
        <template v-for="(s, i) in split"
          ><span v-if="i % 2 === 0">{{ s }}</span
          ><template v-else
            ><input
              v-model="gaps[i]"
              :aria-label="'空格 ' + (i + 1) / 2"
              placeholder="…"
            /><mark v-if="revealed">{{
              gaps[i]?.trim().toLowerCase() === s.toLowerCase() ? '✓' : s
            }}</mark></template
          ></template
        >
      </div>
      <p v-if="mode === '复习' && card?.missing?.length">
        上次遗漏 / {{ card.missing.join(' / ') }}
      </p>
      <template v-if="!['关键词', '填空'].includes(mode)">
        <QuestionInput
          v-model="value"
          :question="q"
          :disabled="busy"
          :show-result="revealed"
        />
      </template>
      <div class="row">
        <button class="ef-btn go" @click="revealed = !revealed">
          {{ revealed ? '收起答案' : '翻看答案' }}</button><button
          v-if="!['关键词', '填空'].includes(mode)"
          class="ef-btn"
          @click="grade"
          :disabled="!value.trim() || busy"
        >
          {{ busy ? '批改中…' : '提交批改' }}</button
        ><button class="ef-btn" @click="next">下一题</button>
      </div>
      <div v-if="revealed" class="stack">
        <Feedback v-if="answer" :a="answer" />
        <div v-else>
          <h3>参考答案</h3>
          <RichText
            v-if="q.standard_answer?.includes('$$')"
            :text="q.standard_answer"
          />
          <p v-else>{{ q.standard_answer || '暂无参考答案' }}</p>
        </div>
        <div
          v-for="[k, label] in [
            ['essential_keywords', '必备关键词'],
            ['memory_points', '分点记忆'],
            ['answer_structure', '答案结构'],
            ['common_mistakes', '易错与遗漏'],
          ]"
        >
          <template v-if="q[k].length"
            ><h3>{{ label }}</h3>
            <p v-for="s in q[k]">{{ s }}</p></template
          >
        </div>
        <details>
          <summary>联想方法与中文解释</summary>
          {{ p.memory_method }} / {{ p.simplified_explanation }}
        </details>
        <p class="muted">{{ q.source_reference }}</p>
        <div class="row">
          <button class="ef-btn" @click="mark(false)">还需复习</button
          ><button class="ef-btn go" @click="mark(true)">已掌握</button>
        </div>
      </div>
    </template>
    <p v-else class="ef-empty">该题型还没有发布内容，请切换题型。</p>
  </div>
</template>
<style scoped>
.cloze {
  line-height: 3;
}
.cloze input:not([type]) {
  display: inline-block;
  width: 140px;
  min-height: 36px;
  padding: 3px 8px;
  margin: 0 5px;
}
mark {
  background: var(--ef-signal);
}
@media (max-width: 620px) {
  .memory-modes {
    display: grid;
    grid-template-columns: repeat(3, 1fr);
  }
  .memory-modes button {
    justify-content: center;
  }
}
</style>
