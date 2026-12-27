<script setup lang="ts">
import { defineAsyncComponent as lazyFormula } from 'vue'
const RichText = lazyFormula(() => import('../components/RichText.vue'))
defineProps<{ a: any }>()
</script>
<template>
  <div v-if="a.grade" class="stack section">
    <div v-if="a.original_excerpt">
      <h3>讲义原文</h3>
      <small>{{ a.source_reference }}</small>
      <p class="prose" style="white-space: pre-wrap">
        {{ a.original_excerpt }}
      </p>
    </div>
    <div class="row">
      <b class="score">{{
        a.grade.method === 'unanswered'
          ? '不计分'
          : a.grade.score == null
            ? '待评分'
            : a.grade.score + ' / 10'
      }}</b><span class="ef-state">{{
        a.grade.method === 'unanswered'
          ? '暂无参考答案'
          : a.grade.method === 'ai'
            ? 'AI 批改'
            : a.grade.method === 'program'
              ? '自动评分'
              : '待重试'
      }}</span>
    </div>
    <div
      v-for="[k, v] in [
        ['reasons', '评分依据'],
        ['missing', '遗漏关键词'],
        ['knowledge_errors', '知识与逻辑错误'],
        ['language_errors', '语言与术语问题'],
      ]"
    >
      <template v-if="a.grade[k]?.length"
        ><h3>{{ v }}</h3>
        <p v-for="t in a.grade[k]">{{ t }}</p></template
      >
    </div>
    <p v-if="a.grade.suggestion">{{ a.grade.suggestion }}</p>
    <div>
      <h3>
        {{
          a.origin === 'inferred'
            ? a.kind === 'choice'
              ? 'AI 参考答案（非原题提供）'
              : '整理参考答案（非教材原文）'
            : '参考答案'
        }}
      </h3>
      <RichText
        v-if="a.standard_answer?.includes('$$')"
        :text="a.standard_answer"
      />
      <p v-else class="prose">{{ a.standard_answer || '暂无参考答案' }}</p>
      <p v-if="a.explanation">解析 · {{ a.explanation }}</p>
    </div>
    <div>
      <h3>评分细则</h3>
      <p v-for="r in a.scoring_rubric">{{ r.points }} 分 / {{ r.point }}</p>
    </div>
    <p class="muted">{{ a.source_reference }}</p>
  </div>
</template>
