<script setup lang="ts">
import Cartridge from '../components/Cartridge.vue'
import { ref } from 'vue'
import { useRouter } from 'vue-router'
import {
  ArrowRight,
  UserRound,
  LockKeyhole,
  Eye,
  EyeOff,
  ShieldCheck,
} from 'lucide-vue-next'
import { useStore, api, error } from '../api'
const store = useStore(),
  router = useRouter(),
  busy = ref(false),
  show = ref(false),
  username = ref(''),
  password = ref('')
const device = ref<{ status: string; code: string; label: string }>()
const deviceTitle: Record<string, string> = {
  pending: '等待管理员批准',
  rejected: '申请已被拒绝',
  revoked: '此设备已解绑',
}
async function login() {
  busy.value = true
  error.value = ''
  try {
    const result = await api('/login', {
      username: username.value,
      password: password.value,
    })
    if (result.status === 'pending') {
      device.value = result
      password.value = ''
      show.value = false
      return
    }
    store.user = result
    await store.load()
    const next = router.currentRoute.value.query.next
    const target =
      typeof next === 'string' &&
      /^\/(?:subject\/\d+|exam\/\d+|records|admin|memories)(?:\?|$)/.test(next)
        ? next
        : '/'
    await router.replace(target)
  } catch (e: any) {
    const data = e.response?.data
    if (data?.code && ['rejected', 'revoked'].includes(data.status)) {
      error.value = ''
      device.value = data
      password.value = ''
      show.value = false
    } else throw e
  } finally {
    busy.value = false
  }
}
</script>
<template>
  <section class="login">
    <div class="visual"><Cartridge /></div>
    <form class="paper stack" @submit.prevent="login">
      <div>
        <small>// SIGN IN</small>
        <h1>账号登录</h1>
        <p v-if="!device" class="muted">登录 RE:CALL 智能考试复习系统</p>
      </div>
      <div v-if="device" class="binding" role="status">
        <h3>{{ deviceTitle[device.status] }}</h3>
        <p class="muted">{{ device.label }}</p>
        <p>
          申请码 <strong>{{ device.code }}</strong>
        </p>
        <p class="muted">
          请把申请码发给管理员，获批后在当前浏览器重新登录。密钥已保存在此浏览器，请勿清除站点数据。
        </p>
      </div>
      <label
        >用户名
        <div class="control">
          <UserRound :size="18" /><input
            placeholder="输入用户名"
            required
            autocomplete="username"
            @input="device = undefined"
            v-model.trim="username"
          /></div
      ></label>
      <label
        >密码
        <div class="control">
          <LockKeyhole :size="18" /><input
            placeholder="输入密码"
            required
            minlength="8"
            autocomplete="current-password"
            :type="show ? 'text' : 'password'"
            v-model="password"
          /><button
            class="icon"
            type="button"
            @click="show = !show"
            :aria-label="show ? '隐藏密码' : '显示密码'"
          >
            <component :is="show ? EyeOff : Eye" :size="18" />
          </button></div
      ></label>
      <button class="ef-btn go" :disabled="busy">
        {{ busy ? '登录中' : '登录' }}<ArrowRight :size="20" />
      </button>
      <div class="row muted">
        <ShieldCheck :size="16" />仅限受邀用户
        <RouterLink class="join" to="/register">使用邀请码注册</RouterLink>
      </div>
    </form>
  </section>
</template>
<style scoped>
.join {
  font-weight: 700;
  color: var(--ef-ink);
  text-decoration: underline;
  text-underline-offset: 4px;
}
.binding {
  padding: 14px 16px;
  background: var(--ef-paper);
  border-left: 3px solid var(--ef-ink);
}
.binding strong {
  display: inline-block;
  margin: 6px 0;
  font-size: 19px;
  letter-spacing: 0.08em;
  user-select: all;
}
</style>
