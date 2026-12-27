<script setup lang="ts">
import { defineAsyncComponent as lazyFormula } from 'vue'
const RichText = lazyFormula(() => import('../components/RichText.vue'))
import SaveQuestion from '../components/SaveQuestion.vue'
import { useFavorites } from '../favorites'
import SegmentMeter from '../components/SegmentMeter.vue'
import { ref, computed, nextTick, onMounted, onBeforeUnmount } from 'vue'
import { onBeforeRouteLeave, useRoute } from 'vue-router'
import { api, flash } from '../api'
import { kinds, origins, modes, status } from '../shared'
import MatchingBoard from '../components/MatchingBoard.vue'
import PairResult from '../components/PairResult.vue'
import InlineBlank from '../components/InlineBlank.vue'
import QuestionInput from '../components/QuestionInput.vue'
import Feedback from '../components/Feedback.vue'
const stars = useFavorites()
const id = Number(useRoute().params.id),
  exam = ref<any>(),
  index = ref(0),
  busy = ref(false),
  saveState = ref(''),
  left = ref(0)
const path = '/exams/' + id,
  a = computed(() => exam.value?.answers[index.value])
const inline = computed(
  () =>
    a.value?.kind === 'blank' && a.value.question.split(/_{2,}/).length === 2,
)
let clock = 0,
  delay = 0,
  offset = 0
let queue = Promise.resolve()
const complete = (b: any) => !!b.value && (!b.terms || !b.value.includes('-'))
const showCard = ref(false)
const fixed = computed(
  () =>
    !exam.value.submitted &&
    (exam.value.mode === 'exam' ||
      !['short', 'essay', 'definition'].includes(a.value.kind)),
)
const article = ref<HTMLElement>()
const card = ref<HTMLElement>()
const states = {
  right: ['✓', '正确'],
  wrong: ['×', '错误'],
  partial: ['◐', '部分得分'],
  blank: ['—', '未作答'],
  pending: ['…', '待评分'],
  excluded: ['免', '不计分'],
}
function verdict(b: any): keyof typeof states {
  if (b.grade?.method === 'unanswered') return 'excluded'
  if (!b.value?.trim() || (b.terms && /^-+$/.test(b.value))) return 'blank'
  const score = b.grade?.score
  if (score == null) return 'pending'
  return score === 10 ? 'right' : score > 0 ? 'partial' : 'wrong'
}
const totals = computed(() => {
  const counts = {
    right: 0,
    wrong: 0,
    partial: 0,
    blank: 0,
    pending: 0,
    excluded: 0,
  }
  if (exam.value?.submitted) {
    for (const b of exam.value.answers) counts[verdict(b)]++
  }
  return counts
})
const draft = (a: any) => ({ id: a.id, value: a.value, marked: a.marked })
let dirty = false
let latest = 0
function save() {
  clearTimeout(delay)
  dirty = false
  const answer = draft(a.value)
  const current = ++latest
  saveState.value = '保存中…'
  queue = queue.then(async () => {
    try {
      await api(path, answer, 'put')
      if (current === latest) saveState.value = '已保存'
    } catch {
      if (current === latest) saveState.value = '未保存，请检查答案'
    }
  })
}
function flag() {
  a.value.marked = !a.value.marked
  save()
}
function input() {
  clearTimeout(delay)
  dirty = true
  latest++
  saveState.value = '待保存'
  delay = window.setTimeout(save, 350)
}
function jump(n: number) {
  if (!exam.value.submitted && dirty) save()
  index.value = n
  showCard.value = false
  nextTick(() => {
    if (exam.value.submitted) article.value?.scrollIntoView()
    else {
      article.value?.scrollTo(0, 0)
      if (!fixed.value) window.scrollTo(0, 0)
      const button = card.value?.querySelector<HTMLElement>('.chosen')
      if (button && card.value && button.offsetHeight)
        button.scrollIntoView({ block: 'nearest' })
    }
  })
}
onBeforeRouteLeave(async () => {
  if (!exam.value || exam.value.submitted) return true
  if (busy.value) return false
  if (dirty) save()
  await queue
  return (
    !saveState.value.startsWith('未保存') ||
    confirm('还有未保存的答案，确认离开吗？')
  )
})
async function submit(force = false) {
  if (
    busy.value ||
    (!force &&
      !exam.value.submitted &&
      !confirm('确认交卷？提交后无法修改答案。'))
  )
    return
  busy.value = true
  clearTimeout(delay)
  dirty = false
  try {
    await queue
    exam.value = await api(
      path + '/submit',
      exam.value.submitted ? [] : exam.value.answers.map(draft),
    )
    clearInterval(clock)
    showCard.value = false
    index.value = 0
    saveState.value = ''
    await nextTick()
    card.value?.scrollTo(0, 0)
    window.scrollTo(0, 0)
    flash('评分结果已保存')
  } finally {
    busy.value = false
  }
}
function tick() {
  left.value = Math.max(
    0,
    Math.ceil((Date.parse(exam.value.deadline) - Date.now() - offset) / 1000),
  )
  if (!left.value && !busy.value) {
    clearInterval(clock)
    submit(true)
  }
}
onMounted(async () => {
  exam.value = await api(path)
  offset = Date.parse(exam.value.server_time) - Date.now()
  if (!exam.value.submitted && exam.value.deadline) {
    clock = window.setInterval(tick, 1000)
    tick()
  }
})
onBeforeUnmount(() => {
  clearInterval(clock)
  clearTimeout(delay)
})
</script>
<template>
  <div
    v-if="exam"
    class="stack exam-page"
    :class="{ workbench: fixed, reviewing: exam.submitted }"
    @keydown.esc="showCard = false"
  >
    <div class="row spread">
      <div>
        <small
          >// {{ exam.submitted ? 'RESULTS' : 'TEST' }} / NO.{{ id }}</small
        >
        <h1>{{ exam.submitted ? '考试与练习结果' : modes[exam.mode] }}</h1>
      </div>
      <span v-if="!exam.submitted" class="exam-count"
        >已答 {{ exam.answers.filter(complete).length }} /
        {{ exam.answers.length }}
        <SegmentMeter
          label="已答题数"
          :value="exam.answers.filter(complete).length"
          :total="exam.answers.length"
      /></span>
      <strong v-if="exam.submitted" class="score">{{
        totals.excluded === exam.answers.length ? '不计分' : status(exam)
      }}</strong>
      <strong
        v-else-if="exam.deadline"
        class="score clock-digits"
        :class="{ urgent: left <= 60 }"
        >{{ Math.floor(left / 60) }}∶{{
          String(left % 60).padStart(2, '0')
        }}</strong
      >
    </div>
    <div class="columns">
      <div class="question-pane">
        <section ref="article" class="paper stack article">
          <div class="row spread">
            <small class="exam-position"
              ><b>NO.{{ String(index + 1).padStart(3, '0') }}</b> /
              {{ exam.answers.length }}　{{ kinds[a.kind]
              }}<template v-if="origins[a.origin]"
                >　/　{{ origins[a.origin] }}</template
              ></small
            ><SaveQuestion
              :state="stars"
              :qid="a.match_ids?.[0] ?? a.question_id"
            /><span v-if="!exam.submitted" class="muted">{{ saveState }}</span>
            <strong v-else class="verdict" :class="verdict(a)">{{
              states[verdict(a)].join(' ')
            }}</strong>
          </div>
          <InlineBlank
            v-if="inline"
            :key="a.id"
            :stem="a.question"
            :language="a.language"
            v-model="a.value"
            :disabled="busy || !!exam.submitted"
            @update:model-value="input"
            @submit="save"
          />
          <RichText
            v-else-if="a.question?.includes('$$')"
            :key="a.id"
            :text="a.question"
          />
          <h2 v-else :key="a.id" class="stem">{{ a.question }}</h2>
          <template v-if="!exam.submitted">
            <MatchingBoard
              v-if="a.terms"
              :question="a"
              :key="'matching' + a.id"
              v-model="a.value"
              :disabled="busy"
              @update:model-value="input"
            />
            <QuestionInput
              v-else-if="!inline"
              :question="a"
              :key="a.id"
              v-model="a.value"
              :disabled="busy"
              @update:model-value="input"
              @select="save"
            />
            <button
              class="ef-btn fit"
              :aria-pressed="a.marked"
              @click="flag()"
              :disabled="busy"
            >
              {{ a.marked ? '取消标记' : '标记待检查' }}
            </button>
          </template>
          <template v-else-if="a.terms">
            <PairResult :a="a" bilingual />
            <p class="muted">{{ a.source_reference }}</p>
          </template>
          <template v-else
            ><div>
              <h3>你的答案</h3>
              <p>{{ a.value || '未作答' }}</p>
            </div>
            <Feedback :a="a"
          /></template>
        </section>
        <div class="row spread nav-buttons">
          <button
            class="ef-btn"
            @click="jump(index - 1)"
            :disabled="!index || busy"
          >
            上一题</button
          ><button
            v-if="exam.submitted"
            class="ef-btn"
            @click="card?.scrollIntoView()"
          >
            答题卡</button
          ><button
            v-else
            class="ef-btn exam-toggle"
            @click="showCard = !showCard"
          >
            题卡</button
          ><button
            class="ef-btn go"
            @click="jump(index + 1)"
            :disabled="index === exam.answers.length - 1 || busy"
          >
            下一题
          </button>
          <button
            v-if="!exam.submitted"
            :disabled="busy"
            class="ef-btn submit-exam"
            @click="submit(false)"
          >
            {{ busy ? '正在评分…' : '提交试卷' }}
          </button>
        </div>
      </div>
      <aside
        ref="card"
        class="paper stack"
        :class="{ results: exam.submitted, opened: showCard }"
      >
        <div>
          <small class="index-title"
            >QUESTIONS <b>{{ exam.answers.length }}</b></small
          >
          <div class="row spread">
            <h2>答题卡</h2>
            <button
              v-if="!exam.submitted"
              class="ef-btn exam-toggle"
              @click="showCard = false"
            >
              收起
            </button>
          </div>
        </div>
        <div class="question-grid" :class="{ 'grid-results': exam.submitted }">
          <button
            v-for="(b, i) in exam.answers"
            :key="b.id"
            :disabled="busy"
            :class="
              exam.submitted
                ? verdict(b)
                : { num: true, go: complete(b), chosen: Number(i) === index }
            "
            :aria-current="Number(i) === index"
            :aria-label="
              '第' +
              (Number(i) + 1) +
              '题，' +
              (exam.submitted
                ? states[verdict(b)][1]
                : complete(b)
                  ? '已答'
                  : '未答') +
              (b.marked ? '，已标记' : '')
            "
            :title="exam.submitted ? states[verdict(b)][1] : undefined"
            @click="jump(Number(i))"
          >
            {{ Number(i) + 1
            }}{{
              !exam.submitted && b.terms && b.value && !complete(b) ? '…' : ''
            }}{{ b.marked ? '*' : '' }}
          </button>
        </div>
        <div v-if="exam.submitted" class="legend" aria-live="polite">
          <template v-for="(state, code) in states" :key="code">
            <span v-if="totals[code]" class="verdict" :class="code"
              >{{ state[1] }} {{ totals[code] }}</span
            >
          </template>
        </div>
        <p v-else class="muted">
          已答 {{ exam.answers.filter(complete).length }} /
          {{ exam.answers.length }}　* 待检查
        </p>

        <button
          v-if="exam.submitted && totals.pending"
          :disabled="busy"
          class="ef-btn go"
          @click="submit(false)"
        >
          {{ busy ? '正在评分…' : '重试未评分题目' }}
        </button>
        <RouterLink class="ef-btn" to="/records">{{
          exam.submitted ? '返回记录' : '保存进度并离开'
        }}</RouterLink>
      </aside>
    </div>
  </div>
  <p v-else>正在读取答题进度…</p>
</template>
<style scoped>
.article,
aside {
  scroll-margin-top: 92px;
}
.legend {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
}
.verdict {
  padding: 4px 8px;
  font-size: 15px;
  font-weight: 700;
}
.right {
  color: #206537;
  background: #e4f3e7;
}
.wrong {
  color: #a0311d;
  background: #ffe8e1;
}
.partial {
  color: #805000;
  background: #fff1c8;
}
.blank {
  color: #494e49;
  background: #e8eae6;
}
.pending {
  color: #245386;
  background: #e5f0ff;
}
.excluded {
  color: #585556;
  background: #f4f3ef;
}
@media (max-width: 800px) {
  .results {
    grid-row: 1;
  }
}
.ef-btn[aria-pressed='true'] {
  background: var(--ef-signal);
  color: var(--ef-ink);
}

.exam-page .question-pane {
  min-width: 0;
}
.exam-page .nav-buttons {
  background: var(--ef-panel);
  padding: 14px;
}
.exam-page .exam-toggle {
  display: none;
}
.exam-page:not(.reviewing) h1 {
  font-size: 23px;
}
.exam-page.workbench {
  flex: 1;
  min-height: 0;
  gap: 8px;
  grid-template-rows: auto minmax(0, 1fr);
}
.exam-page.workbench > .row {
  padding-block: 6px;
}
.exam-page.workbench small {
  margin: 0;
}
.exam-page.workbench .columns {
  min-height: 0;
  align-items: stretch;
  grid-template-rows: minmax(0, 1fr);
}
.exam-page aside {
  padding: 18px;
}
.exam-page aside:not(.results) {
  overflow: auto;
  max-height: calc(100dvh - 90px);
  position: sticky;
  top: 70px;
  align-self: start;
}
.exam-page.workbench aside {
  position: static;
  height: 100%;
  max-height: 100%;
}
.exam-page .submit-exam {
  background: var(--ef-ink);
  color: white;
  margin-left: auto;
}
.exam-page:not(.reviewing) .nav-buttons {
  justify-content: start;
}
.exam-page:not(.reviewing) .score {
  font-size: 24px;
}
@media (max-width: 800px) {
  .exam-page .exam-toggle {
    display: flex;
  }
  .exam-page .columns {
    position: relative;
  }
  .exam-page:not(.reviewing) aside:not(.opened) {
    display: none;
  }
  .exam-page:not(.reviewing) aside.opened {
    display: grid;
    position: fixed;
    inset: 15dvh 0 0;
    z-index: 60;
    max-height: 85dvh;
    height: auto;
    border-top: 3px solid;
    box-shadow: 0 -10px 60px #16161644;
    padding-bottom: calc(20px + env(safe-area-inset-bottom));
  }
  .exam-page:not(.reviewing) > .row {
    font-size: 14px;
    gap: 4px;
  }
  .exam-page:not(.reviewing) > .row small {
    display: none;
  }
  .exam-page:not(.reviewing) h1 {
    font-size: 18px;
  }
  .exam-page .nav-buttons {
    gap: 4px;
    padding-inline: 4px;
    justify-content: space-between;
  }
  .ef .exam-page .nav-buttons button {
    font-size: 14px;
    padding: 8px 6px;
    min-height: 44px;
  }
}
</style>
