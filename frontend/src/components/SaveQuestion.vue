<script setup lang="ts">
import { Star } from 'lucide-vue-next'
import type { useFavorites } from '../favorites'
import { computed } from 'vue'
const props = defineProps<{
  state: ReturnType<typeof useFavorites>
  qid: number
}>()
const saved = computed(() => props.state.ids.value.includes(props.qid))
</script>
<template>
  <button
    type="button"
    class="save-question"
    :aria-pressed="saved"
    :aria-label="saved ? '取消收藏' : '收藏题目'"
    :disabled="!state.ready.value || state.pending.value.has(qid)"
    @click="state.toggle(qid)"
  >
    <Star :size="16" :fill="saved ? 'currentColor' : 'none'" />{{
      saved ? '已收藏' : '收藏'
    }}
  </button>
</template>
<style scoped>
.save-question {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  padding: 0 13px;
  min-height: 40px;
  font: inherit;
  font-weight: 700;
  font-size: 14px;
  clip-path: var(--cut);
  color: var(--ef-ink);
  background: var(--ef-chip);
  border: none;
  cursor: pointer;
}
.save-question[aria-pressed='true'] {
  background: var(--ef-signal);
}
.save-question:disabled {
  opacity: 0.55;
}
.save-question:focus-visible {
  box-shadow: inset 0 0 0 2px currentColor;
}
</style>
