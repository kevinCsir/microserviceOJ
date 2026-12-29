<script setup lang="ts">
import { computed, onMounted, onUnmounted, ref } from 'vue'
import { errorMessage, listProblems, type Problem } from '../../api/oj'

const problems = ref<Problem[]>([])
const query = ref('')
const min = ref<number | ''>('')
const max = ref<number | ''>('')
function resetDifficulty() {
  min.value = ''
  max.value = ''
}
const loading = ref(true)
const error = ref('')
const controller = new AbortController()
const filtered = computed(() => {
  const keyword = query.value.trim().toLowerCase()
  return problems.value.filter(
    ({ task_id, task_name, difficulty }) =>
      (min.value === '' || (difficulty !== null && difficulty >= min.value)) &&
      (max.value === '' || (difficulty !== null && difficulty <= max.value)) &&
      (String(task_id).includes(keyword) ||
        task_name.toLowerCase().includes(keyword)),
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
    <div class="contest-controls">
      难度区间<input
        v-model.number="min"
        type="number"
        placeholder="最低难度"
        aria-label="最低难度"
      />–<input
        v-model.number="max"
        type="number"
        placeholder="最高难度"
        aria-label="最高难度"
      /><button
        v-if="min !== '' || max !== ''"
        class="text-button"
        @click="resetDifficulty"
      >
        清空
      </button>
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
            <span class="muted" style="margin-left: auto"
              >难度 {{ problem.difficulty ?? '—' }}</span
            >
            <span class="row-arrow" style="margin-left: 4px" aria-hidden="true"
              >›</span
            >
          </RouterLink>
        </li>
      </ul>
    </section>
  </main>
</template>
