<script setup lang="ts">
import { ref, onMounted } from 'vue'
import { api, downloadOriginal } from '../api'
import { Download, Search } from 'lucide-vue-next'
const props = defineProps<{ sid: number; chapter: string }>()
const sources = ref<any[]>([]),
  q = ref(''),
  mode = ref('hybrid'),
  hits = ref<any[]>(),
  busy = ref(false),
  pages = ref<any[]>([]),
  opened = ref(0)
onMounted(
  async () =>
    (sources.value = (await api('/subjects/' + props.sid + '/sources')).filter(
      (s: any) => s.kind === 'raw' && s.current,
    )),
)
async function search() {
  if (!q.value.trim()) return
  busy.value = true
  try {
    const base = '/subjects/' + props.sid
    hits.value = await api(
      base +
        '/search?q=' +
        encodeURIComponent(q.value) +
        '&mode=' +
        mode.value +
        '&chapter=' +
        encodeURIComponent(props.chapter),
    )
  } finally {
    busy.value = false
  }
}
async function open(id: number) {
  if (opened.value === id) {
    opened.value = 0
    return
  }
  pages.value = await api('/sources/' + id + '/pages')
  opened.value = id
}
</script>
<template>
  <div class="stack materials">
    <section class="paper stack">
      <div>
        <small>// SOURCE SEARCH</small>
        <h2>资料检索</h2>
      </div>
      <form class="row" @submit.prevent="search()">
        <input
          style="flex: 1; min-width: min(100%, 220px)"
          type="search"
          aria-label="检索原文"
          maxlength="250"
          required
          placeholder="输入关键词"
          v-model="q"
        />
        <select class="fit" aria-label="检索方式" v-model="mode">
          <option value="hybrid">混合检索</option>
          <option value="keyword">关键词</option>
          <option value="vector">向量</option>
        </select>
        <button class="ef-btn" :disabled="busy">
          <Search :size="16" />检索
        </button>
      </form>
      <p v-if="busy">正在查询当前科目的资料…</p>
      <p v-if="hits && !hits.length" class="muted">
        未找到依据，试试原文中的术语。
      </p>
      <div v-for="h in hits" class="section">
        <b>{{ h.filename }} / {{ h.section }} / P.{{ h.page }}</b>
        <p class="prose">{{ h.content }}</p>
      </div>
    </section>
    <section class="paper">
      <small>// ORIGINAL FILES　/　{{ sources.length }}</small>
      <h2>原始资料</h2>
      <p class="ef-empty" v-if="!sources.length">
        上传并解析后的原始资料会显示在这里。
      </p>
      <div class="section" v-for="s in sources">
        <div class="row spread">
          <b>{{ s.key }} / V{{ s.version }}</b>
          <div class="row">
            <button class="ef-btn small" @click="open(s.id)">
              {{ opened === s.id ? '收起' : '解析文本' }}</button><button
              class="ef-btn small"
              type="button"
              @click="downloadOriginal(s.id, s.name || s.key)"
            >
              <Download :size="16" />原件
            </button>
          </div>
        </div>
        <div v-if="opened === s.id" class="source-pages">
          <div v-for="p in pages">
            <small>PAGE {{ p.number }}</small>
            <p class="prose">{{ p.content }}</p>
          </div>
        </div>
      </div>
    </section>
  </div>
</template>
