<script setup lang="ts">
import {
  computed,
  ref,
  watch,
  nextTick,
  defineAsyncComponent,
  onMounted,
  onBeforeUnmount,
} from 'vue'
import { useRoute } from 'vue-router'
import { api, flash } from '../api'
import LectureFigure from './LectureFigure.vue'
import { downloadOriginal } from '../api'
import AssistantPanel from './AssistantPanel.vue'
import { kinds } from '../shared'
const props = defineProps<{ points: any[]; sid: number; chapter: string }>()
const emit = defineEmits<{ (e: 'chapter', v: string): void }>()
const route = useRoute()
const RichText = defineAsyncComponent(() => import('./RichText.vue'))
function top() {
  window.scrollTo(0, 0)
}

const chapters = computed(() => [
  ...new Map(
    props.points
      .filter((p) => p.content_type !== 'questions')
      .map((p) => [p.chapter_id, p]),
  ).values(),
])
const selected = ref(
  props.points.find((p) => p.id === Number(route.query.point))?.chapter_id ||
    (chapters.value.some((c) => c.chapter_id === props.chapter) &&
      props.chapter) ||
    chapters.value[0]?.chapter_id,
)
const entries = computed(() =>
  props.points.filter(
    (p) => p.chapter_id === selected.value && p.content_type !== 'questions',
  ),
)
const point = computed(
  () =>
    entries.value.find((p) => p.id === Number(route.query.point)) ||
    entries.value[0],
)
const parts = ref<any[]>([]),
  loading = ref(false),
  qs = ref<any[]>([]),
  source = ref<any>()
const linked = computed(() =>
  qs.value.filter((q) =>
    entries.value.some((p) => q.knowledge_point_ids.includes(p.id)),
  ),
)
const index = computed(() =>
  chapters.value.findIndex((c) => c.chapter_id === selected.value),
)
function choose(id: string) {
  selected.value = id
  window.scrollTo({ top: 0 })
}
watch(
  point,
  async (p) => {
    if (!p) return
    emit('chapter', p.chapter_id)
    nextTick(() => {
      const nav = document.querySelector<HTMLElement>('.reader .directory')
      const active = nav?.querySelector<HTMLElement>('.is-current')
      if (nav && active && active.offsetHeight)
        nav.scrollTop +=
          active.getBoundingClientRect().top -
          nav.getBoundingClientRect().top -
          nav.clientHeight / 2
    })
    parts.value = []
    source.value = null
    loading.value = true
    try {
      const res = await api('/study/chapters/' + p.id)
      if (point.value === p) parts.value = res
    } finally {
      if (point.value === p) loading.value = false
    }
  },
  { immediate: true },
)
onMounted(async () => {
  qs.value = await api('/subjects/' + props.sid + '/questions?view=test')
})
async function showSource() {
  if (source.value) {
    source.value = null
    return
  }
  const p = point.value
  const raw = await api('/study/source/' + p.id)
  if (point.value === p) source.value = raw
}
const bilingual = ref(false),
  translating = ref(false),
  translationError = ref(false)
const remaining = ref(0),
  total = ref(0)
const topics = computed(() =>
  parts.value.flatMap((part) =>
    part.blocks.flatMap((b: any, i: number) =>
      b.type === 'heading' && b.page
        ? [{ id: 'topic-' + part.source_id + '-' + i, label: b.text }]
        : [],
    ),
  ),
)
function locate(event: Event) {
  const field = event.target as HTMLSelectElement
  document.getElementById(field.value)?.scrollIntoView({ block: 'start' })
  field.value = ''
}
const translations = ref<Record<string, string>>({})
const zh = (t: string) =>
  bilingual.value && Object.prototype.hasOwnProperty.call(translations.value, t)
    ? translations.value[t]
    : ''
let request = 0
onBeforeUnmount(() => {
  request++
})
watch(point, () => {
  total.value = remaining.value = 0
  request++
  bilingual.value = false
  translating.value = false
  translations.value = {}
  translationError.value = false
})
async function translate() {
  const id = point.value.id,
    token = ++request
  if (
    parts.value[0]?.blocks[0]?.chapter_zh &&
    parts.value.every((part) =>
      part.blocks.every((b: any) => !b.text || b.type === 'code' || b.zh),
    )
  ) {
    translations.value = {
      [point.value.chapter_title]: parts.value[0].blocks[0].chapter_zh,
    }
    total.value = 1
    return
  }
  translating.value = bilingual.value
  translationError.value = false
  try {
    while (bilingual.value && request === token) {
      const res = await api('/study/chapters/' + id + '/translate', {})
      if (token !== request) return
      translations.value = res.translations
      remaining.value = res.remaining
      total.value = res.total
      if (!remaining.value) break
    }
  } catch {
    if (request === token) translationError.value = true
  } finally {
    if (token === request) translating.value = false
  }
}
async function copyCode(text: string) {
  try {
    await navigator.clipboard.writeText(text)
    flash('已复制代码')
  } catch {
    window.prompt('请复制代码', text)
  }
}
</script>
<template>
  <div class="reader" v-if="point">
    <aside class="paper directory">
      <small class="index-title"
        >CHAPTERS <b>{{ chapters.length }}</b></small
      >
      <select aria-label="阅读章节" v-model="selected" @change="top">
        <option v-for="(p, i) in chapters" :value="p.chapter_id">
          {{ i + 1 }} · {{ p.chapter_title }}
        </option>
      </select>
      <button
        v-for="(p, i) in chapters"
        :key="p.id"
        class="line"
        :aria-current="selected === p.chapter_id"
        :class="{ 'is-current': selected === p.chapter_id }"
        @click="choose(p.chapter_id)"
      >
        <small>{{ String(i + 1).padStart(2, '0') }}</small>{{ p.chapter_title }}
      </button>
    </aside>
    <article class="paper reading-body">
      <div class="chapter-id">
        <strong>{{ String(index + 1).padStart(2, '0') }}</strong><small
          >CHAPTER / {{ chapters.length }}</small
        >
      </div>
      <h2>
        {{ point.chapter_title
        }}<span class="translated" v-if="zh(point.chapter_title)">{{
          zh(point.chapter_title)
        }}</span>
      </h2>
      <div class="row section">
        <label class="row"
          ><input
            type="checkbox"
            :disabled="loading"
            v-model="bilingual"
            @change="translate"
          />显示翻译</label
        >
        <small v-if="translating"
          >正在翻译 {{ total ? total - remaining + ' / ' + total : '' }}</small
        >
        <button v-else-if="translationError" class="ef-btn" @click="translate">
          重试翻译
        </button>
        <small v-else-if="bilingual">{{
          total ? '中文译文 · 仅供辅助' : '本章没有需要翻译的英文正文'
        }}</small>
      </div>
      <select
        v-if="topics.length"
        class="topics"
        aria-label="跳转到本章小节"
        @change="locate"
      >
        <option value="">本章目录 · {{ topics.length }} 个小节</option>
        <option v-for="(t, i) in topics" :key="t.id" :value="t.id">
          {{ i + 1 }} · {{ t.label }}
        </option>
      </select>
      <p v-if="loading">正在载入章节…</p>
      <section v-for="part in parts" :key="part.source_id">
        <div class="muted attribution">
          {{ part.name }} · V{{ part.version }}
          <button
            v-if="part.blocks[0]?.page"
            class="ef-chip"
            @click="downloadOriginal(part.source_id, part.name)"
          >
            下载原课件
          </button>
        </div>
        <template v-for="(b, n) in part.blocks" :key="n">
          <h3
            v-if="b.type === 'heading'"
            :id="'topic-' + part.source_id + '-' + n"
          >
            <small v-if="b.page" class="page-ref"
              >P. {{ b.page }}{{ b.last > b.page ? ' – ' + b.last : '' }}</small
            >
            {{ b.text
            }}<span
              class="translated"
              v-if="bilingual && (b.zh || zh(b.text))"
              >{{ b.zh || zh(b.text) }}</span
            >
          </h3>
          <h4 v-else-if="b.type === 'subheading'">
            {{ b.text
            }}<span
              class="translated"
              v-if="bilingual && (b.zh || zh(b.text))"
              >{{ b.zh || zh(b.text) }}</span
            >
          </h4>
          <div v-else-if="b.type === 'code'" class="code-sample">
            <div class="row spread">
              <small>// {{ b.language || 'CODE' }}</small
              ><button class="ef-chip" @click="copyCode(b.text)">
                复制代码
              </button>
            </div>
            <pre tabindex="0"><code>{{b.text}}</code></pre>
          </div>
          <LectureFigure
            v-else-if="b.type === 'image'"
            :key="part.source_id + '-' + b.asset"
            :source="part.source_id"
            :block="b"
          />
          <div v-else-if="b.type === 'table'" class="table-wrap" tabindex="0">
            <table>
              <thead>
                <tr>
                  <th v-for="(c, j) in b.rows[0]">
                    {{ c
                    }}<span
                      class="translated"
                      v-if="bilingual && (b.translations?.[0]?.[j] || zh(c))"
                      >{{ b.translations?.[0]?.[j] || zh(c) }}</span
                    >
                  </th>
                </tr>
              </thead>
              <tbody>
                <tr v-for="(row, i) in b.rows.slice(1)">
                  <td v-for="(c, j) in row">
                    {{ c
                    }}<span
                      class="translated"
                      v-if="
                        bilingual &&
                        (b.translations?.[Number(i) + 1]?.[j] || zh(c))
                      "
                      >{{ b.translations?.[Number(i) + 1]?.[j] || zh(c) }}</span
                    >
                  </td>
                </tr>
              </tbody>
            </table>
          </div>
          <RichText
            v-else-if="['formula', 'math'].includes(b.type)"
            :text="b.text"
            plain
          />
          <RichText
            v-else-if="b.text?.includes('$$') || b.text?.startsWith('**')"
            :text="b.text"
          />
          <p v-else :class="{ bullet: b.type === 'bullet' }">
            {{ b.text
            }}<span
              class="translated"
              v-if="bilingual && (b.zh || zh(b.text))"
              >{{ b.zh || zh(b.text) }}</span
            >
          </p>
        </template>
      </section>
      <template v-if="!loading">
        <section v-for="p in entries" :key="p.id">
          <template
            v-if="
              !parts.some(
                (part) =>
                  part.source_id === p.source_id ||
                  part.name === p.answer_reference?.split(' / ')[0],
              ) || p.generation_source === 'manually_edited'
            "
          >
            <h3>
              {{ p.knowledge_point
              }}<span class="translated" v-if="zh(p.knowledge_point)">{{
                zh(p.knowledge_point)
              }}</span>
            </h3>
            <RichText
              v-if="p.original_definition?.includes('$$')"
              :text="p.original_definition"
            />
            <p v-else class="original-definition">
              {{ p.original_definition
              }}<span class="translated" v-if="zh(p.original_definition)">{{
                zh(p.original_definition)
              }}</span>
            </p>
            <p
              v-if="
                p.simplified_explanation &&
                p.simplified_explanation !== p.original_definition
              "
            >
              {{ p.simplified_explanation
              }}<span class="translated" v-if="zh(p.simplified_explanation)">{{
                zh(p.simplified_explanation)
              }}</span>
            </p>
          </template>
          <div v-if="p.formulas?.length">
            <b>公式</b
            ><template v-for="formula in [p.formulas].flat()">
              <RichText
                v-if="typeof formula === 'string' && /[\\^_$]/.test(formula)"
                :text="formula"
                plain
              />
              <p v-else>{{ formula }}</p>
            </template>
          </div>
          <template
            v-for="(label, k) in {
              confusing_concepts: '易混概念',
              difficulty_notes: '难点',
              related_points: '关联知识',
            }"
          >
            <p v-if="p[k]?.length">
              <b>{{ label }}　</b
              >{{ Array.isArray(p[k]) ? p[k].join(' · ') : p[k] }}
            </p>
          </template>
        </section>
        <details v-if="linked.length">
          <summary>章节关联题目 · {{ linked.length }}</summary>
          <RouterLink
            v-for="q in linked"
            :key="q.id"
            class="line"
            :to="{
              path: '/subject/' + sid,
              query: {
                tab: ['short', 'essay', 'definition'].includes(q.kind)
                  ? 'subjective'
                  : 'objective',
                q: q.id,
              },
            }"
            >{{ kinds[q.kind] }} ·
            {{
              q.question.includes('$$') ? q.question.split('\n')[0] : q.question
            }}</RouterLink
          >
        </details>
        <p class="muted">{{ point.answer_reference }}</p>
        <button class="ef-btn" @click="showSource">
          {{ source ? '收起原文' : '查看原始页面' }}
        </button>
        <div v-if="source" class="scroll">
          <small>{{ source.name }} / P.{{ source.page }}</small
          ><img
            v-if="source.preview"
            :src="source.preview"
            style="width: 100%"
          />
          <p>{{ source.text }}</p>
        </div>
        <div class="section row spread">
          <button
            class="ef-btn"
            :disabled="index <= 0"
            @click="choose(chapters[index - 1].chapter_id)"
          >
            上一章</button
          ><button class="ef-btn" @click="top">返回顶部</button> ><button
            class="ef-btn"
            :disabled="index >= chapters.length - 1"
            @click="choose(chapters[index + 1].chapter_id)"
          >
            下一章
          </button>
        </div>
      </template>
    </article>
    <AssistantPanel :sid="sid" :point="point" />
  </div>
  <p v-else class="paper">当前章节暂无知识正文。</p>
</template>
<style scoped>
.topics {
  width: 100%;
  max-width: 100%;
  margin-bottom: 18px;
  text-overflow: ellipsis;
}
.reading-body h3 {
  scroll-margin-top: 88px;
}
.reading-body h4 {
  font-size: 1.05em;
  margin: 1.1em 0 0.5em;
}
.page-ref {
  font-size: 12px;
  letter-spacing: 0.1em;
  margin-bottom: 5px;
}
.reading-body pre {
  white-space: pre;
  overflow: auto;
  max-width: 100%;
  background: #f0f2eb;
  border-left: 3px solid var(--ef-ink);
  padding: 14px 16px;
  font:
    14px/1.65 Consolas,
    monospace;
  tab-size: 2;
}
.attribution {
  overflow-wrap: anywhere;
}

.reader {
  display: grid;
  grid-template-columns: minmax(175px, 18fr) minmax(0, 56fr) minmax(
      260px,
      26fr
    );
  gap: 16px;
  align-items: start;
}
.directory {
  display: grid;
  padding: 14px;
  position: sticky;
  top: 12px;
  max-height: 92vh;
  overflow: auto;
  grid-template-columns: minmax(0, 1fr);
}
.directory select {
  display: none;
}
.directory small {
  display: block;
  margin-bottom: 8px;
}
.ef .directory button {
  font-size: 14px;
  overflow-wrap: anywhere;
}
.reading-body {
  min-width: 0;
  padding: clamp(18px, 2.5vw, 42px);
  font:
    17px/1.85 Arial,
    'PingFang SC',
    'Microsoft YaHei',
    sans-serif;
  color: #222723;
  overflow-wrap: anywhere;
}
.reading-body p,
.reading-body td,
.reading-body th {
  font: inherit;
  white-space: pre-wrap;
}
.reading-body p {
  margin: 0 0 1em;
}
.reading-body h2 {
  margin: 12px 0 18px;
  font-size: 28px;
}
.reading-body h3 {
  margin: 1.6em 0 0.7em;
  padding-top: 14px;
  border-top: 1px solid var(--ef-rule);
  font-size: 21px;
  line-height: 1.45;
}
.reading-body .bullet {
  padding-left: 20px;
  position: relative;
  margin-bottom: 0.55em;
}
.bullet:before {
  content: '';
  position: absolute;
  left: 2px;
  top: 0.72em;
  width: 7px;
  height: 7px;
  background: var(--ef-ink);
}
.attribution,
.reading-body .muted {
  font-size: 14px;
}
.table-wrap {
  overflow: auto;
  margin: 18px 0;
}
table {
  width: 100%;
  border-collapse: collapse;
  font-size: 15px;
  line-height: 1.6;
}
.reading-body td,
.reading-body th {
  min-width: 134px;
  vertical-align: top;
  padding: 12px;
  text-align: left;
  border: 1px solid var(--ef-rule);
}
.reading-body th {
  background: var(--ef-chip);
  font-weight: 700;
}
details,
.section {
  margin: 20px 0;
}
@media (max-width: 1040px) {
  .reader {
    grid-template-columns: minmax(0, 1fr);
  }
  .directory {
    position: static;
  }
  .directory button {
    display: none;
  }
  .directory select {
    display: block;
    min-width: 0;
  }
  .reading-body {
    font-size: 16px;
  }
  .reading-body h2 {
    font-size: 24px;
  }
}
.translated {
  display: block;
  font:
    normal 16px/1.8 'Microsoft YaHei',
    sans-serif;
  color: #4b5644;
  margin: 5px 0;
  white-space: pre-wrap;
}
table .translated {
  font-size: 14px;
}
</style>
