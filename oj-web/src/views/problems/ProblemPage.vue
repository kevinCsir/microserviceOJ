<script setup lang="ts">
import { defineAsyncComponent, onMounted, onUnmounted, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import {
  errorMessage,
  getProblem,
  sendSubmission,
  type ProblemDetail,
} from '../../api/oj'
import { useAuthStore } from '../../stores/auth'
import ProblemDescription from '../../components/ProblemDescription.vue'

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

onMounted(async () => {
  try {
    problem.value = await getProblem(String(route.params.id), controller.signal)
  } catch (cause) {
    if (!controller.signal.aborted) loadError.value = errorMessage(cause)
  }
})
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
      await router.push({ name: 'submission', params: { id: record_id } })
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
    <RouterLink class="back-link" :to="{ name: 'problems' }"
      >‹ 返回题库</RouterLink
    >
    <p v-if="loadError" class="error-text" role="alert">{{ loadError }}</p>
    <p v-else-if="!problem" class="muted" role="status">正在加载题目…</p>
    <div v-else class="workspace">
      <section class="panel">
        <div class="panel-bar">题目描述</div>
        <div class="panel-body">
          <h1>{{ problem.task_id }}. {{ problem.task_name }}</h1>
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
