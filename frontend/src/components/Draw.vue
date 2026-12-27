<script setup lang="ts">
import { reactive, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { api, flash } from '../api'
import { langs, kinds } from '../shared'
const props = defineProps<{
  points: any[]
  subject: any
  tab: string
  chapter: string
}>()
const router = useRouter(),
  route = useRoute(),
  busy = ref(false)
const exam = props.tab === 'exam'
const data = reactive({
  subject_id: props.subject.id,
  language: props.subject.language,
  mode: exam ? 'exam' : 'practice',
  count: exam ? 20 : 5,
  minutes: 60,
  kind: '',
  chapter: props.chapter,
  chapters: [] as string[],
  smart: exam,
  include_seen: true,
  include_mistakes: true,
  weights: [30, 50, 20],
  allocations: [] as { kind: string; chapter: string; count: number }[],
  point_id: Number(route.query.point) || 0,
  focus: props.tab === 'mistakes' ? 'mistakes' : '',
  difficulty: 0,
})
const chapters = new Map(
  props.points.map((p) => [p.chapter_id, p.chapter_title]),
)
async function draw() {
  busy.value = true
  try {
    const r = await api('/exams', {
      ...data,
      allocations: data.smart ? data.allocations : [],
      chapter: data.chapters.length ? '' : data.chapter,
    })
    if (r.shortage) flash('符合条件的题目共有 ' + r.count + ' 道，已全部抽取。')
    await router.push('/exam/' + r.id)
  } finally {
    busy.value = false
  }
}
</script>
<template>
  <form class="stack paper" @submit.prevent="draw">
    <div>
      <small>// {{ exam ? 'MOCK EXAM' : 'PRACTICE' }}</small>
      <h2>
        {{ exam ? '模拟考试' : tab === 'mistakes' ? '错题复习' : '随机抽题' }}
      </h2>
    </div>
    <p class="muted" v-if="!data.kind || data.kind === 'matching'">
      匹配题按组抽取，每组计 1 题，共 5 对，每对 2 分。
    </p>
    <div class="fields">
      <label v-if="!data.smart || !data.allocations.length"
        >题目数量<input
          type="number"
          v-model.number="data.count"
          required
          min="1"
          max="100"
      /></label>
      <label v-if="exam"
        >考试时长（分钟）<input
          type="number"
          v-model.number="data.minutes"
          required
          min="1"
          max="240"
      /></label>
      <label
        >作答语言<select v-model="data.language">
          <option v-for="(v, k) in langs" :value="k">{{ v }}</option>
        </select></label
      >
      <label v-if="!data.smart || !data.allocations.length"
        >题型<select v-model="data.kind">
          <option value="">全部题型</option>
          <option v-for="(v, k) in kinds" :value="k">{{ v }}</option>
        </select></label
      >
      <label
        >章节范围<select v-model="data.chapter" @change="data.point_id = 0">
          <option value="">全部章节</option>
          <option v-for="[k, v] in chapters" :value="k">
            {{ k }} / {{ v }}
          </option>
        </select></label
      >
      <label
        >知识点<select v-model="data.point_id">
          <option :value="0">全部知识点</option>
          <option
            v-for="p in points.filter(
              (p) => !data.chapter || data.chapter === p.chapter_id,
            )"
            :value="p.id"
          >
            {{ p.knowledge_point }}
          </option>
        </select></label
      >
      <label
        >专项筛选<select v-model="data.focus">
          <option value="">全科随机</option>
          <option value="important">重点</option>
          <option value="difficult">难点</option>
          <option value="weak">未掌握或到期</option>
          <option value="mistakes">历史错题</option>
        </select></label
      >
      <label
        >难度<select v-model.number="data.difficulty">
          <option :value="0">不限难度</option>
          <option v-for="i in 5" :value="i">{{ i }} / 5</option>
        </select></label
      >
    </div>
    <details>
      <summary>多章节抽题 · {{ data.chapters.length || '全部' }}</summary>
      <p class="muted">勾选后以此范围为准。</p>
      <div class="fields section">
        <label v-for="[id, t] in chapters" class="row"
          ><input type="checkbox" v-model="data.chapters" :value="id" />{{
            t
          }}</label
        >
      </div>
    </details>
    <div class="row">
      <label class="row"
        ><input type="checkbox" v-model="data.smart" />智能组卷</label
      >
      <label class="row"
        ><input
          type="checkbox"
          v-model="data.include_seen"
        />包含已做题目</label
      >
      <label class="row"
        ><input
          type="checkbox"
          v-model="data.include_mistakes"
        />包含历史错题</label
      >
    </div>
    <section class="stack section" v-if="data.smart">
      <h3>试卷结构</h3>
      <p class="muted">
        选择题库范围后，可按章节、题型分配题量。系统会尽量按权重覆盖不同难度与知识点。
      </p>
      <div class="fields">
        <label v-for="(v, i) in ['基础 1–2', '中等 3', '较难 4–5']"
          >{{ v }} · 权重<input
            type="number"
            required
            min="0"
            max="100"
            v-model.number="data.weights[i]"
        /></label>
      </div>
      <div class="row" v-for="(r, i) in data.allocations">
        <select class="grow" aria-label="分组章节" v-model="r.chapter">
          <option value="">不限章节</option>
          <option v-for="[id, t] in chapters" :value="id">{{ t }}</option>
        </select>
        <select class="grow" aria-label="分组题型" v-model="r.kind">
          <option value="">全部题型</option>
          <option value="subjective">主观题</option>
          <option value="objective">客观题</option>
          <option v-for="(t, k) in kinds" :value="k">{{ t }}</option>
        </select>
        <input
          class="grow"
          type="number"
          required
          min="1"
          max="100"
          aria-label="分组数量"
          v-model.number="r.count"
        />
        <button
          type="button"
          class="ef-btn"
          @click="data.allocations.splice(i, 1)"
        >
          移除
        </button>
      </div>
      <div class="row">
        <button
          class="ef-btn"
          type="button"
          @click="
            data.allocations.push({
              chapter: data.chapter,
              kind: data.kind,
              count: 1,
            })
          "
        >
          添加题量分组
        </button>
        <b v-if="data.allocations.length"
          >合计 {{ data.allocations.reduce((s, r) => s + r.count, 0) }} 道</b
        >
      </div>
    </section>
    <p class="muted">
      随机抽题会提示可用题量。智能组卷按设置分配，题量不足请调整条件。{{
        exam ? '开始后按服务器时间计时，离开页面不会暂停。' : ''
      }}
    </p>
    <div>
      <button class="ef-btn go" :disabled="busy">
        {{ exam ? '开始考试' : '开始练习' }}
      </button>
    </div>
  </form>
</template>
