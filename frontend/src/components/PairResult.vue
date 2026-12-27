<script setup lang="ts">
defineProps<{ a: any; bilingual?: boolean }>()
</script>
<template>
  <div class="pairs">
    <strong
      >配对正确 {{ a.grade.pairs.filter(Boolean).length }} /
      {{ a.terms.length }}　·　{{ a.grade.score }} / 10 分</strong
    >
    <section
      v-for="(t, i) in a.terms as string[]"
      :key="i"
      :class="{ miss: !a.grade.pairs[i] }"
    >
      <b>{{ i + 1 }}. {{ t }} {{ bilingual ? a.match_zh?.terms[i] : '' }}</b>
      <p>
        {{
          a.grade.pairs[i]
            ? '✓ 正确'
            : '✕ ' +
              (a.value[i] && a.value[i] !== '-'
                ? '你的选择 ' + a.value[i]
                : '未配对')
        }}　·　正确答案 {{ a.standard_answer[i] }}
      </p>
      <div>{{ a.options['ABCDE'.indexOf(a.standard_answer[i])] }}</div>
      <div v-if="bilingual">
        {{ a.match_zh?.options['ABCDE'.indexOf(a.standard_answer[i])] }}
      </div>
      <p v-if="a.pair_explanations[i]">
        原始解析　{{ a.pair_explanations[i] }}
      </p>
      <p v-if="a.pair_notes[i]">
        <small>AI 补充解析</small>　{{ a.pair_notes[i] }}
      </p>
    </section>
  </div>
</template>
<style scoped>
.pairs {
  display: grid;
  gap: 12px;
  overflow-wrap: anywhere;
}
section {
  border-left: 3px solid #40744c;
  background: #edf3ea;
  padding: 14px;
  font:
    16px/1.6 Arial,
    'Microsoft YaHei',
    sans-serif;
}
.miss {
  border-color: #b74325;
  background: #fff1eb;
}
section p {
  margin: 5px 0;
  font-size: 14px;
}
</style>
