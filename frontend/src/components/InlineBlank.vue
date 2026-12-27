<script setup lang="ts">
import { computed } from 'vue'
const props = defineProps<{
  stem: string
  modelValue: string
  disabled?: boolean
  language: string
}>()
const emit = defineEmits<{ 'update:modelValue': [value: string]; submit: [] }>()
const parts = computed(() => props.stem.split(/_{2,}/))
</script>
<template>
  <h2>
    {{ parts[0]
    }}<input
      type="text"
      aria-label="填空答案"
      autocomplete="off"
      autocapitalize="off"
      :spellcheck="false"
      :lang="language"
      :disabled="disabled"
      :value="modelValue"
      :style="{ width: Math.max(9, Array.from(modelValue).length + 2) + 'ch' }"
      maxlength="10000"
      @input="
        emit('update:modelValue', ($event.target as HTMLInputElement).value)
      "
      @keydown.enter="!$event.isComposing && emit('submit')"
    />{{ parts[1] }}
  </h2>
</template>
<style scoped>
.ef h2 input {
  display: inline-block;
  max-width: 100%;
  min-width: 0;
  min-height: 40px;
  padding: 0 4px;
  font: inherit;
  color: inherit;
  text-align: center;
  border: 0;
  border-bottom: 2px solid currentColor;
  border-radius: 0;
  background: #f4f6ed;
  vertical-align: baseline;
}
.ef h2 input:focus {
  outline: 2px solid var(--ef-signal);
  background: white;
}
</style>
