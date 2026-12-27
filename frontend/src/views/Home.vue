<script setup lang="ts">
import { onMounted, ref, computed } from 'vue'
import { ArrowUpRight, ArrowRight, History } from 'lucide-vue-next'
import { api, useStore, flash } from '../api'
import Cartridge from '../components/Cartridge.vue'
const store = useStore(),
  stats = ref<any>(),
  recent = computed(() =>
    store.subjects.find((s) => s.id === store.user.recent),
  )
const due = computed(
  () => stats.value?.progress.filter((x: any) => x.ready).length || 0,
)
const picker = ref<HTMLDialogElement>()
const available = ref<any[]>([])
const busy = ref(false)
const added = (id: number) => store.subjects.some((s) => s.id === id)
const counts = (id: number) =>
  stats.value?.subjects.find((s: any) => s.id === id)
async function openList() {
  available.value = await api('/catalog')
  picker.value?.showModal()
}
async function manage(s: any) {
  if (busy.value) return
  const add = !added(s.id)
  busy.value = true
  try {
    await api(
      '/subjects/' + s.id + '/enrollment?added=' + add,
      undefined,
      'put',
    )
    await store.load()
    if (!add && store.user.recent === s.id) store.user.recent = null
    stats.value = await api('/records')
    flash(add ? '课程已添加' : '已从个人列表移除，学习记录已保留')
  } finally {
    busy.value = false
  }
}
onMounted(async () => {
  await store.load()
  stats.value = await api('/records')
})
</script>
<template>
  <div class="home-title row spread">
    <div>
      <small>// REVIEW OVERVIEW</small>
      <h1>READY TO RE:CALL?</h1>
      <p class="welcome">
        欢迎，<bdi>{{ store.user?.nickname || store.user?.username }}</bdi>
      </p>
    </div>
    <div class="row metric">
      <div>
        <small>练习次数</small
        ><strong>{{
          stats?.progress.reduce((s: number, x: any) => s + x.attempts, 0) || 0
        }}</strong>
        次
      </div>
      <RouterLink to="/records?tab=progress"
        ><small>待复习</small><strong>{{ due }}</strong> 项</RouterLink
      >
      <RouterLink to="/records?tab=mistakes"
        ><small>错题记录</small
        ><strong>{{ stats?.mistakes.length || 0 }}</strong> 条</RouterLink
      >
    </div>
  </div>
  <div class="row spread course-actions">
    <small>// MY COURSES　{{ store.subjects.length }}</small
    ><button class="ef-btn" @click="openList">＋ 添加课程</button>
  </div>
  <dialog ref="picker" class="paper" aria-label="我的课程">
    <div class="row spread">
      <h2>我的课程</h2>
      <button class="ef-btn" @click="picker?.close()">完成</button>
    </div>
    <p class="muted">移除只影响个人列表，学习记录会保留。</p>
    <p v-if="!available.length">暂无可添加的课程。</p>
    <div class="row spread option" v-for="s in available" :key="s.id">
      <div class="grow">
        <b>{{ s.name }}</b><small>{{ s.english }}</small>
      </div>
      <button
        class="ef-btn"
        :class="{ go: !added(s.id) }"
        :disabled="busy"
        @click="manage(s)"
      >
        {{ added(s.id) ? '移除' : '添加' }}
      </button>
    </div>
  </dialog>
  <div class="paper empty-shelf" v-if="!store.subjects.length">
    <Cartridge :variant="7" aria-hidden="true" />
    <div>
      <small>// MY COURSES</small>
      <h2>还没有个人课程</h2>
      <button class="ef-btn go" @click="openList">
        添加第一门课程 <ArrowRight :size="18" />
      </button>
    </div>
  </div>
  <section
    v-else
    class="courses"
    :class="{ original: store.subjects.length === 3 }"
  >
    <RouterLink
      class="course"
      v-for="s in store.subjects"
      :key="s.id"
      :to="'/subject/' + s.id"
    >
      <div class="row spread">
        <span class="serial"
          ><span aria-hidden="true">COURSE</span
          >{{ String(s.id).padStart(2, '0') }}</span
        ><span class="meta">{{
          ({ en: '英文作答', zh: '中文作答', both: '双语辅助' } as any)[
            s.language
          ]
        }}</span>
      </div>
      <Cartridge :variant="s.icon" diagram />
      <div class="caption">
        <small>// {{ s.english }}</small>
        <h2>{{ s.name }}</h2>
        <div class="course-data">
          <span
            ><b>{{ counts(s.id)?.points ?? 0 }}</b> 知识点</span
          >
          <span
            ><b>{{ counts(s.id)?.questions ?? 0 }}</b> 道题</span
          >
        </div>
        <div class="jump"><ArrowUpRight :size="23" /></div>
      </div>
    </RouterLink>
  </section>
  <div class="recent row spread">
    <div class="row">
      <RouterLink to="/memories" class="ef-btn">个人记忆库</RouterLink
      ><History :size="19" /><b>最近使用</b><i class="sep"></i
      >{{ recent?.name || '尚未进入科目' }}
    </div>
    <RouterLink v-if="recent" :to="'/subject/' + recent.id" class="ef-btn go"
      >继续复习 <ArrowRight :size="18"
    /></RouterLink>
  </div>
</template>
<style scoped>
.ef .welcome {
  margin-top: 6px;
  font-size: 16px;
  color: var(--ef-ink-2);
  max-width: min(100%, 32em);
  overflow-wrap: anywhere;
}
.welcome bdi {
  color: var(--ef-ink);
  font-weight: 700;
}
.home-title > div:first-child {
  min-width: 0;
}

.ef .home-title h1 {
  font-family: var(--ef-font-ui);
  font-weight: 850;
  font-stretch: 125%;
  letter-spacing: -0.045em;
  font-size: clamp(34px, 4.55vw, 72px);
  line-height: 1.12;
  margin: 7px 0;
}
.course-actions {
  margin-bottom: 12px;
}
dialog.paper {
  width: min(520px, 92vw);
  margin: auto;
  color: var(--ef-ink);
  max-height: 80vh;
  overflow: auto;
}
dialog::backdrop {
  background: #171a1560;
}
.option {
  padding: 12px 0;
  border-top: 1px solid var(--ef-rule);
}
.option .grow,
.course,
.caption {
  min-width: 0;
  overflow-wrap: anywhere;
}
@media (min-width: 761px) {
  .courses:not(.original) {
    grid-template-columns: repeat(auto-fill, minmax(min(335px, 100%), 1fr));
  }
}
@media (max-width: 760px) {
  .ef .home-title h1 {
    font-size: clamp(22px, 7.5vw, 48px);
  }
}
.home-title {
  margin: 12px 0 18px;
  align-items: end;
}
.metric {
  gap: 0;
}
.metric > * {
  padding: 0 clamp(16px, 3vw, 48px);
  border-left: 1px solid var(--ef-rule);
  font-size: 13px;
}
.metric strong {
  font-size: 34px;
  line-height: 1.05;
  margin-right: 4px;
  font-stretch: 115%;
}
.courses {
  display: grid;
  grid-template-columns: 1.22fr 1fr 1fr;
  gap: 16px;
}
.course {
  position: relative;
  isolation: isolate;
  display: flex;
  flex-direction: column;
  justify-content: space-between;
  background: var(--ef-panel);
  padding: 22px 26px 28px;
  clip-path: polygon(
    0 0,
    100% 0,
    100% calc(100% - 22px),
    calc(100% - 22px) 100%,
    0 100%
  );
  border-top: 3px solid;
}
.course:first-child {
  background: #e2e5db;
}
.course .device {
  display: block;
  width: 100%;
  margin: 0 auto;
  max-height: clamp(210px, 22vw, 315px);
  transition: transform 0.32s var(--ef-snap);
}
.course:hover .device {
  transform: translateY(-8px);
}
.serial {
  font: 800 31px/1 var(--ef-font-ui);
  font-stretch: 125%;
  letter-spacing: -0.04em;
  color: var(--ef-paper);
  background: var(--ef-ink);
  display: inline-flex;
  align-items: center;
  gap: 12px;
  padding: 5px 16px 5px 10px;
  clip-path: var(--cut);
}
.serial span {
  font-size: 10px;
  letter-spacing: 0.13em;
  border-right: 1px solid #818479;
  padding: 6px 10px 6px 0;
  color: var(--ef-signal);
}
.caption {
  position: relative;
  border-top: 1px solid #bdc1b5;
  padding-top: 18px;
  padding-right: 42px;
}
.caption h2 {
  font-size: clamp(21px, 2vw, 32px);
  margin: 3px 0 8px;
}
.jump {
  position: absolute;
  bottom: 0;
  right: 0;
  background: var(--ef-chip);
  height: 44px;
  width: 44px;
  display: grid;
  place-items: center;
  clip-path: var(--cut);
}
.course:first-child .jump,
.course:hover .jump {
  background: var(--ef-signal);
}
.recent {
  margin-top: 26px;
  padding: 16px 0;
  border-block: 1px solid var(--ef-rule);
}
@media (max-width: 950px) {
  .course {
    padding: 15px;
  }
  .courses {
    gap: 9px;
  }
  .caption {
    padding-right: 0;
  }
  .jump {
    top: 6px;
  }
  .caption .course-data {
    font-size: 12px;
  }
}
@media (max-width: 760px) {
  .home-title {
    margin: 3px 0 18px;
    gap: 22px;
  }
  .metric {
    width: 100%;
    justify-content: space-between;
  }
  .metric > * {
    padding: 0 18px;
  }
  .metric > *:first-child {
    border: 0;
    padding-left: 0;
  }
  .metric strong {
    font-size: 27px;
  }
  .courses {
    grid-template-columns: 1fr;
    gap: 12px;
  }
  .course {
    display: grid;
    grid-template-columns: 1.15fr 1fr;
    padding: 16px;
    align-items: center;
  }
  .course .device {
    grid-column: 2;
    grid-row: 1/3;
  }
  .course > .row {
    justify-content: start;
  }
  .serial {
    font-size: 21px;
    padding: 4px 10px 4px 6px;
  }
  .caption {
    border: 0;
    padding-top: 16px;
  }
  .jump {
    width: 30px;
    height: 30px;
    right: -84%;
    top: auto;
    bottom: -6px;
  }
  .caption h2 {
    font-size: 21px;
  }
  .recent {
    margin-top: 18px;
  }
}

.empty-shelf {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: clamp(12px, 3vw, 40px);
}
.empty-shelf svg.device {
  width: min(26vw, 220px);
}
.empty-shelf h2 {
  margin-bottom: 16px;
}
.course-data {
  display: flex;
  align-items: baseline;
  flex-wrap: wrap;
  gap: 3px 14px;
  font-size: 13px;
  color: var(--ef-ink-2);
}
.course-data b {
  font: 750 18px var(--ef-font-ui);
  font-stretch: 115%;
  color: var(--ef-ink);
}
.course .meta {
  font-size: 13px;
  font-weight: 600;
}
@media (max-width: 950px) {
  .serial span {
    display: none;
  }
  .course-data {
    gap: 2px 8px;
  }
  .course-data b {
    font-size: 15px;
  }
  .course .meta {
    font-size: 12px;
  }
}
@media (min-width: 761px) {
  .course .caption {
    padding-right: 0;
  }
  .course-data {
    padding-right: 50px;
  }
  .course .caption h2 {
    font-size: clamp(19px, 1.62vw, 27px);
    margin: 4px 0 12px;
  }
  .course .jump {
    top: auto;
    bottom: 0;
  }
}
</style>
