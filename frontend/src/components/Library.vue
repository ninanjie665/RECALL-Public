<script setup lang="ts">
import { ref, onMounted, onBeforeUnmount } from 'vue'
import { api, flash } from '../api'
import { states, date } from '../shared'
const issues = ref<any[]>([])
async function retry(i: any) {
  let correction
  try {
    correction = JSON.parse(i.edit)
  } catch {
    flash('请修正 JSON 格式')
    return
  }
  await api('/admin/issues/' + i.id + '/retry', { correction })
  await refresh()
}
const props = defineProps<{ sid: number }>(),
  sources = ref<any[]>([]),
  jobs = ref<any[]>([]),
  files = ref<HTMLInputElement>(),
  key = ref(''),
  busy = ref(false),
  pages = ref<any[]>([]),
  active = ref(0)
let timer = 0,
  live = true
async function refresh() {
  clearTimeout(timer)
  const all = await api('/admin/jobs')
  issues.value = (await api('/admin/issues/' + props.sid)).map((i: any) => ({
    ...i,
    edit:
      issues.value.find((old) => old.id === i.id)?.edit ??
      JSON.stringify(i.payload, null, 2),
  }))
  sources.value = await api('/subjects/' + props.sid + '/sources')
  jobs.value = all.filter((j: any) =>
    sources.value.some((s) => s.id === j.source_id),
  )
  if (live && jobs.value.some((j) => ['queued', 'running'].includes(j.state)))
    timer = window.setTimeout(refresh, 1500)
}
onMounted(refresh)
onBeforeUnmount(() => {
  live = false
  clearTimeout(timer)
})
async function upload() {
  if (!files.value?.files?.length) return
  busy.value = true
  try {
    let n = 0
    for (const file of files.value.files) {
      const data = new FormData()
      data.append('subject_id', String(props.sid))
      data.append('file', file)
      data.append('file_key', key.value)
      const r = await api('/admin/upload', data)
      if (!r.duplicate) n++
    }
    flash(
      '已接收 ' + n + ' 份，跳过重复 ' + (files.value.files.length - n) + ' 份',
    )
    files.value.value = ''
    key.value = ''
  } finally {
    busy.value = false
    await refresh()
  }
}
async function action(id: number, kind: string) {
  if (
    kind === 'delete' &&
    !confirm('归档原件并移除原文索引？已发布知识和历史答题会保留。')
  )
    return
  if (kind === 'delete') await api('/admin/sources/' + id, undefined, 'delete')
  else await api('/admin/sources/' + id + '/' + kind, {})
  await refresh()
}
async function toggle(id: number) {
  if (active.value === id) {
    active.value = 0
    return
  }
  pages.value = await api('/sources/' + id + '/pages')
  active.value = id
}
</script>
<template>
  <form class="stack paper" @submit.prevent="upload">
    <div>
      <small>// IMPORT</small>
      <h2>导入资料</h2>
    </div>
    <div class="fields">
      <label
        >选择文件，可多选<input
          type="file"
          multiple
          required
          ref="files"
          accept=".doc,.docx,.ppt,.pptx,.pdf,.txt,.md,.markdown,.json,.png,.jpg,.jpeg,.bmp,.webp,.tif,.tiff"
      /></label>
      <label
        >资料标识（更新时填原标识）<input
          v-model.trim="key"
          placeholder="默认使用文件名"
          maxlength="240"
      /></label>
    </div>
    <p class="muted">
      支持 Codex JSON、带 recall 代码块的 Markdown 及原始文档、图片。单份上限 40
      MB。系统自动识别章节和题型，校验后直接发布。未配置模型时使用本地规则。
    </p>
    <div>
      <button class="ef-btn go" :disabled="busy">
        {{ busy ? '正在上传…' : '上传并自动发布' }}
      </button>
    </div>
  </form>
  <section class="paper">
    <div class="row spread">
      <h2>处理任务 / {{ jobs.length }}</h2>
      <button class="ef-btn small" @click="refresh">刷新</button>
    </div>
    <div class="scroll">
      <div v-for="j in jobs" class="section">
        <div class="row spread">
          <b
            >#{{ j.id }}　{{
              sources.find((s) => s.id === j.source_id)?.key
            }}</b
          ><span class="ef-state"
            >{{
              (
                {
                  parse: '解析导入',
                  analyse: 'AI 分析',
                  embed: '生成向量',
                } as any
              )[j.kind]
            }}
            / {{ states[j.state] }}　{{ j.progress }}%</span
          >
        </div>
        <p v-if="j.result.published != null" class="muted">
          发布 {{ j.result.published }} 组 / 题目 {{ j.result.questions }} 道 /
          冲突 {{ j.result.conflicts }} / 重复
          {{ j.result.duplicates }}
        </p>
        <p v-if="j.result.issues" class="muted">
          {{ j.result.issues }} 项处理异常，可在下方单独重试
        </p>
        <div v-if="j.state === 'failed'" class="row">
          <span>{{ j.detail }}</span><button
            v-if="j.kind !== 'retry'"
            class="ef-btn small"
            @click="action(j.source_id, j.kind)"
          >
            重试
          </button>
        </div>
      </div>
    </div>
  </section>
  <section class="paper" v-if="issues.length">
    <h2>异常日志 · {{ issues.length }}</h2>
    <details v-for="i in issues" :key="i.id" class="section">
      <summary>
        {{ sources.find((s) => s.id === i.source_id)?.name }} · P.{{ i.page }} /
        {{ i.detail }}
      </summary>
      <textarea
        :readonly="i.kind === 'embed'"
        v-model="i.edit"
        rows="9"
        aria-label="重试内容"
      />
      <button class="ef-btn" @click="retry(i)">单独重试</button>
    </details>
  </section>
  <section class="paper">
    <h2>文件与版本</h2>
    <div v-for="s in sources" class="section stack">
      <div>
        <small
          >V{{ s.version }} / {{ states[s.state] }} / {{ date(s.created) }} /
          {{ s.current ? '当前' : '历史或未完成' }}</small
        >
        <h3>{{ s.key }}</h3>
        <p v-if="s.affected.length" class="muted">
          关联知识点 / {{ s.affected.join('、') }}
        </p>
      </div>
      <div class="row">
        <a class="ef-btn small" :href="'/api/sources/' + s.id + '/file'"
          >下载原件</a
        ><button class="ef-btn small" @click="toggle(s.id)">
          {{ active === s.id ? '收起' : '解析文本' }}
        </button>
        <button
          v-for="[k, v] in [
            ['parse', '重新解析或导入'],
            ['embed', '更新向量'],
            ['analyse', '重新分析'],
          ]"
          class="ef-btn small"
          :class="{ go: k === 'analyse' }"
          @click="action(s.id, k)"
        >
          {{ v }}
        </button>
        <button class="ef-btn small danger" @click="action(s.id, 'delete')">
          删除
        </button>
      </div>
      <div v-if="active === s.id" class="scroll">
        <div v-for="p in pages">
          <small>PAGE {{ p.number }}</small>
          <p class="prose">{{ p.content }}</p>
        </div>
      </div>
    </div>
  </section>
</template>
