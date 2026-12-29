<script setup lang="ts">
import { computed, defineAsyncComponent, watch, onUnmounted, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import {
  errorMessage,
  getProblem,
  sendSubmission,
  type ProblemDetail,
} from '../../api/oj'
import { useAuthStore } from '../../stores/auth'
import ProblemDescription from '../../components/ProblemDescription.vue'
import DifficultyStars from '../../components/DifficultyStars.vue'

const CodeEditor = defineAsyncComponent(
  () => import('../../components/CodeEditor.vue'),
)
const route = useRoute()
const router = useRouter()
const auth = useAuthStore()
const controller = new AbortController()
const problem = ref<ProblemDetail>()
const code = ref('')
const loadError = ref('')
const submitError = ref('')
const submitting = ref(false)
const contestId = computed(() => {
  const contest = route.query.contest
  if (typeof contest !== 'string' || !/^[1-9]\d*$/.test(contest)) return
  const id = Number(contest)
  return Number.isSafeInteger(id) ? id : undefined
})

const refresh = ref(0)
watch(
  [() => auth.token, contestId, refresh],
  async ([token, contest], previous, cleanup) => {
    const load = new AbortController()
    let timer: number | undefined
    cleanup(() => {
      load.abort()
      clearTimeout(timer)
    })
    if (token !== previous[0] || contest !== previous[1]) {
      problem.value = undefined
      submitError.value = ''
    }
    loadError.value = ''

    try {
      const data = await getProblem(
        String(route.params.id),
        load.signal,
        contest,
      )
      if (load.signal.aborted) return
      if ((data.contest_id ?? undefined) !== contest) {
        problem.value = undefined
        loadError.value = '题目入口与服务器返回的比赛信息不一致，请刷新后重试'
        return
      }
      problem.value = data
      if (
        data.contest_progress?.pending ||
        (data.seconds_to_end !== null && data.seconds_to_end > 0)
      ) {
        timer = window.setTimeout(
          () => refresh.value++,
          Math.min(
            data.contest_progress?.pending ? 2000 : 2147483647,
            data.seconds_to_end && data.seconds_to_end > 0
              ? data.seconds_to_end * 1000 + 200
              : 2000,
          ),
        )
      }
    } catch (cause) {
      if (!load.signal.aborted) {
        problem.value = undefined
        loadError.value = errorMessage(cause)
      }
    }
  },
  { immediate: true },
)
onUnmounted(() => controller.abort())

async function submit() {
  if (!problem.value || submitting.value || problem.value.submission_block)
    return
  submitError.value = ''
  if (!auth.token) {
    auth.open('login')
    return
  }
  if (!code.value.trim()) {
    submitError.value = '请先编写代码'
    return
  }
  const task = problem.value
  const contest = contestId.value
  submitting.value = true
  try {
    const { record_id } = await sendSubmission(
      task.task_id,
      code.value,
      controller.signal,
      contest,
    )
    if (
      !controller.signal.aborted &&
      auth.token &&
      contestId.value === contest
    ) {
      await router.push({
        name: 'submission',
        params: { id: record_id },
        query: contest ? { from: 'contest', contest } : { from: 'problems' },
      })
    }
  } catch (cause) {
    if (!controller.signal.aborted && auth.token) {
      submitError.value = errorMessage(cause)
      if (contestId.value) refresh.value++
    }
  } finally {
    submitting.value = false
  }
}
</script>

<template>
  <main class="page-shell problem-page">
    <RouterLink
      v-if="contestId"
      class="back-link"
      :to="{ name: 'contest', params: { id: contestId } }"
      >‹ 返回比赛</RouterLink
    >
    <RouterLink v-else class="back-link" :to="{ name: 'problems' }"
      >‹ 返回题库</RouterLink
    >
    <p v-if="loadError" class="error-text" role="alert">{{ loadError }}</p>
    <p v-else-if="!problem" class="muted" role="status">正在加载题目…</p>
    <div v-else class="workspace">
      <section class="panel">
        <div class="panel-bar">题目描述</div>
        <div class="panel-body">
          <h1>{{ problem.task_id }}. {{ problem.task_name }}</h1>
          <p class="muted">
            难度 <DifficultyStars :value="problem.difficulty" />
          </p>
          <p v-if="contestId" class="muted">比赛题 · 提交计入本场比赛</p>
          <ProblemDescription :description="problem.description" />
        </div>
      </section>
      <section class="panel">
        <div class="panel-bar">C++17</div>
        <Suspense>
          <CodeEditor v-model="code" />
          <template #fallback
            ><p class="panel-body muted" role="status">
              正在加载编辑器…
            </p></template
          >
        </Suspense>
        <div class="editor-actions">
          <p v-if="problem.submission_block" class="muted" role="status">
            {{ problem.submission_block }}
          </p>
          <p v-else-if="submitError" class="error-text" role="alert">
            {{ submitError }}
          </p>
          <button
            type="button"
            class="primary-button"
            :disabled="submitting || Boolean(problem.submission_block)"
            @click="submit"
          >
            {{ submitting ? '正在提交…' : '提交代码' }}
          </button>
        </div>
      </section>
    </div>
  </main>
</template>
