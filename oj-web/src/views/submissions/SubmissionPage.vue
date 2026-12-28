<script setup lang="ts">
import { onMounted, onUnmounted, ref } from 'vue'
import { useRoute } from 'vue-router'
import {
  errorMessage,
  getSubmission,
  type SubmissionDetail,
} from '../../api/oj'
import { judgeLabel, submissionLabel } from '../../utils/judge'

const id = String(useRoute().params.id)
const controller = new AbortController()
const submission = ref<SubmissionDetail>()
const error = ref('')
let timer: ReturnType<typeof setTimeout> | undefined

async function refresh() {
  error.value = ''
  try {
    const item = await getSubmission(id, controller.signal)
    if (controller.signal.aborted) return
    submission.value = item
    if (item.status === 'QUEUED' || item.status === 'JUDGING')
      timer = setTimeout(refresh, 2000)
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
    <RouterLink class="back-link" :to="{ name: 'submissions' }"
      >‹ 返回提交记录</RouterLink
    >
    <div class="page-heading">
      <h1>提交 #{{ id }}</h1>
    </div>
    <p v-if="error" class="error-text" role="alert">
      {{ error }}
      <button type="button" class="text-button" @click="refresh">重试</button>
    </p>
    <template v-else-if="submission">
      <p role="status" :class="{ accepted: submission.result === 'ACCEPTED' }">
        {{ submissionLabel(submission) }}
      </p>
      <RouterLink :to="{ name: 'problem', params: { id: submission.task_id } }"
        >查看题目 #{{ submission.task_id }}</RouterLink
      >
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
