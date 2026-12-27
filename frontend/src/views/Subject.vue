<script setup lang="ts">
import { ref, onMounted, computed, watch, nextTick } from 'vue'
import { useRoute } from 'vue-router'
import { api, useStore } from '../api'
import Favorites from '../components/Favorites.vue'
import StudyDesk from '../components/StudyDesk.vue'
import Materials from '../components/Materials.vue'
import ChapterReader from '../components/ChapterReader.vue'
import Draw from '../components/Draw.vue'
import {
  BookOpen,
  Files,
  Layers3,
  Star,
  Timer,
  RotateCcw,
} from 'lucide-vue-next'
const route = useRoute(),
  store = useStore(),
  sid = Number(route.params.id)
const subject = ref<any>(store.subjects.find((s) => s.id === sid))
const nav = [
  ['points', '知识点', BookOpen],
  ['objective', '客观题', Layers3],
  ['subjective', '主观题', BookOpen],
  ['exam', '模拟考试', Timer],
  ['mistakes', '错题集', RotateCcw],
  ['favorites', '我的收藏', Star],
  ['sources', '原始资料', Files],
] as const
const tab = computed(() => {
  const value = String(route.query.tab || 'points')
  if (value === 'memory') return route.query.q ? 'subjective' : 'points'
  return value === 'practice' ? 'objective' : value
})
const chapter = ref(String(route.query.chapter || ''))
const points = ref<any[]>(),
  records = ref<any>()
watch(
  tab,
  async () => {
    await nextTick()
    const rail = document.querySelector<HTMLElement>('.rail.chapters')
    const active = rail?.querySelector<HTMLElement>('.selected')
    if (rail && active && rail.scrollWidth > rail.clientWidth) {
      rail.scrollLeft +=
        active.getBoundingClientRect().left -
        rail.getBoundingClientRect().left -
        (rail.clientWidth - active.clientWidth) / 2
    }
  },
  { immediate: true },
)
onMounted(async () => {
  if (!subject.value)
    subject.value = (await api('/catalog')).find((s: any) => s.id === sid)
  if (!subject.value) return
  store.user.recent = sid
  await api('/subjects/' + sid + '/visit', {})
  ;[points.value, records.value] = await Promise.all([
    api('/subjects/' + sid + '/points'),
    api('/records'),
  ])
})
</script>
<template>
  <div
    v-if="subject"
    class="stack course"
    :class="{ practice: tab === 'objective' || tab === 'mistakes' }"
  >
    <div class="course-head">
      <div class="course-tools">
        <div class="row spread subject-info">
          <div>
            <small
              >// {{ String(sid).padStart(2, '0') }}　/　{{
                subject.english
              }}</small
            >
            <h1>{{ subject.name }}</h1>
          </div>
          <select
            class="fit"
            aria-label="切换科目"
            :value="sid"
            @change="
              $router.push(
                '/subject/' + ($event.target as HTMLSelectElement).value,
              )
            "
          >
            <option
              v-if="!store.subjects.some((s) => s.id === sid)"
              :value="sid"
            >
              {{ subject.name }}
            </option>
            <option v-for="s in store.subjects" :value="s.id">
              {{ s.name }}
            </option>
          </select>
        </div>
        <div class="row spread selectors">
          <select
            class="fit"
            v-if="points && tab !== 'points'"
            v-model="chapter"
            aria-label="章节目录"
          >
            <option value="">全部章节</option>
            <option
              v-for="[id, title] in new Map(
                points.map((p) => [p.chapter_id, p.chapter_title]),
              )"
              :value="id"
            >
              {{
                /^CSDA-\d+$/.test(String(id))
                  ? '第 ' + Number(String(id).split('-')[1]) + ' 章 · '
                  : ''
              }}{{ title }}
            </option>
          </select>
          <RouterLink class="ef-btn" to="/memories" aria-label="个人记忆库"
            ><span class="long-label">个人记忆库 ↗</span
            ><span class="short-label">记忆库</span></RouterLink
          >
          <div id="assistant-switch"></div>
        </div>
      </div>
      <nav class="rail chapters" aria-label="课程导航">
        <RouterLink
          v-for="([id, name, icon], i) in nav"
          :key="id"
          :to="{
            path: '/subject/' + sid,
            query: { tab: id, chapter: chapter || undefined },
          }"
          :class="{ selected: tab === id }"
          :aria-current="tab === id ? 'page' : 'false'"
          ><span class="section-no" aria-hidden="true">{{
            String(i + 1).padStart(2, '0')
          }}</span
          ><component :is="icon" :size="17" />{{ name }}</RouterLink
        >
      </nav>
    </div>
    <Materials
      v-if="tab === 'sources'"
      :sid="sid"
      :chapter="chapter"
      :key="chapter"
    />
    <p class="paper" v-else-if="!points || !records">正在读取科目内容…</p>
    <p v-else-if="!points.length" class="paper">
      暂无内容。资料上传并解析完成后将在这里自动显示。
    </p>
    <ChapterReader
      v-else-if="tab === 'points'"
      :points="points"
      :sid="sid"
      :chapter="chapter"
      @chapter="chapter = $event"
    />
    <Favorites v-else-if="tab === 'favorites'" :sid="sid" :chapter="chapter" />
    <StudyDesk
      v-else-if="['objective', 'subjective', 'mistakes'].includes(tab)"
      :key="tab"
      :tab="tab"
      :sid="sid"
      :points="points"
      :records="records"
      :chapter="chapter"
    />
    <Draw
      v-else
      :key="tab + chapter"
      :points="points"
      :subject="subject"
      :tab="tab"
      :chapter="chapter"
    />
  </div>
  <p v-else>找不到这门科目。</p>
</template>
<style scoped>
.short-label {
  display: none;
}
@media (max-width: 760px) {
  .short-label {
    display: inline;
  }
  .long-label {
    display: none;
  }
}
.rail.chapters {
  display: flex;
  flex-wrap: wrap;
  gap: 1px;
  padding: 0;
  position: static;
}
.rail.chapters a {
  position: relative;
  min-height: 42px;
  padding: 8px 14px;
  gap: 7px;
  white-space: nowrap;
}
.rail.chapters a:focus-visible {
  outline: 2px solid var(--ef-ink);
  outline-offset: -2px;
}
.rail.chapters .selected::after {
  content: '';
  position: absolute;
  inset: auto 8% 0;
  height: 5px;
  background: var(--ef-signal);
  clip-path: polygon(0 0, 100% 0, calc(100% - 5px) 100%, 0 100%);
  pointer-events: none;
}
@media (prefers-reduced-motion: no-preference) {
  .rail.chapters .selected::after {
    transform-origin: left;
    animation: reveal-tab 160ms var(--ef-snap);
  }
}
@keyframes reveal-tab {
  from {
    transform: scaleX(0.1);
  }
}
@media (max-width: 760px) {
  .ef .rail.chapters {
    display: flex;
    flex-wrap: nowrap;
    overflow-x: auto;
    scrollbar-width: thin;
    scroll-padding: 6px;
  }
  .rail.chapters a {
    flex-shrink: 0;
    font-size: 13px;
    padding: 6px 10px;
    justify-content: center;
    min-height: 44px;
  }
  .rail.chapters svg {
    display: none;
  }
}
</style>
