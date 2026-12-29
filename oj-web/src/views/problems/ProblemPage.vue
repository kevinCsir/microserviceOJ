<script setup lang="ts">
import { defineAsyncComponent, watch, onUnmounted, ref } from 'vue'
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

const refresh = ref(0)
watch(
  [() => auth.token, refresh],
  async (_, __, cleanup) => {
    const load = new AbortController()
    let timer: number | undefined
    cleanup(() => {
      load.abort()
      clearTimeout(timer)
    })
    problem.value = undefined
    loadError.value = ''

    try {
      const data = await getProblem(String(route.params.id), load.signal)
      if (load.signal.aborted) return
      problem.value = data
      if (data.seconds_to_end !== null && data.seconds_to_end > 0) {
        timer = window.setTimeout(
          () => refresh.value++,
          Math.min(2147483647, data.seconds_to_end * 1000 + 200),
        )
      }
    } catch (cause) {
      if (!load.signal.aborted) loadError.value = errorMessage(cause)
    }
  },
  { immediate: true },
)
onUnmounted(() => controller.abort())

async function submit() {
  if (!problem.value || submitting.value) return
  submitError.value = ''
  if (!auth.token) {
    auth.open('login')
    return
  }
  if (!code.value.trim()) {
    submitError.value = '请先编写代码'
    return
  }
  submitting.value = true
  try {
    const { record_id } = await sendSubmission(
      problem.value.task_id,
      code.value,
      controller.signal,
    )
    if (!controller.signal.aborted && auth.token) {
      const contest = problem.value?.contest_id
      await router.push({
        name: 'submission',
        params: { id: record_id },
        query: contest ? { from: 'contest', contest } : { from: 'problems' },
      })
    }
  } catch (cause) {
    if (!controller.signal.aborted && auth.token)
      submitError.value = errorMessage(cause)
  } finally {
    submitting.value = false
  }
}
</script>

<template>
  <main class="page-shell problem-page">
    <RouterLink
      v-if="problem?.contest_id"
      class="back-link"
      :to="'/contests/' + problem.contest_id"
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
          <p v-if="submitError" class="error-text" role="alert">
            {{ submitError }}
          </p>
          <button
            type="button"
            class="primary-button"
            :disabled="submitting"
            @click="submit"
          >
            {{ submitting ? '正在提交…' : '提交代码' }}
          </button>
        </div>
      </section>
    </div>
  </main>
</template>
