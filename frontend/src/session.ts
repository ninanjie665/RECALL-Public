import { defineStore } from 'pinia'
import { reactive } from 'vue'

export interface Turn {
  context: { point_id: number; question_id: number | null }
  title: string
  action: string
  question: string
  answer: string
  reference: string
  passages: { section: string; name: string; page: number }[]
}
function conversation() {
  return {
    turns: [] as Turn[],
    inputs: {} as Record<string, string>,
    notes: {} as Record<string, string>,
    chinese: true,
    busy: false,
    expanded: true,
    width: 345,
  }
}
// Session only. A hard reload or logout clears unsaved content.
export const useSession = defineStore('workspace', () => {
  const chats = reactive<Record<number, ReturnType<typeof conversation>>>({})
  const desks = reactive<
    Record<
      string,
      {
        answers: Record<number, string>
        feedback: Record<number, any>
        selected: number
        test: boolean
      }
    >
  >({})
  function chat(sid: number) {
    chats[sid] ??= conversation()
    return chats[sid]
  }
  function desk(sid: number, tab: string) {
    desks[sid + '-' + tab] ??= {
      answers: {},
      feedback: {},
      selected: 0,
      test: false,
    }
    return desks[sid + '-' + tab]
  }
  return { chat, desk }
})
