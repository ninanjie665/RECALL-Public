export const kinds: Record<string, string> = {
  multiple: '多选题',
  essay: '论述题',
  other: '未分类',
  short: '简答题',
  definition: '名词解释',
  choice: '单项选择',
  boolean: '判断题',
  blank: '填空题',
  matching: '匹配题',
}
export const origins: Record<string, string> = {
  teacher: '教师指定',
  material: '资料原文',
  inferred: '推测与拓展',
  codex_import: 'Codex 整理',
  platform_ai: '平台 AI',
  teacher_provided: '教师提供',
  manually_edited: '人工修改',
}
export const states: Record<string, string> = {
  pending: '处理中',
  approved: '已发布',
  modified: '已修改',
  duplicate: '重复',
  rejected: '已拒绝',
  queued: '排队中',
  running: '处理中',
  done: '已完成',
  ready: '已解析',
  failed: '失败',
}
export const langs: Record<string, string> = {
  en: '英文',
  zh: '中文',
  both: '双语辅助',
}
export const modes: Record<string, string> = {
  practice: '随机抽题',
  exam: '模拟考试',
  memory: '记忆训练',
}
export const date = (s: string) =>
  new Date(s).toLocaleString('zh-CN', { hour12: false })
export const status = (a: any) =>
  !a.submitted ? '继续作答' : a.score == null ? '待评分' : a.score + ' / 100'
