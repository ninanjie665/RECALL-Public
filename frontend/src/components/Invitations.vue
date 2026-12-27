<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { Copy, RefreshCw, TicketPlus } from 'lucide-vue-next'
import { api, flash, error } from '../api'
import { date } from '../shared'

type Invite = {
  id: number
  username: string
  nickname?: string
  role: string
  suffix: string
  created: string
  expires: string
  used_at: string | null
  revoked_at: string | null
  status: 'pending' | 'used' | 'revoked' | 'expired'
}
const labels = {
  pending: '待注册',
  used: '已注册',
  revoked: '已撤销',
  expired: '已过期',
}
const list = ref<Invite[]>([])
const current = ref<Invite & { code: string }>()
const username = ref('')
const nickname = ref('')
const role = ref('student')
const days = ref(7)
const busy = ref(false)
const query = ref('')
const filtered = computed(() =>
  list.value.filter((i) =>
    i.username.toLowerCase().includes(query.value.toLowerCase()),
  ),
)
const link = computed(
  () => location.origin + '/register#' + (current.value?.code ?? ''),
)
const local = ['localhost', '127.0.0.1', '[::1]'].includes(location.hostname)
async function refresh() {
  busy.value = true
  try {
    list.value = await api('/admin/invitations')
    if (
      current.value &&
      !list.value.some(
        (i) => i.id === current.value?.id && i.status === 'pending',
      )
    )
      current.value = undefined
  } finally {
    busy.value = false
  }
}
onMounted(refresh)

async function createInvite() {
  if (busy.value) return
  if (
    role.value === 'admin' &&
    !confirm(
      '将邀请「' +
        username.value +
        '」成为全站管理员，可管理用户、资料和模型。确定继续？',
    )
  )
    return
  if (
    current.value &&
    !confirm('请确认已保存上一份邀请。生成新邀请后，上一份完整链接将不再显示。')
  )
    return
  error.value = ''
  busy.value = true
  try {
    current.value = await api('/admin/invitations', {
      username: username.value,
      nickname: nickname.value || null,
      days: days.value,
      role: role.value,
    })
    role.value = 'student'
    username.value = ''
    nickname.value = ''
    query.value = ''
    await refresh()
  } finally {
    busy.value = false
  }
}

async function revoke(i: Invite) {
  if (!confirm('撤销「' + i.username + '」的邀请？原链接和邀请码将立即失效。'))
    return
  busy.value = true
  try {
    await api('/admin/invitations/' + i.id + '/revoke', {})
    flash('已撤销邀请')
  } finally {
    await refresh()
  }
}
async function copy(text: string) {
  try {
    await navigator.clipboard.writeText(text)
    flash('已复制')
  } catch {
    error.value = '请选中下方链接或邀请码，手动复制。'
  }
}
</script>
<template>
  <form class="paper stack" @submit.prevent="createInvite">
    <div>
      <small>// INVITATIONS</small>
      <h2>邀请新用户</h2>
      <p class="muted">
        用户名用于登录，昵称用于欢迎语。昵称留空时显示用户名。对方只需设置密码，普通用户注册时使用的浏览器会自动绑定，后续设备需你批准。浏览器和手机
        App 共用设备名额。
      </p>
    </div>
    <label class="fit"
      >邀请身份<select v-model="role">
        <option value="student">普通用户</option>
        <option value="admin">管理员</option>
      </select></label
    >
    <p v-if="role === 'admin'" class="muted">
      管理员可直接登录，拥有全站管理权限。请仅发送给可信的人。
    </p>
    <div class="issue">
      <label
        >用户名<input
          required
          v-model.trim="username"
          maxlength="48"
          autocomplete="off"
          placeholder="例如 小林"
          name="invite-name"
      /></label>
      <label
        >昵称<input
          v-model.trim="nickname"
          maxlength="48"
          placeholder="可选，显示在首页" /></label
      ><label
        >有效期<select v-model.number="days">
          <option v-for="n in [1, 3, 7, 30]" :value="n" :key="n">
            {{ n }} 天
          </option>
        </select></label
      >
      <button class="ef-btn go" :disabled="busy">
        <TicketPlus :size="17" />生成邀请
      </button>
    </div>
    <section v-if="current" class="issued" aria-live="polite">
      <div class="row spread">
        <h3>
          {{ current.role === 'admin' ? '管理员 · ' : ''
          }}{{ current.username }} 的一次性邀请
        </h3>
        <span class="muted">{{ date(current.expires) }} 前有效</span>
      </div>
      <p>请私下发送给本人。离开本页后将无法再次查看完整链接和邀请码。</p>
      <div class="issueValue">
        <input
          aria-label="邀请链接"
          :value="link"
          readonly
          @focus="($event.target as HTMLInputElement).select()"
        />
        <button class="ef-btn go" type="button" @click="copy(link)">
          <Copy :size="15" />复制链接
        </button>
      </div>
      <div class="issueValue">
        <input
          aria-label="邀请码"
          :value="current.code"
          readonly
          @focus="($event.target as HTMLInputElement).select()"
        />
        <button class="ef-btn" type="button" @click="copy(current.code)">
          <Copy :size="15" />复制邀请码
        </button>
      </div>
      <p v-if="local" class="muted">
        当前链接仅限本机预览。给其他设备使用时，请从已部署的 HTTPS
        站点生成邀请。
      </p>
    </section>
  </form>
  <section class="paper stack">
    <div class="row spread">
      <div>
        <small>// HISTORY</small>
        <h2>邀请记录 · {{ filtered.length }}</h2>
      </div>
      <div class="row">
        <input
          class="grow"
          type="search"
          aria-label="搜索受邀人"
          placeholder="搜索受邀人"
          v-model.trim="query"
        />
        <button class="ef-btn" @click="refresh" :disabled="busy">
          <RefreshCw :size="16" />刷新
        </button>
      </div>
    </div>
    <div>
      <p class="muted" v-if="!filtered.length">
        {{
          busy
            ? '正在读取邀请…'
            : query
              ? '没有匹配的邀请'
              : '暂无邀请。每份邀请仅供一个账号使用。'
        }}
      </p>
      <article class="row section" v-for="i in filtered" :key="i.id">
        <div class="grow">
          <p>
            <b
              >{{ i.role === 'admin' ? '管理员 · ' : '' }}{{ i.username
              }}{{ i.nickname ? ' / ' + i.nickname : '' }}</b
            >
          </p>
          <p class="muted">尾号 {{ i.suffix }} · {{ date(i.created) }} 创建</p>
        </div>
        <div class="grow">
          <b>{{ labels[i.status] }}</b>
          <p class="muted">
            {{ date(i.used_at || i.revoked_at || i.expires) }}
            {{ i.used_at ? '注册' : i.revoked_at ? '撤销' : '到期' }}
          </p>
        </div>
        <button
          v-if="i.status === 'pending'"
          class="ef-btn"
          :disabled="busy"
          @click="revoke(i)"
        >
          撤销邀请
        </button>
      </article>
    </div>
  </section>
</template>
<style scoped>
.issue,
.issueValue {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr)) minmax(90px, 120px) auto;
  align-items: end;
  gap: 12px;
}
.issueValue {
  grid-template-columns: minmax(0, 1fr) auto;
  align-items: center;
}
.issue .ef-btn,
.issueValue .ef-btn {
  min-height: 45px;
}
.issued {
  padding: 18px;
  display: grid;
  grid-template-columns: minmax(0, 1fr);
  gap: 12px;
  background: var(--ef-paper);
  border-left: 3px solid var(--ef-ink);
}
.issued input {
  font-family: var(--ef-font-mono);
  font-size: 14px;
}
.issueValue button {
  min-width: 148px;
}
.issue label {
  min-width: 0;
}
.section {
  margin: 0;
}
@media (max-width: 680px) {
  .issue,
  .issueValue {
    grid-template-columns: minmax(0, 1fr);
  }
  .issued {
    padding: 14px;
  }
  .section .grow {
    flex-basis: 100%;
  }
}
</style>
