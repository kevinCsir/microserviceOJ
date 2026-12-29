<script setup lang="ts">
import { computed, onMounted, onUnmounted, ref } from 'vue'
import { errorMessage, listAdminProblems, type AdminProblem } from '../api/oj'

const problems = ref<AdminProblem[]>([])
const contestName = ref('')
const filtered = computed(() =>
  problems.value.filter(
    (p) =>
      !contestName.value ||
      p.contest_name?.toLowerCase().includes(contestName.value.toLowerCase()),
  ),
)
const loading = ref(true)
const listError = ref('')
const requests = new AbortController()

async function loadProblems() {
  loading.value = true
  listError.value = ''
  try {
    problems.value = await listAdminProblems(requests.signal)
  } catch (cause) {
    if (!requests.signal.aborted) listError.value = errorMessage(cause)
  } finally {
    loading.value = false
  }
}

function passRate(problem: AdminProblem) {
  if (!problem.judged_count) return '—'
  const percentage = (
    (problem.accepted_count / problem.judged_count) *
    100
  ).toFixed(1)
  return `${percentage}%（${problem.accepted_count}/${problem.judged_count}）`
}

onMounted(loadProblems)
onUnmounted(() => requests.abort())
</script>

<template>
  <main class="page-shell">
    <div class="page-heading">
      <h1>题目管理</h1>
      <div class="contest-controls">
        <RouterLink to="/admin/contests">比赛管理</RouterLink>
        <RouterLink class="primary-button" :to="{ name: 'admin-create' }"
          >添加题目</RouterLink
        >
      </div>
    </div>
    <div class="search-box">
      <input
        type="search"
        v-model.trim="contestName"
        placeholder="按比赛名称筛选"
        aria-label="按比赛名称筛选"
      />
    </div>
    <p v-if="loading" role="status">正在加载题目…</p>
    <template v-else-if="listError">
      <p class="error-text" role="alert">{{ listError }}</p>
      <button class="primary-button" type="button" @click="loadProblems">
        重试
      </button>
    </template>
    <p v-else-if="!filtered.length" class="muted">暂无题目</p>
    <div v-else class="table-wrap">
      <table class="data-table">
        <thead>
          <tr>
            <th scope="col">题号</th>
            <th scope="col">题目名称</th>
            <th>难度</th>
            <th>所属比赛</th>
            <th scope="col">提交人数</th>
            <th scope="col">总提交次数</th>
            <th scope="col">通过次数</th>
            <th scope="col">提交通过率</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="problem in filtered" :key="problem.task_id">
            <td>{{ problem.task_id }}</td>
            <td>
              <RouterLink
                :to="{ name: 'problem', params: { id: problem.task_id } }"
                >{{ problem.task_name }}</RouterLink
              >
              <RouterLink
                class="edit-link"
                :to="{ name: 'admin-edit', params: { id: problem.task_id } }"
                >修改</RouterLink
              >
            </td>
            <td>{{ problem.difficulty ?? '—' }}</td>
            <td>
              <RouterLink
                v-if="problem.contest_id"
                :to="'/admin/contests/' + problem.contest_id + '/edit'"
                >{{ problem.contest_name }}</RouterLink><span v-else>—</span>
            </td>
            <td>{{ problem.submitter_count }}</td>
            <td>{{ problem.submission_count }}</td>
            <td>{{ problem.accepted_count }}</td>
            <td>{{ passRate(problem) }}</td>
          </tr>
        </tbody>
      </table>
    </div>
  </main>
</template>

<style scoped>
.data-table th {
  white-space: nowrap;
}
.edit-link {
  margin-left: 10px;
  color: var(--muted);
  font-size: 13px;
}
</style>
