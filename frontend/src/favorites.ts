import { ref, onMounted } from 'vue'
import { api } from './api'

export function useFavorites() {
  const ids = ref<number[]>([])
  const ready = ref(false)
  const pending = ref(new Set<number>())
  onMounted(async () => {
    ids.value = await api('/favorites')
    ready.value = true
  })
  async function toggle(id: number) {
    if (!ready.value || pending.value.has(id)) return
    pending.value.add(id)
    try {
      const saved = !ids.value.includes(id)
      await api('/favorites/' + id, { saved })
      ids.value = saved ? [id, ...ids.value] : ids.value.filter((x) => x !== id)
    } finally {
      pending.value.delete(id)
    }
  }
  return { ids, ready, pending, toggle }
}
