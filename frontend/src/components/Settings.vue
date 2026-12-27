<script setup lang="ts">
import { ref, onMounted } from 'vue'
import { useStore, api, flash } from '../api'
import { date } from '../shared'
defineEmits(['invite'])
const props = defineProps<{ ai: boolean }>(),
  store = useStore()
const config = ref<any>(),
  users = ref<any[]>([]),
  form = ref({ username: '', password: '', role: 'admin' })
async function load() {
  if (props.ai) config.value = await api('/admin/ai')
  else {
    users.value = await api('/admin/users')
  }
}
onMounted(load)
async function save(type: string, data: any) {
  if (type === 'new') {
    if (
      !confirm(
        '确定创建管理员「' +
          data.username +
          '」？此账号可管理全站，且不受设备审批限制。',
      )
    )
      return
    await api('/admin/users', data)
    form.value = { username: '', password: '', role: 'admin' }
  }
  if (type === 'update') {
    const saved = await api(
      '/admin/users/' + data.id,
      {
        active: data.active,
        nickname: data.nickname || null,
        quota: data.quota,
        password: data.password || null,
      },
      'put',
    )
    if (saved.id === store.user.id) store.user.nickname = saved.nickname
  }
  if (type === 'ai') await api('/admin/ai', data, 'put')
  flash('已保存')
  await load()
}
</script>
<template>
  <template v-if="ai && config">
    <form class="paper stack" @submit.prevent="save('ai', config.settings)">
      <div>
        <small>// MODEL ACCESS</small>
        <h2>模型与费用上限</h2>
      </div>
      <label class="row"
        ><input type="checkbox" v-model="config.settings.enabled" />启用 AI
        服务</label
      >
      <p class="muted">
        服务端密钥{{
          config.configured ? '已配置' : '未配置'
        }}。地址和密钥在服务器环境变量中维护。价格按每百万 Token
        计，与预算使用同一货币。
      </p>
      <div class="fields">
        <label>生成模型<input v-model.trim="config.settings.model" /></label
        ><label
          >向量模型<input
            v-model.trim="config.settings.embedding"
            placeholder="空白时使用本地词项向量"
        /></label>
        <label
          v-for="[k, v] in [
            ['daily_calls', '全站每日请求上限'],
            ['daily_budget', '每日费用上限'],
            ['input_price', '输入单价'],
            ['output_price', '输出单价'],
            ['embedding_price', '向量单价'],
          ]"
          >{{ v
          }}<input
            type="number"
            required
            min="0"
            :step="k === 'daily_calls' ? 1 : 'any'"
            v-model.number="config.settings[k]"
        /></label>
      </div>
      <div class="row">
        <button class="ef-btn go">保存设置</button
        ><button
          type="button"
          class="ef-btn"
          @click="save('ai', { ...config.settings, enabled: false })"
        >
          立即停用 AI
        </button>
      </div>
    </form>
    <div class="paper">
      <small>// USAGE　/　UTC</small>
      <h2>今日消耗</h2>
      <p class="score">
        {{ config.usage.calls }} 次 / {{ config.usage.tokens }} Token /
        {{ config.usage.cost.toFixed(5) }}
      </p>
      <p v-for="a in config.accounts" class="section">
        {{ a.username }}　/　{{ a.calls }} 次　/　{{ a.tokens }} Token　/　{{
          a.cost.toFixed(5)
        }}
      </p>
      <details>
        <summary>最近调用</summary>
        <p v-for="l in config.logs">
          {{ date(l.created) }} / {{ l.task }} / {{ l.model }} /
          {{ l.status }} / {{ l.tokens }} Token
        </p>
      </details>
    </div>
  </template>
  <template v-else-if="!ai">
    <div class="paper row spread">
      <div class="grow">
        <h2>邀请新用户</h2>
        <p class="muted">由你指定用户名，对方通过一次性邀请设置自己的密码。</p>
      </div>
      <button class="ef-btn go" @click="$emit('invite')">前往邀请管理</button>
    </div>
    <details class="paper">
      <summary>添加管理员</summary>
      <form class="stack section" @submit.prevent="save('new', form)">
        <p class="muted">
          管理员可以直接登录并管理全站。普通用户请使用邀请注册。
        </p>
        <div class="fields">
          <label
            >用户名<input
              required
              maxlength="48"
              v-model.trim="form.username" /></label
          ><label
            >初始密码<input
              required
              type="password"
              autocomplete="new-password"
              minlength="8"
              v-model="form.password"
          /></label>
        </div>
        <div><button class="ef-btn">创建管理员</button></div>
      </form>
    </details>
    <section class="paper">
      <h2>用户权限与每日额度</h2>
      <form
        class="section row"
        v-for="u in users"
        @submit.prevent="save('update', u)"
      >
        <b class="grow"
          >{{ u.username }} /
          {{ u.role === 'admin' ? '管理员' : '普通用户' }}</b
        >
        <label
          >昵称<input
            maxlength="48"
            placeholder="留空显示用户名"
            v-model.trim="u.nickname" /></label
        ><label
          >每日请求次数<input
            type="number"
            min="0"
            v-model.number="u.quota" /></label
        ><label
          >重置密码<input
            type="password"
            minlength="8"
            autocomplete="new-password"
            v-model="u.password"
            placeholder="留空不变" /></label
        ><label class="row"
          ><input type="checkbox" v-model="u.active" />启用</label
        ><button class="ef-btn">保存</button>
      </form>
    </section>
  </template>
</template>
