<script setup lang="ts">
import { computed, onMounted, onUnmounted, ref } from 'vue'
import { useRoute } from 'vue-router'
import {
  errorMessage,
  getAccount,
  getProblem,
  getSubmission,
  listSubmissions,
  type SubmissionDetail,
} from '../../api/oj'
import { useAuthStore } from '../../stores/auth'
import { judgeLabel, submissionLabel } from '../../utils/judge'

const route = useRoute()
const auth = useAuthStore()
const id = String(route.params.id)
const controller = new AbortController()
const submission = ref<SubmissionDetail>()
const error = ref('')
const taskName = ref('')
const rate = ref<{ accepted: number; judged: number }>()
const rateError = ref('')
const rateLoading = ref(false)
const fromProfile = computed(() => route.query.from === 'profile')
const contestId = computed(() => {
  const fallback = route.query.contest
  return (
    submission.value?.contest_id ??
    (typeof fallback === 'string' && /^[1-9]\d*$/.test(fallback)
      ? fallback
      : null)
  )
})
const submittedAt = computed(
  () => submission.value?.created_at.replace('T', ' ').slice(0, 19) ?? '',
)
const rateLabel = computed(() => {
  if (!rate.value?.judged) return '暂无有效判题'
  const { accepted, judged } = rate.value
  const percent = new Intl.NumberFormat('zh-CN', {
    style: 'percent',
    maximumFractionDigits: 1,
  })
  return `${percent.format(accepted / judged)}（${accepted}/${judged}）`
})
let timer: ReturnType<typeof setTimeout> | undefined

async function loadTaskName(taskId: number) {
  try {
    const problem = await getProblem(String(taskId), controller.signal)
    taskName.value = problem.task_name
  } catch {
    // Keep the problem ID visible if the title cannot be loaded.
  }
}

async function loadRate(item: SubmissionDetail) {
  const { signal } = controller
  rateLoading.value = true
  rateError.value = ''
  try {
    const account = auth.account ?? (await getAccount(signal))
    if (signal.aborted) return
    const filters = {
      task_id: item.task_id,
      contest_id: item.contest_id ?? undefined,
      practice_only: item.contest_id === null ? true : undefined,
      user_id: account.user_id,
      status: 'SUCCESS',
      page_size: 1,
    } as const
    const [finished, accepted, systemErrors] = await Promise.all([
      listSubmissions(1, signal, filters),
      listSubmissions(1, signal, { ...filters, result: 'ACCEPTED' }),
      listSubmissions(1, signal, { ...filters, result: 'SYSTEM_ERROR' }),
    ])
    if (signal.aborted) return
    const judged = finished.total - systemErrors.total
    if (judged < accepted.total) {
      rateError.value = '提交记录已更新，请重试'
      return
    }
    rate.value = { accepted: accepted.total, judged }
  } catch (cause) {
    if (!signal.aborted) rateError.value = errorMessage(cause)
  } finally {
    if (!signal.aborted) rateLoading.value = false
  }
}

async function refresh() {
  error.value = ''
  try {
    const item = await getSubmission(id, controller.signal)
    if (controller.signal.aborted) return
    if (!submission.value) void loadTaskName(item.task_id)
    submission.value = item
    if (item.status === 'QUEUED' || item.status === 'JUDGING') {
      timer = setTimeout(refresh, 2000)
    } else {
      void loadRate(item)
    }
  } catch (cause) {
    if (!controller.signal.aborted) error.value = errorMessage(cause)
  }
}

onMounted(refresh)
onUnmounted(() => {
  clearTimeout(timer)
  controller.abort()
})
</script>

<template>
  <main class="page-shell">
    <RouterLink v-if="fromProfile" class="back-link" :to="{ name: 'profile' }"
      >‹ 返回我的主页</RouterLink
    >
    <RouterLink
      v-else-if="route.query.from === 'contest' && contestId"
      class="back-link"
      :to="{ name: 'contest', params: { id: contestId } }"
      >‹ 返回比赛</RouterLink
    >
    <RouterLink
      v-else-if="route.query.from === 'problems'"
      class="back-link"
      :to="{ name: 'problems' }"
      >‹ 返回题库</RouterLink
    >
    <RouterLink
      v-else
      class="back-link"
      :to="{ name: 'submissions', query: { page: route.query.page } }"
      >‹ 返回提交记录</RouterLink
    >
    <div class="page-heading">
      <h1>
        {{
          taskName ||
          (submission ? `题目 #${submission.task_id}` : `提交 #${id}`)
        }}
      </h1>
      <RouterLink
        v-if="submission && !contestId"
        class="text-button muted"
        :to="{ name: 'problem', params: { id: submission.task_id } }"
        >查看题目 ›</RouterLink
      >
    </div>
    <p v-if="error" class="error-text" role="alert">
      {{ error }}
      <button type="button" class="text-button" @click="refresh">重试</button>
    </p>
    <template v-else-if="submission">
      <p class="submission-meta muted">
        提交 #{{ id }} ·
        <strong
          role="status"
          :class="{ accepted: submission.result === 'ACCEPTED' }"
          >{{ submissionLabel(submission) }}</strong
        >
      </p>
      <dl class="submission-summary">
        <div>
          <dt>提交时间</dt>
          <dd>
            <time :datetime="submission.created_at">{{ submittedAt }}</time>
          </dd>
        </div>
        <div>
          <dt>
            {{ submission.contest_id ? '本场提交通过率' : '我的提交通过率' }}
          </dt>
          <dd v-if="rateLoading" class="muted" role="status">正在统计…</dd>
          <dd v-else-if="rateError" class="error-text" role="alert">
            {{ rateError }}
            <button
              class="text-button"
              type="button"
              @click="loadRate(submission)"
            >
              重试
            </button>
          </dd>
          <dd v-else>{{ rate ? rateLabel : '判题完成后统计' }}</dd>
        </div>
      </dl>
      <table v-if="submission.record_info.length" class="data-table">
        <thead>
          <tr>
            <th>测试点</th>
            <th>结果</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="test in submission.record_info" :key="test.index">
            <td>{{ test.index }}</td>
            <td>{{ judgeLabel(test.result) }}</td>
          </tr>
        </tbody>
      </table>
    </template>
    <p v-else class="muted" role="status">正在加载提交结果…</p>
  </main>
</template>

<style scoped>
.submission-meta {
  margin-top: -10px;
  font-size: 14px;
}
.submission-summary {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(min(220px, 100%), 1fr));
  gap: 12px;
  margin: 18px 0 24px;
}
.submission-summary > div {
  padding: 14px 16px;
  border: 1px solid var(--line);
  border-radius: 10px;
}
dt {
  color: var(--muted);
  font-size: 13px;
}
dd {
  margin: 6px 0 0;
  font-weight: 600;
}
.page-heading a {
  flex: none;
}
</style>
