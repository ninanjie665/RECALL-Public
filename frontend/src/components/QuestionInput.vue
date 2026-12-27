<script setup lang="ts">
import { computed, ref, watch, onBeforeUnmount } from 'vue'
const props = defineProps<{
  question: any
  modelValue: string
  disabled?: boolean
  shuffle?: boolean
  showResult?: boolean
  translated?: string[]
  correctAnswer?: string
}>()
const emit = defineEmits<{
  (e: 'update:modelValue', v: string): void
  (e: 'select'): void
  (e: 'press', active: boolean): void
}>()
// A touch click can be hit-tested again after touchend. Keep the layout
// locked through the click, and let native scrolling cancel without answering.
let pressed: string | undefined
let releaseTimer: number | undefined
function release() {
  clearTimeout(releaseTimer)
  window.removeEventListener('pointerup', afterPointer)
  if (pressed === undefined) return
  pressed = undefined
  emit('press', false)
}
function press(event: PointerEvent, opt: string) {
  if (!event.isPrimary || event.button !== 0 || props.disabled) return
  clearTimeout(releaseTimer)
  window.addEventListener('pointerup', afterPointer, { once: true })
  pressed = opt
  emit('press', true)
}
function afterPointer() {
  clearTimeout(releaseTimer)
  releaseTimer = window.setTimeout(release, 500)
}
onBeforeUnmount(release)
const choices = ref<string[]>([])
watch(
  [() => props.question.id, () => props.shuffle],
  () => {
    const opts = [...props.question.options]
    if (props.shuffle)
      for (let i = opts.length - 1; i > 0; i--) {
        const j = Math.floor(Math.random() * (i + 1))
        ;[opts[i], opts[j]] = [opts[j], opts[i]]
      }
    choices.value = opts
  },
  { immediate: true },
)
const correct = computed(() =>
  props.showResult && (props.correctAnswer || props.question.standard_answer)
    ? (props.correctAnswer || props.question.standard_answer).split('\n')
    : [],
)
const selected = computed(() =>
  props.question.kind === 'multiple'
    ? props.modelValue.split('\n').filter(Boolean)
    : [props.modelValue],
)
function choose(opt: string, event: MouseEvent) {
  const mismatched =
    event.detail > 0 && pressed !== undefined && pressed !== opt
  release()
  if (
    mismatched ||
    props.disabled ||
    (props.question.kind !== 'multiple' && props.modelValue === opt)
  )
    return
  const next = new Set(selected.value)
  if (next.has(opt)) next.delete(opt)
  else next.add(opt)
  emit(
    'update:modelValue',
    props.question.kind === 'multiple' ? [...next].join('\n') : opt,
  )
  emit('select')
}
</script>
<template>
  <div class="options" v-if="choices.length">
    <p class="muted" v-if="question.kind === 'multiple'">
      多选题，可选择多个答案
    </p>
    <button
      v-for="(opt, i) in choices"
      :key="opt"
      class="line row"
      :class="{
        'is-current': selected.includes(opt),
        correct: correct.includes(opt),
        incorrect:
          correct.length && selected.includes(opt) && !correct.includes(opt),
      }"
      :aria-pressed="selected.includes(opt)"
      :disabled="disabled"
      type="button"
      @pointerdown="press($event, opt)"
      @pointercancel="release"
      @click="choose(opt, $event)"
    >
      <b>{{ String.fromCharCode(65 + i) }}</b><span class="grow"
        >{{ opt
        }}<span class="zh" v-if="translated">{{
          translated[question.options.indexOf(opt)]
        }}</span></span
      ><span class="status">{{
        correct.includes(opt)
          ? '✓ 正确'
          : selected.includes(opt)
            ? correct.length
              ? '✕ 误选'
              : '已选'
            : ''
      }}</span>
    </button>
  </div>
  <textarea
    v-else
    :rows="question.kind === 'blank' ? 3 : 8"
    :disabled="disabled"
    :placeholder="
      question.language === 'en' ? 'Answer in English…' : '输入答案…'
    "
    :value="modelValue"
    @input="
      emit('update:modelValue', ($event.target as HTMLTextAreaElement).value)
    "
    maxlength="10000"
  />
</template>
<style scoped>
.zh {
  display: block;
  font-weight: 400;
  color: #485048;
  font-size: 15px;
  margin-top: 5px;
}
.ef .options .line {
  font-family: Arial, 'Microsoft YaHei', sans-serif;
}
.ef .options .line {
  display: flex;
  flex-wrap: nowrap;
  touch-action: manipulation;
  transform: none;
  transition: none;
  -webkit-tap-highlight-color: transparent;
  border-left: 4px solid transparent;
  align-items: center;
  gap: 10px;
  width: 100%;
  padding: 16px 12px;
  line-height: 1.65;
}
.ef .options .line .grow {
  flex: 1 1 0;
  overflow-wrap: anywhere;
}
.ef .options .line .status {
  flex: 0 0 3.4em;
  text-align: right;
  font-size: 13px;
}
@media (hover: none) {
  .ef .options .line:not(.correct):not(.incorrect):not(.is-current):hover {
    background: transparent;
  }
  .ef .options .line b {
    padding-right: 0;
  }
}
.ef .options .line.is-current {
  border-left-color: var(--ef-ink);
  background: var(--ef-mark);
}
.ef .options .line.correct {
  background: #e2efda;
  border-left: 4px solid #436d36;
}
.ef .options .line.incorrect {
  background: #fae4df;
  border-left: 4px solid #a94a33;
}
.ef .options .line:disabled {
  opacity: 1;
  cursor: default;
}
.ef
  .options
  .line:disabled:not(.correct):not(.incorrect):not(.is-current):hover {
  background: transparent;
}
@media (max-width: 760px) {
  .ef .options .line {
    padding: 12px 8px;
    gap: 8px;
    line-height: 1.5;
  }
  .ef .options .line > span:last-child:not(.grow) {
    font-size: 12px;
    flex-shrink: 0;
  }
}
</style>
