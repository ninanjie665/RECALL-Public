<script setup lang="ts">
import {
  computed,
  defineAsyncComponent,
  nextTick,
  onMounted,
  onBeforeUnmount,
  ref,
  watch,
} from 'vue'
import { Sparkles, ArrowUp, X, Settings2, NotebookPen } from 'lucide-vue-next'
import { api, flash } from '../api'
import { useSession, type Turn } from '../session'
const RichText = defineAsyncComponent(() => import('./RichText.vue'))
const props = defineProps<{
  sid: number
  number?: number
  point: any
  question?: any
  answer?: string
}>()
const actions: Record<string, string> = {
  explain: '理解与解释',
  simplify: '简化与记忆',
  ask: '自由提问',
}
const chat = useSession().chat(props.sid)
const context = computed(() => ({
  point_id: props.point.id,
  question_id: props.question?.id ?? null,
}))
const key = computed(() => props.point.id + '-' + (props.question?.id ?? 0))
const title = computed(() =>
  [
    props.number ? '第 ' + props.number + ' 题' : '当前知识点',
    props.point.chapter_title,
    props.question?.question || props.point.knowledge_point,
  ].join(' · '),
)
const dialog = ref<HTMLDialogElement>(),
  log = ref<HTMLElement>(),
  showNotes = ref(false),
  settings = ref(false)
const saved = ref<any[]>([])
async function load() {
  const requested = key.value
  const rows = await api('/memories')
  if (requested === key.value)
    saved.value = rows.filter(
      (m: any) =>
        m.point_id === context.value.point_id &&
        m.question_id === context.value.question_id,
    )
}
watch([key, showNotes], () => {
  saved.value = []
  if (showNotes.value) load()
})
const mq = matchMedia('(max-width:760px)')
const mobile = ref(mq.matches),
  sheet = ref(false),
  full = ref(false)
const open = computed(() => (mobile.value ? sheet.value : chat.expanded))
const dragging = ref(false)
function begin(e: PointerEvent) {
  ;(e.currentTarget as HTMLElement).setPointerCapture(e.pointerId)
  dragging.value = true
}
function drag(e: PointerEvent) {
  if (!dragging.value || !dialog.value) return
  chat.width = Math.min(
    480,
    Math.max(295, dialog.value.getBoundingClientRect().right - e.clientX),
  )
}
async function copy(value: string) {
  try {
    await navigator.clipboard.writeText(value)
    flash('已复制回复')
  } catch {
    window.prompt('请复制以下内容', value)
  }
}
function toggle() {
  if (mobile.value) {
    full.value = false
    sheet.value = !sheet.value
  } else chat.expanded = !chat.expanded
}
function sync() {
  const el = dialog.value
  if (!el) return
  if (!open.value) {
    el.close()
    return
  }
  if (el.open && el.matches(':modal') !== mobile.value) el.close()
  if (!el.open) {
    if (mobile.value) el.showModal()
    else el.setAttribute('open', '')
  }
}
function screen() {
  mobile.value = mq.matches
  sheet.value = false
  sync()
}
onMounted(() => {
  mq.addEventListener('change', screen)
  sync()
})
onBeforeUnmount(() => {
  mq.removeEventListener('change', screen)
  dialog.value?.close()
})
watch(open, sync, { flush: 'post' })
let start = 0
function touchStart(e: PointerEvent) {
  start = e.clientY
  ;(e.currentTarget as HTMLElement).setPointerCapture(e.pointerId)
}
function touchEnd(e: PointerEvent) {
  const dy = e.clientY - start
  if (dy > 65) sheet.value = false
  else if (dy < -35) full.value = true
  else if (Math.abs(dy) < 8) full.value = !full.value
}
async function bottom() {
  await nextTick()
  if (log.value) log.value.scrollTop = log.value.scrollHeight
}
async function run(action: string, retry?: Turn) {
  const inputKey = key.value
  const prompt = retry?.question ?? (chat.inputs[inputKey] || '').trim()
  if (chat.busy || (!prompt && action === 'ask')) return
  const turn: Turn = {
    title: title.value,
    context: context.value,
    action,
    question: prompt || actions[action],
    answer: '',
    reference: '',
    passages: [],
  }
  const previous = chat.turns
    .map((t) => t.title + '\n提问 ' + t.question + '\n回复 ' + t.answer)
    .join('\n')
  chat.busy = true
  showNotes.value = false
  settings.value = false
  const follow = log.value?.scrollTop ?? 0
  try {
    const out = await api('/assistant', {
      ...turn.context,
      action,
      question: prompt,
      answer: props.answer || '',
      previous: (
        previous +
        (chat.notes[inputKey] ? '\n当前笔记 ' + chat.notes[inputKey] : '')
      ).slice(-5000),
      chinese: chat.chinese,
    })
    turn.answer = [
      out.answer,
      out.core?.length ? '核心评分点\n' + out.core.join('\n') : '',
      out.auxiliary?.length ? '辅助解释\n' + out.auxiliary.join('\n') : '',
    ]
      .filter(Boolean)
      .join('\n\n')
    turn.reference = out.reference
    turn.passages = out.passages || []
    chat.turns.push(turn)
    if (!retry && chat.inputs[inputKey]?.trim() === prompt)
      chat.inputs[inputKey] = ''
    if (key.value === inputKey && log.value?.scrollTop === follow) {
      await nextTick()
      const block = log.value?.querySelector<HTMLElement>('.turn:last-of-type')
      if (block && log.value)
        log.value.scrollTop +=
          block.getBoundingClientRect().top -
          log.value.getBoundingClientRect().top
    }
  } finally {
    chat.busy = false
  }
}
async function save(turn?: Turn) {
  const data = turn?.context || context.value
  await api('/memories', {
    ...data,
    category: turn ? actions[turn.action] : '个人注解',
    content: turn?.answer || chat.notes[key.value],
  })
  flash('已保存到个人记忆库')
  if (showNotes.value) await load()
}
</script>
<template>
  <Teleport to="#assistant-switch">
    <button
      class="ef-btn ai-trigger"
      :aria-expanded="open"
      aria-label="AI 复习助手"
      @click="toggle"
    >
      <Sparkles :size="16" />AI<span>{{ open ? '收起' : '助手' }}</span>
    </button>
  </Teleport>
  <dialog
    ref="dialog"
    class="assistant"
    :class="{ sheet: mobile, full }"
    :style="{ '--dock': chat.width + 'px' }"
    aria-label="AI 复习助手"
    @cancel.prevent="toggle"
    @click.self="mobile && toggle()"
    @keydown.esc.stop.prevent="toggle"
  >
    <div class="panel">
      <div
        v-if="!mobile"
        class="resize"
        aria-hidden="true"
        @pointerdown="begin"
        @pointermove="drag"
        @lostpointercapture="dragging = false"
      ></div>
      <button
        class="grip"
        v-if="mobile"
        :aria-label="full ? '切换半屏' : '切换全屏'"
        @pointerdown="touchStart"
        @pointerup="touchEnd"
        @keydown.enter.prevent="full = !full"
        @keydown.space.prevent="full = !full"
      >
        <i />
      </button>
      <header>
        <div class="row spread assistant-head">
          <b class="row"
            ><Sparkles :size="18" /><span
              ><small class="ai-tag">ASSISTANT</small>AI 复习助手</span
            ></b
          >
          <button
            class="icon"
            aria-label="个人注解"
            :aria-pressed="showNotes"
            @click="
              () => {
                showNotes = !showNotes
                settings = false
              }
            "
          >
            <NotebookPen :size="18" />
          </button>
          <button
            class="icon"
            aria-label="辅助设置"
            :aria-expanded="settings"
            @click="settings = !settings"
          >
            <Settings2 :size="18" />
          </button>
          <button class="icon" aria-label="收起助手" @click="toggle">
            <X :size="19" />
          </button>
        </div>
        <div class="context muted" :title="title">
          关联{{ question ? '当前题目' : '章节' }} · {{ title }}
        </div>
        <div v-if="settings" class="settings">
          <label class="row"
            ><input type="checkbox" v-model="chat.chinese" />中文辅助</label
          >
          <label v-if="!mobile"
            >面板宽度<input
              type="range"
              min="295"
              max="480"
              v-model.number="chat.width"
          /></label>
          <RouterLink to="/memories">个人记忆库 ↗</RouterLink>
        </div>
      </header>
      <div v-show="showNotes" class="dialog-scroll">
        <label
          >个人注解<textarea
            rows="6"
            maxlength="20000"
            v-model="chat.notes[key]"
            placeholder="记录当前内容的理解和疑问"
          />
        </label>
        <button
          class="ef-btn go"
          :disabled="!chat.notes[key]?.trim()"
          @click="save()"
        >
          保存记忆
        </button>
        <RouterLink to="/memories">个人记忆库 ↗</RouterLink>
        <details v-for="m in saved" :key="m.id">
          <summary>{{ m.shared ? '共享' : '我的' }} · {{ m.category }}</summary>
          <p>{{ m.content }}</p>
        </details>
      </div>
      <div
        v-show="!showNotes"
        ref="log"
        class="dialog-scroll history"
        role="log"
      >
        <section
          class="aids"
          v-if="
            question &&
            ['short', 'essay', 'definition'].includes(question.kind) &&
            question.standard_answer
          "
        >
          <h3>记忆点</h3>
          <p v-if="question.essential_keywords?.length">
            {{ question.essential_keywords.join(' · ') }}
          </p>
          <p v-if="question.answer_structure?.length">
            {{ question.answer_structure.join(' → ') }}
          </p>
          <ul>
            <li
              v-for="line in question.memory_points?.length
                ? question.memory_points
                : question.standard_answer.split(/[。；]|\. /).filter(Boolean)"
            >
              {{ line }}
            </li>
          </ul>
          <h3>简化记忆</h3>
          <p>
            {{
              question.chinese_help ||
              question.scoring_rubric?.map((r: any) => r.point).join(' · ') ||
              question.essential_keywords?.join(' → ') ||
              '点击「简化与记忆」依据参考答案生成。'
            }}
          </p>
          <details v-if="question.common_mistakes?.length">
            <summary>易错点</summary>
            {{ question.common_mistakes.join(' · ') }}
          </details>
        </section>

        <p v-if="!chat.turns.length && !chat.busy" class="muted chat-hint">
          可针对当前内容提问，也可以跨章节追问。
        </p>
        <section class="turn" v-for="(t, i) in chat.turns" :key="i">
          <details class="muted">
            <summary>{{ t.title }}</summary>
            {{ t.title }}
          </details>
          <b>{{ t.question }}</b>
          <div class="reply">
            <div class="reply-id">
              RE:CALL AI <span>/ {{ String(i + 1).padStart(2, '0') }}</span>
            </div>
            <RichText :text="t.answer" />
            <details v-if="t.passages.length">
              <summary>本课程检索片段 · {{ t.passages.length }}</summary>
              <p v-for="item in t.passages">
                {{ item.section }} · {{ item.name }} / P.{{ item.page }}
              </p>
            </details>
            <p class="muted">{{ t.reference }}</p>
            <div class="row">
              <button class="ef-chip" @click="copy(t.answer)">复制</button
              ><button class="ef-chip" @click="save(t)">保存记忆</button>
              <template
                v-if="
                  t.context.point_id === point.id &&
                  t.context.question_id === context.question_id
                "
              >
                <button
                  class="ef-chip"
                  @click="
                    () => {
                      chat.notes[key] = [chat.notes[key], t.answer]
                        .filter(Boolean)
                        .join('\n')
                      showNotes = true
                    }
                  "
                >
                  加入注解
                </button>
                <button
                  class="ef-chip"
                  :disabled="chat.busy"
                  @click="run(t.action, t)"
                >
                  重新生成
                </button>
              </template>
            </div>
          </div>
        </section>
      </div>
      <footer>
        <div class="row actions">
          <button
            v-if="showNotes"
            class="ef-chip"
            @click="
              () => {
                showNotes = false
                bottom()
              }
            "
          >
            返回对话
          </button>
          <template v-else
            ><button
              v-for="a in ['explain', 'simplify']"
              class="ef-chip"
              :disabled="chat.busy"
              @click="run(a)"
            >
              {{ actions[a] }}
            </button></template
          >
        </div>
        <form @submit.prevent="run('ask')">
          <input
            v-model="chat.inputs[key]"
            aria-label="自由提问"
            :placeholder="
              chat.turns.length ? '继续追问…' : '可跨章节提问或继续追问'
            "
            maxlength="1000"
            required
          />
          <button class="ef-btn go" aria-label="提问" :disabled="chat.busy">
            <ArrowUp :size="18" />
          </button>
        </form>
        <span v-if="chat.busy" role="status" class="ai-processing"
          >正在结合原文整理…</span
        >
      </footer>
    </div>
  </dialog>
</template>
<style scoped>
.aids {
  display: grid;
  gap: 10px;
  font:
    15px/1.7 Arial,
    'Microsoft YaHei',
    sans-serif;
}
.aids ul {
  padding-left: 18px;
  margin: 0;
}
.aids h3 {
  border-left: 4px solid var(--ef-signal);
  padding-left: 8px;
}

.assistant {
  position: sticky;
  inset: var(--course-top, 164px) auto auto;
  margin: 0;
  padding: 0;
  border: 0;
  border-top: 4px solid var(--ef-ink);
  width: min(var(--dock), max(300px, 39vw));
  max-width: 100%;
  height: calc(100dvh - var(--course-top, 164px) - 12px);
  max-height: none;
  color: inherit;
  background: var(--ef-panel);
  overflow: hidden;
  min-width: 0;
}
.assistant:not([open]) {
  display: none;
}
.panel {
  display: flex;
  flex-direction: column;
  height: 100%;
  min-height: 0;
  font: 15px/1.6 var(--ef-font-text);
}
header,
footer {
  flex: none;
  padding: 8px 14px;
  border-bottom: 1px solid var(--ef-rule);
}
header {
  position: relative;
  padding-top: 0;
}
header .row,
.actions {
  gap: 4px;
}
header b {
  margin-right: auto;
}
.context,
.turn summary {
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}
.settings {
  position: absolute;
  z-index: 2;
  background: var(--ef-panel);
  box-shadow: 0 4px 14px #12121222;
  inset: 100% 8px auto;
  padding: 14px;
  max-height: 40dvh;
  overflow: auto;
}
.dialog-scroll {
  flex: 1;
  min-height: 0;
  overflow: auto;
  overscroll-behavior: contain;
  padding: 14px;
  overflow-wrap: anywhere;
  display: flex;
  flex-direction: column;
  gap: 12px;
}
.dialog-scroll > * {
  flex: none;
  min-width: 0;
}
.dialog-scroll p {
  white-space: pre-wrap;
}
.turn {
  border-top: 1px solid var(--ef-rule);
  padding-top: 6px;
}
.turn > b {
  display: block;
  background: var(--ef-paper);
  padding: 8px 10px;
  border-left: 3px solid var(--ef-signal);
}
.panel details {
  font-size: 14px;
  padding: 4px 0;
  border: 0;
}
.panel .ef-chip {
  font-size: 13px;
  padding: 5px 8px;
  min-height: 34px;
}
footer {
  border-top: 1px solid var(--ef-rule);
  padding-bottom: calc(10px + env(safe-area-inset-bottom));
}
form {
  display: flex;
  gap: 6px;
  margin-top: 8px;
}
form .ef-btn {
  flex: none;
  padding: 10px 14px;
}
.ef .ai-trigger {
  padding: 6px 10px;
  gap: 4px;
  min-height: 40px;
}
.ai-trigger[aria-expanded='true'],
.icon[aria-pressed='true'] {
  background: var(--ef-signal);
}
.assistant.sheet {
  position: fixed;
  inset: auto 0 var(--kb, 0px);
  width: 100%;
  max-width: 100%;
  height: min(58dvh, var(--vh, 100dvh));
  max-height: var(--vh, 100dvh);
  z-index: 100;
}
.assistant.sheet.full,
.assistant.sheet:focus-within:has(:is(input, textarea):focus) {
  height: calc(var(--vh, 100dvh) - env(safe-area-inset-top) - 8px);
}
.assistant::backdrop {
  background: #13161455;
}
.grip {
  padding: 10px;
  border: 0;
  background: none;
  touch-action: none;
}
.grip i {
  display: block;
  background: #777;
  width: 50px;
  height: 4px;
  margin: auto;
}
@media (max-width: 760px) {
  .ai-trigger span {
    display: none;
  }
  .ef .ai-trigger {
    padding: 4px 8px;
    min-height: 36px;
  }
}
@media (max-height: 540px) {
  header .context {
    display: none;
  }
  .panel .actions {
    flex-wrap: nowrap;
  }
  .panel header,
  .panel footer {
    padding-block: 2px;
  }
  .grip {
    padding: 5px;
  }
}

.assistant {
  background: #f1f2eb;
  border: 1px solid #c3c7bb;
  border-top: 3px solid var(--ef-ink);
}
.resize {
  position: absolute;
  left: 0;
  top: 0;
  bottom: 0;
  width: 8px;
  cursor: ew-resize;
  touch-action: none;
  z-index: 3;
}
.resize:hover {
  background: #c5cbb6;
}
.panel header b {
  font: 800 18px var(--ef-font-ui);
}
.context {
  background: #e4e7dc;
  padding: 5px 8px;
  color: #46503e;
}
.panel .history {
  padding: 12px;
}
.panel .turn {
  border: none;
  display: flex;
  flex-direction: column;
  gap: 10px;
  align-items: start;
  max-width: 100%;
  padding-bottom: 10px;
}
.turn details {
  max-width: 100%;
}
.turn > b {
  background: #e5edbd;
  border: none;
  align-self: end;
  max-width: 92%;
  font-weight: 500;
  white-space: pre-wrap;
}
.reply {
  background: white;
  padding: 10px 12px;
  max-width: 100%;
  width: fit-content;
}
.reply .ef-chip {
  padding: 4px 3px;
  font-size: 13px;
  min-height: 32px;
  color: #4d5949;
  background: none;
  border: none;
  clip-path: none;
}
.reply .row {
  gap: 8px;
}
.panel .actions .ef-chip {
  flex: 1;
  justify-content: center;
  white-space: nowrap;
  background: #e3e7db;
  clip-path: none;
  border: 0;
  min-height: 38px;
}
.panel form {
  padding: 4px;
  border: 1px solid #adb3a4;
  background: white;
}
.panel form input {
  padding: 6px;
  min-height: 40px;
  border: none;
}
.panel form .ef-btn {
  min-height: 40px;
  padding: 6px 12px;
}
.panel form:focus-within {
  outline: 2px solid var(--ef-ink);
}
.sheet.assistant {
  border-top: 1px solid #a7ac9e;
  border-radius: 16px 16px 0 0;
  height: min(66dvh, var(--vh, 100dvh));
}
.sheet .grip i {
  background: #a1aa99;
}
@media (max-width: 760px) {
  .ef .ai-trigger {
    display: flex;
    position: fixed;
    right: max(16px, env(safe-area-inset-right));
    bottom: calc(18px + env(safe-area-inset-bottom));
    z-index: 17;
    background: var(--ef-signal);
    padding: 10px 12px;
    min-height: 48px;
    font-size: 17px;
    gap: 4px;
  }
  .ef:has(.workbench) .ai-trigger {
    bottom: calc(74px + env(safe-area-inset-bottom));
  }
  .ef:has(.directory.expanded, .article textarea:focus, .article input:focus)
    .ai-trigger {
    visibility: hidden;
  }
}

.panel header {
  padding: 0;
  border-bottom: 0;
}
.panel .assistant-head {
  padding: 4px 10px 6px 14px;
  background: var(--ef-ink);
  color: white;
  flex-wrap: nowrap;
}
.panel .assistant-head > b {
  flex-wrap: nowrap;
  white-space: nowrap;
}
.ef .panel .assistant-head .icon {
  color: white;
}
.ef
  .panel
  .assistant-head
  .icon:is(
    :hover,
    :focus-visible,
    [aria-pressed='true'],
    [aria-expanded='true']
  ) {
  background: var(--ef-signal);
  color: var(--ef-ink);
}
.ef .assistant .panel .assistant-head .ai-tag {
  color: var(--ef-signal);
}
.ef .panel .assistant-head b svg {
  color: var(--ef-ink);
  background: var(--ef-signal);
  width: 27px;
  height: 27px;
  padding: 4px;
  clip-path: var(--cut);
}
.ef .assistant .panel .context {
  padding: 7px 12px;
  border-left: 0;
  background: #e4e7dc;
  border-bottom: 1px solid #c6cbbf;
  font-size: 13px;
}
.panel .chat-hint {
  border-left: 2px solid #919688;
  padding-left: 10px;
  font-size: 14px;
  line-height: 1.8;
}
.panel .turn > b {
  border-right: 3px solid #829114;
  background: #e9efc6;
}
.ef .panel .turn .reply {
  border-top: 2px solid var(--ef-ink);
}
.panel footer {
  border-top: 1px solid var(--ef-rule);
  background: var(--ef-paper);
}
.ef .panel .actions .ef-chip {
  background: #e9ebe3;
  border-left: 3px solid #92988a;
}
.ef .panel .actions .ef-chip:hover {
  background: var(--ef-signal);
  border-left-color: var(--ef-ink);
}
.ef .assistant.sheet .grip {
  background: var(--ef-ink);
}
.ef .assistant.sheet .grip i {
  background: #aeb3a3;
}
@media (max-width: 360px), (max-height: 540px) {
  .panel .assistant-head {
    padding: 0 6px 3px 10px;
  }
  .ef .panel .assistant-head b svg {
    width: 20px;
    height: 20px;
    padding: 2px;
  }
  .ef .panel .assistant-head b {
    font-size: 16px;
  }
}
</style>
