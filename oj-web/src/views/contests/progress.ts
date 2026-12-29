import {
  listSubmissions,
  type ContestDetail,
  type Submission,
} from '../../api/oj'

export interface ContestTaskProgress extends Pick<
  Submission,
  'record_id' | 'status' | 'result'
> {
  submitted: number
  accepted: number
  judged: number
  pending: number
}

// The existing API orders by record ID descending and returns MySQL UTC
// timestamps without a zone. This is a time-window summary, not an entry flag.
export async function loadProgress(
  contest: ContestDetail,
  userId: number,
  signal: AbortSignal,
) {
  const start = Date.parse(contest.start_time)
  const end = Date.parse(contest.end_time)
  const tasks = new Set(contest.tasks.map((t) => t.task_id))
  const progress = new Map<number, ContestTaskProgress>()
  const seen = new Set<number>()
  for (let page = 1; !signal.aborted; page++) {
    const { items, total } = await listSubmissions(page, signal, {
      user_id: userId,
      page_size: 100,
    })
    for (const item of items) {
      const time = Date.parse(item.created_at + 'Z')
      if (time < start) return progress
      if (
        !(time < end) ||
        !tasks.has(item.task_id) ||
        item.user_id !== userId ||
        seen.has(item.record_id)
      )
        continue
      seen.add(item.record_id)
      const stats = progress.get(item.task_id) ?? {
        record_id: item.record_id,
        status: item.status,
        result: item.result,
        submitted: 0,
        accepted: 0,
        judged: 0,
        pending: 0,
      }
      stats.submitted++
      if (item.status === 'QUEUED' || item.status === 'JUDGING') stats.pending++
      if (item.status === 'SUCCESS' && item.result !== 'SYSTEM_ERROR') {
        stats.judged++
        if (item.result === 'ACCEPTED') stats.accepted++
      }
      progress.set(item.task_id, stats)
    }
    if (!items.length || page * 100 >= total) break
  }
  return progress
}
