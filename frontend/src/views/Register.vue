<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ArrowRight, LockKeyhole, Ticket } from 'lucide-vue-next'
import Cartridge from '../components/Cartridge.vue'
import { api, error, useStore } from '../api'
import { date } from '../shared'

const store = useStore()
const route = useRoute()
const router = useRouter()
const code = ref(route.hash.slice(1))
const password = ref('')
const repeat = ref('')
const busy = ref(false)
const invite = ref<{
  username: string
  nickname?: string
  role: string
  expires: string
}>()

function reset() {
  invite.value = undefined
  password.value = ''
  repeat.value = ''
  code.value = ''
  error.value = ''
  if (route.hash) router.replace('/register')
}
async function submit() {
  if (busy.value) return
  error.value = ''
  busy.value = true
  try {
    if (!invite.value) {
      code.value = code.value
        .trim()
        .split('#')
        .pop()!
        .replace(/[\s-]/g, '')
        .toUpperCase()
      if (!/^[A-F0-9]{32}$/.test(code.value)) {
        error.value = '邀请码格式不正确，请粘贴完整邀请码或邀请链接。'
        return
      }
      invite.value = await api('/invitations/preview', { code: code.value })
      return
    }
    if (password.value !== repeat.value) {
      error.value = '两次输入的密码不一致，请重新确认。'
      return
    }
    store.user = await api('/register', {
      code: code.value,
      password: password.value,
    })
    await store.load()
    await router.replace('/')
  } catch (e: any) {
    if (e.response?.status === 410) {
      invite.value = undefined
      password.value = ''
      repeat.value = ''
    }
    if (!e.isAxiosError) throw e
  } finally {
    busy.value = false
  }
}
onMounted(() => {
  if (code.value) submit()
})
</script>
<template>
  <section class="login">
    <div class="visual"><Cartridge /></div>
    <form class="paper stack" @submit.prevent="submit">
      <div>
        <small>// INVITATION ONLY</small>
        <h1>{{ invite ? '设置密码' : '邀请注册' }}</h1>
        <p class="muted">
          {{
            invite
              ? invite.role === 'admin'
                ? '你收到了一份管理员邀请，注册后可管理全站。'
                : '用户名由管理员指定。注册成功后，此浏览器将自动绑定为第 1 台设备。'
              : '请输入管理员发给你的一次性邀请码。'
          }}
        </p>
      </div>
      <label v-if="!invite"
        >邀请码
        <div class="control">
          <Ticket :size="18" /><input
            v-model.trim="code"
            type="text"
            placeholder="粘贴邀请码或邀请链接"
            :readonly="busy"
            autocomplete="off"
            required
          />
        </div>
      </label>
      <template v-else>
        <div class="identity">
          <small
            >{{ invite.role === 'admin' ? '管理员' : '普通用户' }} ·
            登录用户名</small
          >
          <h2>{{ invite.username }}</h2>
          <p v-if="invite.nickname">昵称 · {{ invite.nickname }}</p>
          <p class="muted">邀请有效期至 {{ date(invite.expires) }}</p>
        </div>
        <label
          >设置密码
          <div class="control">
            <LockKeyhole :size="18" /><input
              v-model="password"
              type="password"
              minlength="8"
              maxlength="128"
              required
              placeholder="至少 8 个字符"
              autocomplete="new-password"
            />
          </div>
        </label>
        <label
          >确认密码
          <div class="control">
            <LockKeyhole :size="18" /><input
              v-model="repeat"
              type="password"
              minlength="8"
              maxlength="128"
              required
              placeholder="再次输入密码"
              autocomplete="new-password"
            />
          </div>
        </label>
      </template>
      <button class="ef-btn go" :disabled="busy">
        {{ busy ? '处理中…' : invite ? '注册并登录' : '验证邀请'
        }}<ArrowRight :size="20" />
      </button>
      <div class="row muted">
        <RouterLink to="/login">返回登录</RouterLink>
        <button
          v-if="invite"
          class="swap"
          :disabled="busy"
          type="button"
          @click="reset"
        >
          更换邀请码
        </button>
      </div>
    </form>
  </section>
</template>
<style scoped>
.identity {
  background: var(--ef-paper);
  border-left: 3px solid var(--ef-ink);
  padding: 12px 16px;
}
.identity h2 {
  margin-bottom: 5px;
}
.swap,
a {
  border: 0;
  background: none;
  font: inherit;
  color: inherit;
  cursor: pointer;
  text-decoration: underline;
  text-underline-offset: 4px;
}
.login form {
  gap: 20px;
}
@media (max-width: 760px) {
  .login .visual {
    display: none;
  }
}
</style>
