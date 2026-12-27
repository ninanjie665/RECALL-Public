<script setup lang="ts">
defineProps<{ value: number; total: number; label: string }>()
</script>
<template>
  <div
    class="meter-track"
    role="meter"
    :aria-label="label"
    :aria-valuenow="value"
    aria-valuemin="0"
    :aria-valuemax="total || 1"
  >
    <i
      :style="{ width: Math.min(100, (100 * value) / (total || 1)) + '%' }"
    ></i>
  </div>
</template>
<style scoped>
.meter-track {
  height: 5px;
  background: #dfe2d8;
  mask: repeating-linear-gradient(
    90deg,
    #000 0 calc(100% / 24 - 2px),
    transparent 0 calc(100% / 24)
  );
}
i {
  display: block;
  height: 100%;
  background: var(--ef-ink);
}
@media (prefers-reduced-motion: no-preference) {
  i {
    transition: width 0.18s var(--ef-snap);
  }
}
</style>
