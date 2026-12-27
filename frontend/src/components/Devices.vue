<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { RefreshCw, ShieldCheck } from 'lucide-vue-next'
import { api, flash } from '../api'
import { date } from '../shared'

type State = 'pending' | 'approved' | 'rejected' | 'revoked'
type Device = {
  id: number
  username: string
  active: boolean
  label: string
  code: string
  state: State
  last_login: string | null
  created: string
  decided_at: string | null
}
const labels = {
  approve: '批准',
  reject: '拒绝',
  revoke: '解绑',
  restore: '重新批准',
}
const busy = ref(false)
const result = ref<{ limit: number; devices: Device[] }>()
const query = ref('')
const used = computed(() => {
  const counts = new Map<string, number>()
  for (const d of result.value?.devices || []) {
    if (d.state === 'approved')
      counts.set(d.username, (counts.get(d.username) || 0) + 1)
  }
  return counts
})
const groups = computed(() => {
  const match = query.value.toLowerCase()
  const list = (result.value?.devices || []).filter(
    (d) =>
      d.username.toLowerCase().includes(match) ||
      d.code.toLowerCase().includes(match),
  )
  return [
    { name: '待审批', items: list.filter((d) => d.state === 'pending') },
    { name: '已绑定', items: list.filter((d) => d.state === 'approved') },
    {
      name: '已拒绝和已解绑',
      items: list.filter(
        (d) => d.state === 'rejected' || d.state === 'revoked',
      ),
    },
  ]
})
async function refresh() {
  busy.value = true
  try {
    result.value = await api('/admin/devices')
  } finally {
    busy.value = false
  }
}
onMounted(refresh)
async function decide(d: Device, action: keyof typeof labels) {
  const verb = labels[action]
  const hint =
    action === 'revoke'
      ? '解绑后，该设备的登录会话会立即失效。'
      : action === 'reject'
        ? ''
        : '请先向本人核对申请码。'
  if (
    !confirm(
      verb +
        '「' +
        d.username +
        '」的设备 ' +
        d.label +
        '（' +
        d.code +
        '）？' +
        hint,
    )
  )
    return
  busy.value = true
  try {
    await api('/admin/devices/' + d.id, { action })
    flash('已' + verb + ' · ' + d.username)
  } finally {
    await refresh()
  }
}
</script>
<template>
  <section class="paper stack">
    <div class="row spread">
      <div class="grow">
        <small>// DEVICE ACCESS</small>
        <h2>设备审批</h2>
      </div>
      <button class="ef-btn" @click="refresh" :disabled="busy">
        <RefreshCw :size="16" />刷新
      </button>
    </div>
    <template v-if="result">
      <div class="row spread">
        <div class="grow">
          <div class="row">
            <ShieldCheck :size="18" /><b
              >每个普通账号最多绑定 {{ result.limit }} 台设备</b
            >
          </div>
          <p class="muted">
            请与本人核对申请码。设备密钥由浏览器保存，无需安装软件。换浏览器或清除全部站点数据后需重新申请。名额已满时，请先解绑旧设备。
          </p>
        </div>
        <input
          type="search"
          v-model.trim="query"
          class="filter"
          aria-label="搜索用户名或申请码"
          placeholder="搜索用户名或申请码"
        />
      </div>
      <section
        v-for="(group, index) in groups"
        :key="group.name"
        v-show="index < 2 || group.items.length"
      >
        <h3>{{ group.name }} · {{ group.items.length }}</h3>
        <p class="section muted" v-if="!group.items.length">
          {{
            query
              ? '没有匹配的设备'
              : index === 0
                ? '暂无申请。用户首次登录后，点击刷新查看新申请。'
                : '暂未绑定设备'
          }}
        </p>
        <article v-for="d in group.items" :key="d.id" class="section row">
          <div class="grow">
            <p>
              <b>{{ d.username }}</b>
              <span class="muted">{{ d.active ? '' : '已停用' }}</span>
            </p>
            <p class="muted">
              {{ d.label }} · 已绑 {{ used.get(d.username) || 0 }} /
              {{ result.limit }}
            </p>
          </div>
          <div class="grow">
            <p>
              申请码 <strong>{{ d.code }}</strong>
            </p>
            <p class="muted" v-if="d.state === 'pending'">
              申请于 {{ date(d.created) }}
            </p>
            <p class="muted" v-else-if="d.state === 'approved'">
              {{
                d.last_login
                  ? '上次登录 ' + date(d.last_login)
                  : '已批准，等待首次登录'
              }}
            </p>
            <p class="muted" v-else>
              {{ d.state === 'rejected' ? '已拒绝' : '已解绑' }} ·
              {{ d.decided_at && date(d.decided_at) }}
            </p>
          </div>
          <div class="row">
            <button
              v-if="d.state === 'approved'"
              class="ef-btn"
              :disabled="busy"
              @click="decide(d, 'revoke')"
            >
              解绑
            </button>
            <template v-else>
              <button
                v-if="d.state === 'pending'"
                class="ef-btn"
                :disabled="busy"
                @click="decide(d, 'reject')"
              >
                拒绝
              </button>
              <span
                v-if="(used.get(d.username) || 0) >= result.limit"
                class="muted"
                >名额已满</span
              >
              <button
                v-else
                :disabled="busy || !d.active"
                class="ef-btn"
                :class="{ go: d.state === 'pending' }"
                @click="
                  decide(d, d.state === 'pending' ? 'approve' : 'restore')
                "
              >
                {{ d.state === 'pending' ? '批准' : '重新批准' }}
              </button>
            </template>
          </div>
        </article>
      </section>
    </template>
    <p v-else class="muted">
      {{ busy ? '正在读取设备…' : '无法读取，请刷新重试。' }}
    </p>
  </section>
</template>
<style scoped>
.ef input.filter[type='search'] {
  width: min(100%, 255px);
}
strong {
  letter-spacing: 0.06em;
  user-select: all;
}
article.section {
  margin: 0;
}
h3 {
  margin-bottom: 10px;
}
@media (max-width: 650px) {
  article > .grow {
    flex-basis: 100%;
  }
  .ef input.filter[type='search'] {
    width: 100%;
  }
}
</style>
