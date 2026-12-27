<script setup lang="ts">
import { ref, computed, onMounted } from 'vue'
import { api, flash, error } from '../api'
import { kinds } from '../shared'
const props = defineProps<{ sid: number; bank: boolean }>()
const points = ref<any[]>([]),
  questions = ref<any[]>([]),
  history = ref<any[]>([]),
  word = ref(''),
  kind = ref(''),
  chapter = ref(''),
  active = ref<any>(),
  options = ref(''),
  source = ref<any>(),
  snapshot = ref<any>(),
  rubric = ref('')
const chapters = computed(
  () => new Map(points.value.map((p) => [p.chapter_id, p.chapter_title])),
)
const visible = computed(() =>
  (props.bank ? questions : points).value.filter(
    (i) =>
      (!chapter.value || chapter.value === i.chapter_id) &&
      (!kind.value || i.kind === kind.value) &&
      [i.question, i.standard_answer, i.knowledge_point, i.original_definition]
        .join(' ')
        .toLowerCase()
        .includes(word.value.toLowerCase()),
  ),
)
async function load() {
  const url = '/subjects/' + props.sid
  ;[points.value, questions.value, history.value] = await Promise.all([
    api(url + '/points'),
    api(url + '/questions'),
    api('/admin/candidates/' + props.sid),
  ])
}
onMounted(load)
function show(i: any) {
  active.value = JSON.parse(JSON.stringify(i))
  options.value = (i.options || []).join('\n')
  rubric.value = JSON.stringify(i.scoring_rubric || [], null, 2)
  snapshot.value = null
  source.value = null
}
async function save() {
  const i = active.value
  let data: any
  if (props.bank) {
    let criteria
    try {
      criteria = JSON.parse(rubric.value)
    } catch {
      error.value = '评分点需要使用 JSON 数组'
      return
    }
    data = {
      question: i.question,
      kind: i.kind,
      options: options.value
        .split('\n')
        .map((s) => s.trim())
        .filter(Boolean),
      standard_answer: i.standard_answer,
      explanation: i.explanation,
      point_id: i.point_id,
      knowledge_point_ids: i.knowledge_point_ids,
      language: i.language,
      difficulty: i.difficulty,
      scoring_rubric: criteria,
    }
  } else {
    data = {
      chapter_id: i.chapter_id,
      chapter_title: chapters.value.get(i.chapter_id),
      knowledge_point: i.knowledge_point,
      original_definition: i.original_definition,
      simplified_explanation: i.simplified_explanation,
      importance_level: i.importance_level,
      difficulty_level: i.difficulty_level,
      memory_method: i.memory_method,
    }
  }
  await api(
    '/admin/' + (props.bank ? 'questions' : 'points') + '/' + i.id,
    data,
    'put',
  )
  flash('修改已发布，后续分析会保留人工修订')
  active.value = null
  await load()
}
async function remove() {
  if (
    !confirm(
      props.bank
        ? '删除此题？已交卷的快照会保留。'
        : '删除此知识点及下属题目？历史快照仍保留。',
    )
  )
    return
  await api(
    '/admin/' + (props.bank ? 'questions' : 'points') + '/' + active.value.id,
    undefined,
    'delete',
  )
  active.value = null
  await load()
}
async function inspect(id: number) {
  snapshot.value = await api('/admin/candidate/' + id)
}
async function original() {
  const i = active.value
  source.value = await api('/sources/' + i.source_id + '/pages')
}
</script>
<template>
  <section class="paper stack">
    <div class="row spread">
      <div>
        <small>// {{ bank ? 'QUESTIONS' : 'KNOWLEDGE' }}</small>
        <h2>{{ bank ? '题库管理' : '知识维护' }} · {{ visible.length }}</h2>
      </div>
      <button class="ef-btn" @click="load">刷新</button>
    </div>
    <div class="fields">
      <input
        type="search"
        v-model="word"
        placeholder="搜索题目、答案或知识点"
      />
      <select aria-label="章节" v-model="chapter">
        <option value="">全部章节</option>
        <option v-for="[id, title] in chapters" :value="id">{{ title }}</option>
      </select>
      <select aria-label="题型" v-if="bank" v-model="kind">
        <option value="">全部题型</option>
        <option v-for="(v, k) in kinds" :value="k">{{ v }}</option>
      </select>
    </div>
    <div class="edit">
      <div class="scroll">
        <p v-if="!visible.length" class="muted">
          暂无内容，文件上传后会自动整理并发布。
        </p>
        <button
          class="line"
          :class="{ 'is-current': active?.id === i.id }"
          v-for="i in visible"
          :key="i.id"
          @click="show(i)"
        >
          <small
            >{{ bank ? kinds[i.kind] + ' / ' : '' }}{{ i.chapter_title }} · P.{{
              i.source_page
            }}</small
          >
          {{ i.question || i.knowledge_point }}
          <span class="muted" v-if="bank && i.language==='en'"> · {{i.translation_ready?'已翻译':'待按需翻译'}}</span>
          <span class="muted" v-if="bank && !i.standard_answer"
            >· 暂无参考答案</span
          >
        </button>
      </div>
      <form v-if="active" class="stack" @submit.prevent="save">
        <p class="muted">
          {{ active.source_reference || active.answer_reference }} ·
          {{
            active.manually_edited ||
            active.generation_source === 'manually_edited'
              ? '人工修订'
              : '自动发布'
          }}
        </p>
        <template v-if="bank">
          <label
            >题干<textarea v-model="active.question" rows="3" required />
          </label>
          <div class="fields">
            <label
              >题型<select v-model="active.kind">
                <option v-for="(v, k) in kinds" :value="k">{{ v }}</option>
              </select></label
            >
            <label
              >作答语言<select v-model="active.language">
                <option value="zh">中文</option>
                <option value="en">英文</option>
              </select></label
            >
            <label
              >难度<input
                type="number"
                min="1"
                max="5"
                required
                v-model.number="active.difficulty"
            /></label>
            <label
              >所属章节与知识点<select v-model="active.point_id">
                <option v-for="p in points" :value="p.id">
                  {{ p.chapter_title }} / {{ p.knowledge_point }}
                </option>
              </select></label
            >
          </div>
          <details>
            <summary>关联其他知识点</summary>
            <label
              class="row"
              v-for="p in points.filter((p) => p.id !== active.point_id)"
              ><input
                type="checkbox"
                :value="p.id"
                v-model="active.knowledge_point_ids"
              />{{ p.knowledge_point }}</label
            >
          </details>
          <label
            >选项（每行一个，非选择题请清空）<textarea
              rows="4"
              v-model="options"
            />
          </label>
          <label
            >参考答案（多选每行一个选项原文）<textarea
              rows="4"
              placeholder="暂无参考答案"
              v-model="active.standard_answer"
            />
          </label>
          <label>解析<textarea rows="3" v-model="active.explanation" /></label>
          <details>
            <summary>评分点 · 合计 10 分</summary>
            <textarea v-model="rubric" rows="5" />
          </details>
        </template>
        <template v-else>
          <label
            >知识点<input required v-model="active.knowledge_point"
          /></label>
          <label
            >章节<select v-model="active.chapter_id">
              <option v-for="[id, t] in chapters" :value="id">{{ t }}</option>
            </select></label
          >
          <label
            >原始定义<textarea
              v-model="active.original_definition"
              rows="5"
              required
            />
          </label>
          <label
            >通俗解释<textarea
              v-model="active.simplified_explanation"
              rows="4"
              required
            />
          </label>
          <label
            >记忆方法<textarea
              v-model="active.memory_method"
              rows="2"
              required
            />
          </label>
          <div class="fields">
            <label
              >重要程度<input
                required
                type="number"
                min="1"
                max="5"
                v-model.number="active.importance_level" /></label
            ><label
              >难度<input
                required
                type="number"
                min="1"
                max="5"
                v-model.number="active.difficulty_level"
            /></label>
          </div>
        </template>
        <div class="row">
          <button class="ef-btn go">保存并发布</button
          ><button class="ef-btn" type="button" @click="original">
            核对原文</button
          ><button class="ef-btn danger" type="button" @click="remove">
            删除
          </button>
        </div>
        <div v-if="source" class="scroll">
          <p class="prose" v-for="p in source">
            P.{{ p.number }}　{{ p.content }}
          </p>
        </div>
      </form>
      <p class="muted" v-else>选择已发布内容查看或修改。人工修改会优先保留。</p>
    </div>
  </section>
  <details class="paper" v-if="!bank">
    <summary>分析版本与修改记录 · {{ history.length }}</summary>
    <div class="scroll">
      <button
        type="button"
        v-for="i in history"
        class="line"
        @click="inspect(i.id)"
      >
        V{{ i.version }} · {{ i.filename }} / {{ i.name }}
        {{ i.conflict ? '· 检测到差异' : '' }}
      </button>
    </div>
    <div v-if="snapshot" class="fields section">
      <div
        v-for="(label, key) in {
          previous: '上一版',
          original: '当时原稿',
          body: '本次结果',
          published: '当前发布',
        }"
      >
        <h3>{{ label }}</h3>
        <pre>{{ JSON.stringify(snapshot[key], null, 2) }}</pre>
      </div>
    </div>
  </details>
</template>
<style scoped>
.edit {
  display: grid;
  gap: 22px;
  grid-template-columns: minmax(0, 2fr) minmax(0, 3fr);
}
.edit > * {
  min-width: 0;
}
pre {
  white-space: pre-wrap;
  overflow: auto;
  max-height: 480px;
}
@media (max-width: 760px) {
  .edit {
    grid-template-columns: minmax(0, 1fr);
  }
  .edit > .scroll {
    max-height: 260px;
  }
}
</style>
