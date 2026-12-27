<script setup lang="ts">
import { ref, onMounted, onBeforeUnmount } from 'vue'
import { api } from '../api'
const props = defineProps<{
  source: number
  block: { asset: string; page: number }
}>()
const host = ref<HTMLElement>(),
  src = ref(''),
  failed = ref(false)
let observer: IntersectionObserver | undefined
async function load() {
  observer?.disconnect()
  failed.value = false
  try {
    src.value = (
      await api('/study/figures/' + props.source + '/' + props.block.asset)
    ).url
  } catch {
    failed.value = true
  }
}
onMounted(() => {
  if (!window.IntersectionObserver) return load()
  observer = new IntersectionObserver(
    (entries) => {
      if (entries.some((e) => e.isIntersecting)) load()
    },
    { rootMargin: '300px' },
  )
  observer.observe(host.value!)
})
onBeforeUnmount(() => observer?.disconnect())
</script>
<template>
  <figure ref="host">
    <img v-if="src" :src="src" :alt="'原课件第 ' + block.page + ' 页插图'" />
    <button v-else-if="failed" class="ef-chip" @click="load">
      重试加载插图
    </button>
    <figcaption class="muted">课件插图 · P. {{ block.page }}</figcaption>
  </figure>
</template>
<style scoped>
figure {
  min-height: 42px;
  text-align: center;
  margin: 18px 0;
}
img {
  max-width: 100%;
  max-height: 65vh;
  object-fit: contain;
}
figcaption {
  font-size: 13px;
}
</style>
