<script setup lang="ts">
import { computed, onMounted, onUnmounted, ref } from 'vue'
import { errorMessage, listProblems, type Problem } from '../../api/oj'

const problems = ref<Problem[]>([])
const query = ref('')
const loading = ref(true)
const error = ref('')
const controller = new AbortController()
const filtered = computed(() => {
  const keyword = query.value.trim().toLowerCase()
  return problems.value.filter(
    ({ task_id, task_name }) =>
      String(task_id).includes(keyword) ||
      task_name.toLowerCase().includes(keyword),
  )
})

onMounted(async () => {
  try {
    problems.value = await listProblems(controller.signal)
  } catch (cause) {
    if (!controller.signal.aborted) error.value = errorMessage(cause)
  } finally {
    loading.value = false
  }
})
onUnmounted(() => controller.abort())
</script>

<template>
  <main class="page-shell">
    <div class="page-heading">
      <h1>题库</h1>
      <label class="search-box">
        <span class="search-icon" aria-hidden="true"></span>
        <input
          v-model="query"
          type="search"
          aria-label="搜索题目"
          placeholder="搜索题号或题目名称"
        />
      </label>
    </div>
    <p v-if="loading" class="muted" role="status">正在加载题目…</p>
    <p v-else-if="error" class="error-text" role="alert">{{ error }}</p>
    <section v-else aria-label="题目列表">
      <div class="problem-list-heading">
        题目 <span>{{ filtered.length }}</span>
      </div>
      <p v-if="!filtered.length" class="muted">
        {{ query.trim() ? '没有找到匹配的题目' : '暂无题目' }}
      </p>
      <ul v-else class="problem-list">
        <li v-for="problem in filtered" :key="problem.task_id">
          <RouterLink
            :to="{ name: 'problem', params: { id: problem.task_id } }"
          >
            <span class="problem-id">{{ problem.task_id }}.</span>
            {{ problem.task_name }}
            <span class="row-arrow" aria-hidden="true">›</span>
          </RouterLink>
        </li>
      </ul>
    </section>
  </main>
</template>
