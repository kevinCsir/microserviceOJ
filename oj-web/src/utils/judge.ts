import type { Submission } from '../api/oj'

const labels: Record<string, string> = {
  QUEUED: '排队中',
  JUDGING: '判题中',
  SUCCESS: '判题完成',
  ERROR: '判题失败',
  ACCEPTED: '通过',
  WRONG_ANSWER: '答案错误',
  COMPILE_ERROR: '编译错误',
  RUNTIME_ERROR: '运行错误',
  TIME_LIMIT_EXCEEDED: '超出时间限制',
  SYSTEM_ERROR: '系统错误',
  NOT_RUN: '未运行',
}

export const judgeLabel = (value: string) => labels[value] ?? value
export const submissionLabel = (item: Submission) =>
  judgeLabel(item.result ?? item.status)
