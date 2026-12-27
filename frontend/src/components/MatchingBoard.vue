<script setup lang="ts">
import { computed, ref, watch, onMounted, onBeforeUnmount, nextTick } from 'vue'
const props = defineProps<{
  question: any
  modelValue: string
  disabled?: boolean
  shuffle?: boolean
  zh?: any
  solution?: string
}>()
const emit = defineEmits<{ (e: 'update:modelValue', v: string): void }>()
const letters = 'ABCDE'
const size = computed(() => props.question.terms.length)
const order = ref<string[]>([])
const active = ref<number | null>(null)
const board = ref<HTMLElement>()
const pairs = computed(() => [...(props.modelValue || '-'.repeat(size.value))])
const count = computed(() => pairs.value.filter((x) => x !== '-').length)
const lines = ref<{ i: number; path: string }[]>([])
const colors = ['#16756c', '#986314', '#5366a4', '#9a4c61', '#486928']
const description = (l: string) => props.question.options[letters.indexOf(l)]
function reset() {
  active.value = null
  emit('update:modelValue', '')
}
function assign(i: number, l: string) {
  if (props.disabled) return
  const next = pairs.value.map((x) => (x === l ? '-' : x))
  next[i] = l
  emit('update:modelValue', next.every((x) => x === '-') ? '' : next.join(''))
  active.value = null
}
function pick(i: number) {
  if (active.value === i) {
    active.value = null
    return
  }
  active.value = i
}
function connect(l: string) {
  if (active.value !== null) assign(active.value, l)
  else if (pairs.value.includes(l)) assign(pairs.value.indexOf(l), '-')
}
function redraw() {
  const el = board.value
  if (!el) return
  const base = el.getBoundingClientRect()
  const paths = []
  for (const [i, l] of pairs.value.entries()) {
    if (l === '-') continue
    const a = el.querySelectorAll('.term')[i]?.getBoundingClientRect()
    const b = el
      .querySelectorAll('.desc')
      [order.value.indexOf(l)]?.getBoundingClientRect()
    if (!a || !b) continue
    const x = a.right - base.left,
      y = a.top + a.height / 2 - base.top,
      u = b.left - base.left,
      v = b.top + b.height / 2 - base.top,
      m = (x + u) / 2
    paths.push({
      i,
      path:
        'M ' +
        x +
        ' ' +
        y +
        ' C ' +
        m +
        ' ' +
        y +
        ' ' +
        m +
        ' ' +
        v +
        ' ' +
        u +
        ' ' +
        v,
    })
  }
  lines.value = paths
}
let observer: ResizeObserver
onMounted(() => {
  observer = new ResizeObserver(redraw)
  if (board.value) {
    observer.observe(board.value)
    board.value.querySelectorAll('button').forEach((el) => observer.observe(el))
  }
  redraw()
})
onBeforeUnmount(() => observer?.disconnect())
watch(
  [() => props.shuffle, size],
  ([shuffle]) => {
    const a = [...letters.slice(0, size.value)]
    if (shuffle) {
      for (let i = a.length - 1; i > 0; i--) {
        const j = Math.floor(Math.random() * (i + 1))
        ;[a[i], a[j]] = [a[j], a[i]]
      }
      if (a.join('') === letters.slice(0, size.value)) a.reverse()
    }
    order.value = a
    active.value = null
  },
  { immediate: true },
)
watch([pairs, order, () => props.zh], () => nextTick(redraw))
</script>
<template>
  <div class="pairing">
    <div class="row spread">
      <strong>配对进度　{{ count }} / {{ size }}</strong>
      <button
        v-if="!solution"
        class="ef-chip"
        :disabled="disabled || !count"
        @click="reset"
      >
        清空配对
      </button>
    </div>
    <div class="track">
      <div :style="{ width: (count * 100) / size + '%' }"></div>
    </div>
    <p v-if="!solution" class="hint muted">
      先选术语，再选描述。每项限用一次，点击已配对的描述可取消。
    </p>
    <div class="board" ref="board">
      <svg aria-hidden="true">
        <path
          v-for="line in lines"
          :key="line.i"
          :d="line.path"
          fill="none"
          :stroke="
            solution
              ? pairs[line.i] === solution[line.i]
                ? '#357646'
                : '#b74325'
              : colors[line.i]
          "
          stroke-width="2.5"
        />
      </svg>
      <section>
        <small>COLUMN A　/　术语</small>
        <button
          v-for="(t, i) in question.terms as string[]"
          :key="i"
          class="term"
          :aria-pressed="active === i"
          :disabled="disabled"
          @click="pick(i)"
          :class="{
            paired: pairs[i] !== '-',
            bad: solution && pairs[i] !== solution[i],
          }"
          :style="{ '--accent': colors[i] }"
        >
          <b>{{ i + 1 }}</b><span
            >{{ t }}<em v-if="zh">{{ zh.terms[i] }}</em></span
          ><strong>{{ pairs[i] === '-' ? '·' : pairs[i] }}</strong>
        </button>
      </section>
      <section>
        <small>COLUMN B　/　描述</small>
        <button
          v-for="l in order"
          :key="l"
          class="desc"
          :disabled="disabled || (active === null && !pairs.includes(l))"
          :class="{ paired: pairs.includes(l) }"
          :style="{ '--accent': colors[pairs.indexOf(l)] }"
          @click="connect(l)"
        >
          <b>{{ l }}</b><span
            >{{ description(l)
            }}<em v-if="zh">{{ zh.options[letters.indexOf(l)] }}</em></span
          >
        </button>
      </section>
    </div>
    <div class="compact">
      <label v-for="(t, i) in question.terms as string[]" :key="i">
        <strong>{{ i + 1 }}. {{ t }}</strong
        ><em v-if="zh">{{ zh.terms[i] }}</em>
        <select
          :aria-label="'术语 ' + (i + 1)"
          :disabled="disabled"
          :value="pairs[i]"
          @change="assign(i, ($event.target as HTMLSelectElement).value)"
        >
          <option value="-">选择描述</option>
          <option
            v-for="l in order"
            :value="l"
            :disabled="pairs.includes(l) && pairs[i] !== l"
          >
            {{ l }}. {{ description(l) }} {{ zh?.options[letters.indexOf(l)] }}
          </option>
        </select>
        <span v-if="pairs[i] !== '-'"
          >{{ pairs[i] }}. {{ description(pairs[i])
          }}<em v-if="zh">{{ zh.options[letters.indexOf(pairs[i])] }}</em></span
        >
      </label>
      <details>
        <summary>查看全部描述</summary>
        <p v-for="l in order">
          {{ l }}. {{ description(l)
          }}<em v-if="zh">{{ zh.options[letters.indexOf(l)] }}</em>
        </p>
      </details>
    </div>
  </div>
</template>
<style scoped>
.pairing {
  container-type: inline-size;
  min-width: 0;
  font:
    15px/1.55 Arial,
    'Microsoft YaHei',
    sans-serif;
  overflow-wrap: anywhere;
}
.track {
  height: 4px;
  background: var(--ef-rule);
  margin: 12px 0;
}
.track div {
  height: 100%;
  background: #93a512;
}
.hint {
  font-size: 13px;
  margin: 0 0 14px;
}
.board {
  display: grid;
  position: relative;
  grid-template-columns: 39% 50%;
  justify-content: space-between;
}
svg {
  position: absolute;
  inset: 0;
  width: 100%;
  height: 100%;
  pointer-events: none;
}
section {
  display: grid;
  grid-template-rows: auto repeat(v-bind(size), 1fr);
  gap: 9px;
  min-width: 0;
}
small {
  letter-spacing: 1px;
  font-size: 11px;
}
.board button {
  display: flex;
  align-items: center;
  gap: 8px;
  text-align: left;
  border: 1px solid var(--ef-rule);
  background: var(--ef-paper, #fafaf7);
  padding: 12px 9px;
  font: inherit;
  color: var(--ef-ink);
  opacity: 1;
  min-width: 0;
}
.board button:enabled {
  cursor: pointer;
}
.board button:enabled:hover,
.board button:focus-visible {
  outline: 2px solid var(--ef-ink);
}
.board button.paired {
  border-color: var(--accent);
}
.board button.bad {
  border-color: #b74325;
  background: #fff2ed;
}
.board button[aria-pressed='true'] {
  background: var(--ef-signal);
  border-color: var(--ef-ink);
}
.board b {
  display: grid;
  place-items: center;
  background: #e7e9e1;
  flex: none;
  height: 24px;
  width: 24px;
}
.paired b {
  background: var(--accent);
  color: white;
}
.term strong {
  margin-left: auto;
}
em {
  display: block;
  font:
    14px/1.55 'Microsoft YaHei',
    sans-serif;
  color: #495245;
  margin-top: 4px;
}
.compact {
  display: none;
}
@container (max-width:510px) {
  .board,
  .hint {
    display: none;
  }
  .compact {
    display: grid;
    gap: 14px;
    grid-template-columns: minmax(0, 1fr);
  }
  label {
    display: grid;
    grid-template-columns: minmax(0, 1fr);
    gap: 6px;
    border-bottom: 1px solid var(--ef-rule);
    padding-bottom: 12px;
  }
  select {
    min-width: 0;
    width: 100%;
    text-overflow: ellipsis;
  }
}
</style>
