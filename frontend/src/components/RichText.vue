<script lang="ts">
import { computed } from 'vue'
import MarkdownIt from 'markdown-it'
import katex from 'katex'

const md = new MarkdownIt({ html: false, breaks: true }).disable([
  'image',
  'link',
  'autolink',
])
function formula(tex: string, displayMode: boolean) {
  return katex.renderToString(tex, {
    displayMode,
    throwOnError: false,
    trust: false,
    maxSize: 12,
    maxExpand: 500,
    output: 'mathml',
  })
}
md.inline.ruler.before('escape', 'formula', (state, silent) => {
  const pos = state.pos
  const start = ['$$', '\\[', '\\(', '$'].find((x) =>
    state.src.startsWith(x, pos),
  )
  if (!start) return false
  const end = start === '\\[' ? '\\]' : start === '\\(' ? '\\)' : start
  const stop = state.src.indexOf(end, pos + start.length)
  if (stop <= pos + start.length) return false
  const tex = state.src.slice(pos + start.length, stop)
  if (start === '$' && /^\s|\s$|\n/.test(tex)) return false
  if (!silent) {
    const token = state.push('formula', '', 0)
    token.content = tex
    token.block = start === '$$' || start === '\\['
  }
  state.pos = stop + end.length
  return true
})
md.renderer.rules.formula = (tokens, i) =>
  formula(tokens[i].content, tokens[i].block)
</script>
<script setup lang="ts">
const props = defineProps<{ text: string; plain?: boolean }>()
const html = computed(() =>
  props.plain
    ? formula(props.text.replace(/^\$\$?|\$\$?$/g, ''), true)
    : md.render(props.text),
)
</script>
<template><div class="rich" v-html="html" /></template>
<style scoped>
.rich {
  min-width: 0;
  max-width: 100%;
  overflow-wrap: anywhere;
  line-height: 1.75;
}
.rich :deep(pre),
.rich :deep(.katex),
.rich :deep(table) {
  max-width: 100%;
  display: block;
  overflow: auto;
}
.rich :deep(.katex) {
  display: inline-block;
  vertical-align: middle;
}
.rich :deep(pre) {
  padding: 12px;
  background: var(--ef-paper);
  white-space: pre;
  font:
    14px/1.65 Consolas,
    monospace;
}
.rich :deep(:is(th, td)) {
  border: 1px solid var(--ef-rule);
  padding: 5px;
}
.rich :deep(:is(h1, h2, h3)) {
  font-size: 17px;
  margin: 10px 0;
}
.rich :deep(:is(ol, ul)) {
  padding-inline-start: 20px;
}
.rich :deep(p) {
  margin-block: 6px;
}
.rich :deep(.katex:has(math[display='block'])) {
  display: block;
  padding: 10px 8px;
  background: var(--ef-paper);
  font-size: 1.14em;
  overflow-x: auto;
}
.rich :deep(math[display='block']) {
  width: max-content;
  margin: 0 auto;
}
</style>
