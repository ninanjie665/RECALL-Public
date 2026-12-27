<script setup lang="ts">
import { defineAsyncComponent as lazyFormula } from 'vue'
const RichText = lazyFormula(() => import('../components/RichText.vue'))
import SaveQuestion from '../components/SaveQuestion.vue'
import { useFavorites } from '../favorites'
import SegmentMeter from './SegmentMeter.vue'
import { computed, onMounted, ref, watch, nextTick, toRef } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ChevronLeft, ChevronRight, Shuffle } from 'lucide-vue-next'
import AssistantPanel from './AssistantPanel.vue'
import MatchingBoard from './MatchingBoard.vue'
import PairResult from './PairResult.vue'
import InlineBlank from './InlineBlank.vue'
import QuestionInput from './QuestionInput.vue'
import Feedback from './Feedback.vue'
import { api, error } from '../api'
import { useSession } from '../session'
import { kinds } from '../shared'
const props = defineProps<{
  points: any[]
  sid: number
  records: any
  tab: string
  chapter: string
}>()
const route = useRoute(),
  router = useRouter()
const stars = useFavorites()
const mistakes = props.tab === 'mistakes'
const history = ref(new Set<number>())
const objective = computed<boolean>(() =>
  mistakes ? !isSubjective(current.value || {}) : props.tab === 'objective',
)
const qs = ref<any[]>([]),
  busy = ref(false),
  loaded = ref(false),
  word = ref(''),
  kind = ref(''),
  progress = ref(route.query.saved === '1' ? 'favorites' : ''),
  shuffle = ref(false)
const sessionDesk = useSession().desk(props.sid, props.tab)
const pos = ref(0),
  answers = toRef(sessionDesk, 'answers'),
  feedback = toRef(sessionDesk, 'feedback'),
  source = ref<any>()
const results = ref<Record<number, number | null>>({
  ...props.records.results,
})
const filterSnapshot = ref({ ...results.value })
const test = toRef(sessionDesk, 'test'),
  bilingual = ref(false)
const translations = ref<Record<string, any>>({})
const attempted = computed(() => feedback.value[current.value?.id])
const visible = computed(() => !test.value || !!attempted.value)
const hasAnswer = computed(
  () => !!attempted.value || (!test.value && !objective.value),
)
const entry = computed(() => attempted.value || current.value)
const transKey = computed(
  () => current.value?.id + '-' + (attempted.value?.id || 0),
)
const compactTouch = () =>
  window.matchMedia('(max-width: 760px), (pointer: coarse)').matches
const pressing = ref(false)
const frozenTranslation = ref<any>()
function holdTranslation(active: boolean) {
  if (active) frozenTranslation.value = translation.value
  pressing.value = active
  if (!active) frozenTranslation.value = undefined
}
const translation = computed(() =>
  pressing.value
    ? frozenTranslation.value
    : entry.value?.match_zh || translations.value[transKey.value],
)
// Keep already-visible text in place while the post-answer explanation loads.
const displayedTranslation = computed(() =>
  translation.value?.question
    ? translation.value
    : (attempted.value && translations.value[current.value.id + '-0']) ||
      translation.value,
)

const wantTranslation = computed(
  () =>
    current.value?.language === 'en' &&
    visible.value &&
    (bilingual.value || (objective.value && !!attempted.value)),
)
const isSubjective = (q: any) =>
  ['short', 'essay', 'definition'].includes(q.kind)
const group = computed(() =>
  qs.value.filter(
    (q) =>
      (mistakes
        ? history.value.has(q.id)
        : isSubjective(q) !== (props.tab === 'objective')) &&
      (!props.chapter || q.chapter_id === props.chapter),
  ),
)
const chapterLabel = (q: any) => {
  const match = /^CSDA-(\d+)$/.exec(q.chapter_id)
  return (match ? '第 ' + Number(match[1]) + ' 章 · ' : '') + q.chapter_title
}
const types = computed(() => [...new Set(group.value.map((q) => q.kind))])
const state = (id: number, data = results.value) =>
  data[id] === undefined
    ? ''
    : data[id] === null
      ? 'saved'
      : Number(data[id]) >= 8
        ? 'right'
        : 'wrong'
const list = computed(() =>
  group.value.filter((item: any) => {
    if (
      (progress.value === 'favorites' && !stars.ids.value.includes(item.id)) ||
      (kind.value && item.kind !== kind.value) ||
      (progress.value === 'wrong' &&
        state(item.id, filterSnapshot.value) !== 'wrong') ||
      (progress.value === 'new' && state(item.id, filterSnapshot.value))
    )
      return false
    return [item.question, ...(item.terms || []), ...item.options]
      .join(' ')
      .toLowerCase()
      .includes(word.value.toLowerCase())
  }),
)
const expanded = ref(false)
const pane = ref<HTMLElement>()
watch(expanded, () => nextTick(locateNumber))
const current = computed<any>(() => list.value[pos.value] || list.value[0])
const instant = computed(() =>
  ['choice', 'boolean'].includes(current.value?.kind),
)
const inline = computed(
  () =>
    current.value?.kind === 'blank' &&
    current.value.question.split(/_{2,}/).length === 2,
)
watch([wantTranslation, transKey], async () => {
  if (
    current.value?.terms ||
    !wantTranslation.value ||
    (translations.value[transKey.value] &&
      !translations.value[transKey.value].error)
  )
    return
  const key = transKey.value
  try {
    translations.value[key] = await api(
      '/study/translation/' +
        current.value.id +
        (attempted.value
          ? '?attempt=' + attempted.value.id
          : objective.value
            ? ''
            : '?training=true'),
      {},
    )
  } catch {
    translations.value[key] = { error: true }
  }
  await nextTick()
  if (key === transKey.value && attempted.value) revealResult()
})

const point = computed(() =>
  props.points.find((p) => p.id === current.value?.point_id),
)
const text = computed({
  get: () => answers.value[current.value?.id] || '',
  set: (s: string) => {
    answers.value[current.value.id] = s
    delete feedback.value[current.value.id]
  },
})
function locateNumber() {
  const nav = document.querySelector<HTMLElement>('.numbers')
  const active = nav?.querySelector<HTMLElement>('[aria-current="true"]')
  if (nav && active && nav.clientHeight) {
    const y =
      active.getBoundingClientRect().top - nav.getBoundingClientRect().top
    if (y < 0 || y + active.offsetHeight > nav.clientHeight)
      nav.scrollTop += y - nav.clientHeight / 2
  }
}
function jump(i: number, close = true) {
  pos.value = i
  if (current.value) sessionDesk.selected = current.value.id
  if (close) expanded.value = false
  nextTick(() => {
    locateNumber()
    if (objective.value) pane.value?.scrollTo(0, 0)
    else if (close) window.scrollTo(0, 0)
  })
  source.value = undefined
}
watch(
  () => props.chapter,
  () => {
    word.value = kind.value = progress.value = ''
    jump(0)
  },
)
watch([word, kind, progress], () => {
  filterSnapshot.value = { ...results.value }
  jump(0, false)
})
async function load(id: number) {
  loaded.value = false
  qs.value = await api(
    '/subjects/' +
      props.sid +
      '/questions?view=' +
      (test.value ? 'test' : 'training'),
  )
  if (
    !mistakes &&
    id &&
    qs.value.some((q) => q.id === id && isSubjective(q) === objective.value)
  ) {
    const tab = objective.value ? 'subjective' : 'objective'
    await router.replace({
      path: route.path,
      query: { ...route.query, tab, q: id },
    })
    return
  }
  jump(
    Math.max(
      0,
      list.value.findIndex(
        (i: any) => i.id === id || i.match_ids?.includes(id),
      ),
    ),
  )
  loaded.value = true
  await nextTick()
  locateNumber()
}
onMounted(async () => {
  if (mistakes) {
    const recent = await api('/records')
    history.value = new Set<number>(recent.mistake_ids)
    results.value = { ...recent.results }
    answers.value = {}
    feedback.value = {}
  }
  await load(Number(route.query.q) || sessionDesk.selected)
})
watch(stars.ready, () => {
  if (progress.value === 'favorites')
    jump(
      Math.max(
        0,
        list.value.findIndex((q) => q.id === Number(route.query.q)),
      ),
    )
})
watch(list, (rows) => {
  if (progress.value === 'favorites' && pos.value >= rows.length)
    jump(Math.max(0, rows.length - 1))
})
async function mode(next: boolean) {
  if (test.value === next || busy.value) return
  const id = current.value?.id
  busy.value = true
  try {
    qs.value = []
    answers.value = {}
    feedback.value = {}
    bilingual.value = false
    source.value = undefined
    test.value = next
    await load(id)
  } finally {
    busy.value = false
  }
}
function retry() {
  text.value = ''
  bilingual.value = false
  source.value = undefined
}
function random() {
  if (busy.value || !current.value) return
  const n = list.value.length
  if (n > 1) jump((pos.value + 1 + Math.floor(Math.random() * (n - 1))) % n)
  retry()
}
async function original() {
  if (source.value) {
    source.value = undefined
    return
  }
  const selected = current.value.id
  const page = await api(
    '/study/source/' + point.value.id + ('?question_id=' + current.value.id),
  )
  if (current.value?.id === selected) source.value = page
}
function revealResult() {
  if (instant.value && compactTouch()) return
  const verdict = document.querySelector<HTMLElement>('.article .result')
  if (!verdict) return
  if (objective.value && pane.value) {
    const view = pane.value.getBoundingClientRect()
    const delta = verdict.getBoundingClientRect().top - view.top
    if (delta > view.height - 80) pane.value.scrollTop += delta - 20
    return
  }
  const rect = verdict.getBoundingClientRect()
  if (rect.bottom > window.innerHeight - 80 && rect.top > 0)
    verdict.scrollIntoView({
      block: rect.height > window.innerHeight - 120 ? 'start' : 'nearest',
    })
}

// Serialize requests per question, keeping the rest of the desk interactive.
// If the student changes an option while waiting, grade the latest choice next.
const pending = ref(new Set<number>())
async function submit() {
  if (busy.value || !text.value.trim() || attempted.value) return
  const id = current.value.id
  const auto = instant.value
  if (pending.value.has(id)) return
  pending.value.add(id)
  if (!auto) busy.value = true
  try {
    while (answers.value[id]?.trim()) {
      const session = answers.value
      const value = session[id]
      let result
      try {
        result = await api(
          '/practice/' + id,
          { value },
          'post',
          auto ? 15000 : undefined,
        )
      } catch (e: any) {
        if (!auto) throw e
        if (session !== answers.value || session[id] !== value) continue
        delete session[id]
        if (e.code === 'ECONNABORTED')
          error.value = '判题响应超时，请先查看个人记录确认是否已提交。'
        return
      }
      results.value[id] = result.grade.score
      props.records.results[id] = result.grade.score
      if (session !== answers.value || session[id] !== value) continue
      feedback.value[id] = result
      if (current.value?.id !== id) return
      if (objective.value && test.value && !(auto && compactTouch()))
        bilingual.value = true
      await nextTick()
      if (current.value?.id === id) revealResult()
      return
    }
  } finally {
    pending.value.delete(id)
    if (!auto) busy.value = false
  }
}
</script>
<template>
  <div
    class="study"
    :class="{ workbench: objective, wide: !visible, paired: current?.terms }"
  >
    <aside class="paper directory" :class="{ expanded }">
      <button class="ef-btn mobile expand" @click="expanded = !expanded">
        题号导航与筛选 · {{ list.length }} {{ expanded ? '−' : '+' }}
      </button>
      <small class="index-title"
        >QUESTION INDEX <b>{{ list.length }}</b></small
      >
      <input
        v-model.trim="word"
        :disabled="busy"
        type="search"
        placeholder="搜索题干或选项"
      />

      <select v-model="kind" :disabled="busy" aria-label="题型">
        <option value="">全部题型</option>
        <option v-for="t in types" :value="t">{{ kinds[t] }}</option>
      </select>
      <select v-model="progress" :disabled="busy" aria-label="进度">
        <option value="">全部进度</option>
        <option value="new">未作答</option>
        <option value="wrong">错题</option>
        <option value="favorites">我的收藏</option>
      </select>
      <h3>题号导航</h3>
      <div class="numbers scroll question-grid">
        <template v-for="(q, i) in list" :key="q.id">
          <strong
            v-if="i === 0 || list[i - 1].chapter_id !== q.chapter_id"
            class="chapter-label"
            >{{ chapterLabel(q) }}</strong
          >
          <button
            :disabled="busy"
            :aria-current="pos === i"
            :class="state(q.id)"
            @click="jump(i)"
          >
            {{ i + 1 }}
          </button></template
        >
      </div>
      <p class="muted">
        已答 {{ list.filter((i) => state(i.id)).length }} / {{ list.length }} ·
        答对 {{ list.filter((i) => state(i.id) === 'right').length }} · 错题
        {{ list.filter((i) => state(i.id) === 'wrong').length }}
      </p>
    </aside>
    <section v-if="point && current" class="question-pane">
      <article ref="pane" class="paper stack article">
        <div class="question-meta">
          <div class="instrument-caption">
            <span>{{ mistakes ? '错题集' : 'QUESTION' }}</span><strong>{{
              String(pos + 1).padStart(3, '0')
            }}</strong
            ><span>/ {{ list.length }}</span>
            <span class="ef-state">{{ kinds[current.kind] }}</span>
          </div>
          <SegmentMeter
            label="当前题序"
            :value="pos + 1"
            :total="list.length"
          />
          <div class="chapter-caption" :title="chapterLabel(current)">
            {{ chapterLabel(current) }}
          </div>
        </div>
        <div class="row spread">
          <div class="row">
            <button
              class="ef-chip"
              :disabled="busy"
              :aria-pressed="!test"
              @click="mode(false)"
            >
              训练模式
            </button>
            <button
              class="ef-chip"
              :disabled="busy"
              :aria-pressed="test"
              @click="mode(true)"
            >
              做题模式
            </button>
          </div>
          <SaveQuestion :state="stars" :qid="current.id" />
          <button
            class="ef-btn"
            :disabled="busy || !list.length"
            @click="random"
          >
            <Shuffle :size="15" />随机抽题
          </button>
        </div>
        <div
          class="row"
          v-if="objective || (visible && current.language === 'en')"
        >
          <label v-if="objective" class="row"
            ><input
              type="checkbox"
              v-model="shuffle"
              :disabled="busy || pending.has(current.id) || !!attempted"
            />打乱顺序</label
          >
          <label v-if="current.language === 'en' && visible" class="row"
            ><input type="checkbox" v-model="bilingual" />显示翻译</label
          >
        </div>
        <InlineBlank
          v-if="inline"
          :key="current.id"
          :stem="current.question"
          :language="current.language"
          v-model="text"
          :disabled="busy || !!attempted"
          @submit="submit"
        />
        <RichText
          v-else-if="current.question?.includes('$$')"
          :key="current.id"
          :text="current.question"
        />
        <h2 v-else :key="current.id" class="stem">{{ current.question }}</h2>
        <p v-if="wantTranslation && bilingual" class="zh">
          {{
            displayedTranslation?.error
              ? '暂无译文，检查模型配置后可重试'
              : displayedTranslation?.question ||
                (current.terms ? '暂无译文' : '正在读取译文…')
          }}
        </p>
        <template v-if="objective || test">
          <MatchingBoard
            v-if="current.terms"
            :key="'pairs' + current.id"
            :question="current"
            v-model="text"
            :disabled="busy || !!attempted"
            :solution="attempted?.standard_answer"
            :shuffle="shuffle"
            :zh="bilingual && visible ? translation : undefined"
          />
          <QuestionInput
            v-else-if="!inline"
            @press="holdTranslation"
            @select="instant && submit()"
            :question="current"
            :key="current.id"
            v-model="text"
            :disabled="busy || (!instant && !!attempted)"
            :show-result="!!attempted"
            :shuffle="shuffle"
            :translated="
              wantTranslation && bilingual
                ? displayedTranslation?.options
                : undefined
            "
            :correct-answer="attempted?.standard_answer"
          />
          <div class="row">
            <span
              v-if="instant && pending.has(current.id) && text && !attempted"
              class="muted"
              role="status"
              >正在判题…</span
            >
            <button
              v-if="!attempted && !instant"
              class="ef-btn go"
              :disabled="
                busy || !text.trim() || (current.terms && text.includes('-'))
              "
              @click="submit"
            >
              {{ busy ? '正在提交…' : '提交答案' }}
            </button>
            <button v-else-if="attempted" class="ef-btn" @click="retry">
              重新作答
            </button>
          </div>
        </template>
        <div v-if="hasAnswer" class="result" role="status">
          <b
            class="result-stamp"
            :class="{ pass: attempted.grade.score === 10 }"
            v-if="objective && !entry.terms && attempted.grade.score !== null"
            >{{ attempted.grade.score === 10 ? '回答正确' : '回答错误' }}</b
          >
          <PairResult v-if="entry.terms" :a="entry" :bilingual="bilingual" />
          <template v-else-if="entry.original_excerpt">
            <h3>讲义原文</h3>
            <p class="muted">{{ entry.source_reference }}</p>
            <p>{{ entry.original_excerpt }}</p>
            <details :open="bilingual">
              <summary>整理参考答案（非教材原文）</summary>
              <p>{{ entry.standard_answer }}</p>
              <p v-if="translation?.answer && bilingual" class="zh">
                {{ translation.answer }}
              </p>
            </details>
          </template>
          <template v-else>
            <h3>
              {{
                entry.origin === 'inferred'
                  ? entry.kind === 'choice'
                    ? 'AI 参考答案（非原题提供）'
                    : '整理参考答案（非教材原文）'
                  : objective
                    ? '正确答案'
                    : '原始参考答案'
              }}
            </h3>
            <RichText
              v-if="entry.standard_answer?.includes('$$')"
              :text="entry.standard_answer"
            />
            <p v-else>{{ entry.standard_answer || '暂无参考答案' }}</p>
            <p v-if="translation?.answer && bilingual" class="zh">
              {{ translation.answer }}
            </p>
            <template v-if="entry.explanation"
              ><h3>
                {{ entry.origin === 'inferred' ? 'AI 解析' : '原始解析' }}
              </h3>
              <p>{{ entry.explanation }}</p>
              <p v-if="bilingual && translation?.explanation" class="zh">
                {{ translation.explanation }}
              </p></template
            >
            <template v-if="translation?.supplement"
              ><h3>AI 补充解析</h3>
              <p>{{ translation.supplement }}</p></template
            >
            <p v-else-if="objective && !entry.explanation" class="muted">
              {{
                wantTranslation && !translation
                  ? '正在读取解析…'
                  : '资料未提供解析，暂无可核对的补充依据。'
              }}
            </p>
          </template>
          <details v-if="entry.scoring_rubric?.length">
            <summary>评分点</summary>
            <p v-for="r in entry.scoring_rubric">
              {{ r.points }} 分 · {{ r.point }}
            </p>
          </details>
          <details
            v-if="
              !objective &&
              attempted?.grade &&
              attempted.grade.method !== 'unanswered'
            "
          >
            <summary>查看作答反馈</summary>
            <Feedback :a="attempted" />
          </details>
        </div>
        <div
          v-if="visible && point.content_type !== 'questions'"
          class="row muted"
        >
          相关知识
          <RouterLink
            v-for="p in points.filter((x) =>
              current.knowledge_point_ids.includes(x.id),
            )"
            :to="'/subject/' + sid + '?tab=points&point=' + p.id"
            >{{ p.knowledge_point }} ↗</RouterLink
          >
        </div>
        <div v-if="hasAnswer" class="row spread muted">
          <span class="grow">{{ entry.source_reference }}</span><button
            class="ef-btn"
            @click="original"
          >
            {{ source ? '收起原文' : '查看原始页面' }}
          </button>
        </div>
        <div v-if="source && hasAnswer" class="scroll prose">
          <small>{{ source.name }} / P.{{ source.page }}</small>
          <img
            v-if="source.preview"
            :src="source.preview"
            :alt="source.name + ' 第 ' + source.page + ' 页'"
            class="page-preview"
          />
          <p>{{ source.text }}</p>
        </div>
      </article>
      <div class="row spread section nav-buttons">
        <button
          class="ef-btn"
          :disabled="pos === 0 || busy"
          @click="jump(pos - 1)"
        >
          <ChevronLeft :size="16" />上一题
        </button>
        <button
          v-if="objective"
          class="ef-btn card-toggle"
          @click="expanded = !expanded"
        >
          题卡 {{ pos + 1 }}/{{ list.length }}</button
        ><b :class="{ desktop: objective }"
          >{{ pos + 1 }} / {{ list.length }}</b
        >
        <button
          class="ef-btn go"
          :disabled="pos >= list.length - 1 || busy"
          @click="jump(pos + 1)"
        >
          下一题<ChevronRight :size="16" />
        </button>
      </div>
    </section>
    <p v-else class="paper muted">
      <button class="ef-btn card-toggle" @click="expanded = true">
        题号与筛选
      </button>
      {{
        loaded && mistakes && !group.length
          ? '当前范围还没有已作答的错题。'
          : loaded
            ? '当前范围暂无内容，请切换章节或筛选条件。'
            : '正在加载…'
      }}
    </p>
    <AssistantPanel
      :number="pos + 1"
      v-if="visible && point"
      :sid="sid"
      :point="point"
      :question="
        attempted ? { ...current, ...attempted, id: current.id } : current
      "
      :answer="text"
    />
  </div>
</template>
<style scoped>
.study {
  display: grid;
  gap: 16px;
  grid-template-columns: minmax(180px, 18fr) minmax(0, 53fr) minmax(
      275px,
      29fr
    );
  align-items: start;
}
@media (min-width: 1041px) {
  .study.paired {
    grid-template-columns: minmax(170px, 16fr) minmax(0, 60fr) minmax(
        240px,
        24fr
      );
  }
}
.study.wide {
  grid-template-columns: minmax(220px, 24fr) minmax(0, 76fr);
}
.directory {
  padding: 16px;
  display: grid;
  gap: 12px;
  grid-template-columns: minmax(0, 1fr);
}
.directory .line {
  padding: 14px 10px;
  font-size: 14px;
  overflow-wrap: anywhere;
}
.numbers {
  max-height: 42vh;
}
.chapter-label {
  grid-column: 1/-1;
  font-size: 13px;
  padding: 8px 0;
  line-height: 1.4;
  overflow-wrap: anywhere;
}
.answer {
  padding: 18px;
  background: var(--ef-paper);
  border-left: 3px solid;
}
.article {
  gap: 18px;
  scroll-margin-top: 12px;
}
.page-preview {
  display: block;
  width: 100%;
  height: auto;
  margin-block: 12px;
}
.article p {
  white-space: pre-wrap;
}
.mobile,
.article > div:empty {
  display: none;
}
@media (max-width: 1040px) {
  .study,
  .study.wide {
    grid-template-columns: minmax(185px, 24fr) minmax(0, 76fr);
  }
  .assistant {
    grid-column: 2;
  }
}
@media (max-width: 760px) {
  .study,
  .study.wide {
    grid-template-columns: minmax(0, 1fr);
  }
  .assistant {
    grid-column: 1;
  }
  .topic-index {
    display: none;
  }
  .mobile {
    display: block;
  }
  .numbers {
    max-height: 180px;
  }
  .directory {
    grid-template-columns: 1fr 1fr;
    gap: 8px;
  }
  .directory > *:not(select),
  .directory .mobile {
    grid-column: span 2;
  }
  .directory select {
    min-width: 0;
  }
}
.result {
  padding: 14px 18px;
  scroll-margin-bottom: 86px;
  background: var(--ef-paper);
  border-left: 3px solid var(--ef-ink);
}
.study.wide .article {
  padding: clamp(18px, 2.1vw, 30px);
  gap: 14px;
}
.nav-buttons {
  padding: 12px 0 0;
  margin: 0;
}
.ef .expand {
  display: none;
}
@media (max-width: 760px) {
  .study {
    gap: 10px;
  }
  .study .question-meta {
    flex-wrap: nowrap;
  }
  .study .question-meta small {
    font-size: 11px;
  }
  .study .question-meta span {
    flex-shrink: 0;
  }
  .study.wide .article {
    padding: 16px;
    gap: 16px;
  }
  .ef .expand {
    display: flex;
    grid-column: span 2;
  }
  .directory:has(.expand) {
    padding: 8px;
  }
  .directory:has(.expand):not(.expanded) {
    padding: 0;
  }
  .directory:has(.expand):not(.expanded) > :not(.expand) {
    display: none;
  }
}
.article h2,
.article p {
  font-family: Arial, 'Microsoft YaHei', sans-serif;
  line-height: 1.7;
}
.article .zh {
  color: #424d3b;
  font-size: 16px;
}
.result h3 {
  margin: 12px 0 6px;
}
.result p {
  margin-bottom: 10px;
  white-space: pre-wrap;
}
.study > .article {
  padding: clamp(16px, 2vw, 30px);
  gap: 16px;
}
@media (max-width: 760px) {
  .study .article .row {
    gap: 8px;
  }
}
@media (min-width: 1041px) {
  .ef .card-toggle {
    display: none;
  }
}
@media (max-width: 1040px) {
  .desktop {
    display: none;
  }
}
</style>
