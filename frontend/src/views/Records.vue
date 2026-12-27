<script setup lang="ts">
import { ref, onMounted, computed } from 'vue'
import { useRoute } from 'vue-router'
import { api, useStore } from '../api'
import SaveQuestion from '../components/SaveQuestion.vue'
import { useFavorites } from '../favorites'
const stars = useFavorites()
import { modes, date, status } from '../shared'
const store = useStore(),
  route = useRoute(),
  data = ref<any>(),
  sid = ref(0),
  tab = ref(String(route.query.tab || 'exams'))
const names: Record<string, string> = {
  exams: '答题历史',
  mistakes: '错题本',
  progress: '掌握情况',
  cards: '记忆卡片',
}
onMounted(async () => (data.value = await api('/records')))
const rows = computed(
  () =>
    data.value?.[tab.value]?.filter(
      (r: any) => !sid.value || r.subject_id === sid.value,
    ) || [],
)
</script>
<template>
  <div class="stack">
    <div class="row spread">
      <div>
        <small>// MY RECORDS</small>
        <h1>个人记录</h1>
        <RouterLink to="/memories" class="ef-btn">个人记忆库 ↗</RouterLink>
      </div>
      <select class="fit" aria-label="筛选科目" v-model="sid">
        <option :value="0">全部科目</option>
        <option v-for="s in store.subjects" :value="s.id">{{ s.name }}</option>
      </select>
    </div>
    <div class="row">
      <button
        class="ef-chip"
        v-for="(v, k) in names"
        :aria-pressed="tab === k"
        @click="tab = String(k)"
      >
        {{ v }}
      </button>
    </div>
    <section class="paper">
      <div class="row spread">
        <h2>{{ names[tab] }}</h2>
        <b>{{ rows.length }} 条</b>
      </div>
      <p class="ef-empty" v-if="!rows.length">
        完成记忆训练或提交试卷后，这里将显示你的{{ names[tab] }}。
      </p>
      <div class="section row spread" v-for="r in rows">
        <div class="grow">
          <small
            >{{
              store.subjects.find((s) => s.id === r.subject_id)?.name
            }}　/　{{ tab === 'exams' ? date(r.created) : r.name }}</small
          >
          <h3>{{ r.question || r.name || modes[r.mode] }}</h3>
          <p v-if="tab === 'mistakes'">
            作答 / {{ r.value || '未作答' }}　{{ r.score }} 分
          </p>
          <p v-if="tab === 'progress'">
            掌握 {{ r.correct }} / {{ r.attempts }}　{{
              r.ready ? '待复习' : '下次复习 ' + date(r.due)
            }}
          </p>
          <p v-if="tab === 'cards'">
            {{ r.known ? '已掌握' : '需复习' }}　{{ r.missing.join(' / ') }}
          </p>
        </div>
        <SaveQuestion
          v-if="r.question_id"
          :state="stars"
          :qid="r.question_id"
        />
        <RouterLink
          v-if="tab === 'exams' || tab === 'mistakes'"
          :to="'/exam/' + (r.exam_id || r.id)"
          class="ef-btn"
          >{{ tab === 'exams' ? status(r) : '查看解析' }}</RouterLink
        >
        <RouterLink
          v-if="tab !== 'exams'"
          :to="
            '/subject/' +
            r.subject_id +
            (tab === 'mistakes' && r.value
              ? '?tab=mistakes&'
              : '?tab=subjective&') +
            (r.question_id ? 'q=' + r.question_id : 'point=' + r.point_id)
          "
          class="ef-btn go"
          >重新练习</RouterLink
        >
      </div>
    </section>
  </div>
</template>
