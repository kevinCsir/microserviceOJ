<script setup lang="ts">
import { ref, watch, onUnmounted } from 'vue'
import { useRoute } from 'vue-router'
import {
  getContest,
  registerContest,
  errorMessage,
  statusLabels,
  type ContestDetail,
} from '../../api/oj'
import { useAuthStore } from '../../stores/auth'
import ProblemDescription from '../../components/ProblemDescription.vue'
import { displayTime } from './format'

const id = Number(useRoute().params.id)
const auth = useAuthStore()
const contest = ref<ContestDetail>()
const saving = ref(false)
const error = ref('')
const retry = ref(0)
let request: AbortController
let timer: number
watch(
  [() => auth.token, retry],
  async (_, __, cleanup) => {
    clearTimeout(timer)
    request = new AbortController()
    const { signal } = request
    cleanup(() => request.abort())
    error.value = ''
    contest.value = undefined
    try {
      const data = await getContest(id, signal)
      if (signal.aborted) return
      contest.value = data
      if (data.status !== 'ENDED') {
        const boundary = Date.parse(
          data.status === 'RUNNING' ? data.end_time : data.start_time,
        )
        timer = window.setTimeout(
          () => retry.value++,
          Math.min(
            2147483647,
            Math.max(2000, boundary - Date.parse(data.server_time) + 500),
          ),
        )
      }
    } catch (e) {
      if (!signal.aborted) error.value = errorMessage(e)
    }
  },
  { immediate: true },
)
onUnmounted(() => clearTimeout(timer))
async function join() {
  if (!auth.token) {
    auth.open('login')
    return
  }
  const { signal } = request
  saving.value = true
  try {
    await registerContest(id, signal)
    if (!signal.aborted) retry.value++
  } catch (e) {
    if (!signal.aborted) error.value = errorMessage(e)
  } finally {
    saving.value = false
  }
}
</script>
<template>
  <main class="page-shell">
    <RouterLink class="back-link" to="/contests">‹ 比赛列表</RouterLink>
    <p v-if="error" role="alert" class="error-text">
      {{ error }} <button class="text-button" @click="retry++">刷新</button>
    </p>
    <p v-if="!contest && !error" class="muted">正在加载比赛…</p>
    <template v-if="contest">
      <div class="page-heading">
        <h1>{{ contest.contest_name }}</h1>
        <RouterLink
          v-if="auth.account?.is_admin"
          :to="'/admin/contests/' + id + '/edit'"
          >编辑比赛</RouterLink
        >
      </div>
      <div class="contest-controls">
        <span class="contest-status" :class="contest.status">{{
          statusLabels[contest.status]
        }}</span>
        <span
          >{{ displayTime(contest.start_time) }} –
          {{ displayTime(contest.end_time) }}</span
        >
        <span class="muted">{{ contest.participant_count }} 人报名</span>
        <span v-if="contest.registered">已报名</span>
        <button
          v-else-if="contest.status !== 'ENDED'"
          class="primary-button"
          :disabled="saving"
          @click="join"
        >
          {{ saving ? '报名中…' : auth.token ? '报名比赛' : '登录后报名' }}
        </button>
      </div>
      <ProblemDescription :description="contest.description" />
      <div class="problem-list-heading">
        比赛题目 <span>{{ contest.task_count }}</span>
      </div>
      <ul v-if="contest.tasks.length" class="problem-list">
        <li v-for="(task, index) in contest.tasks" :key="task.task_id">
          <RouterLink :to="'/problems/' + task.task_id"
            ><span class="problem-id">{{ index + 1 }}.</span>{{ task.task_name
            }}<span class="muted">难度 {{ task.difficulty ?? '—' }}</span
            ><span class="row-arrow">›</span></RouterLink
          >
        </li>
      </ul>
      <p v-else class="muted">
        {{
          contest.status === 'ENDED'
            ? '比赛已结束，题目已关闭。'
            : contest.status === 'UPCOMING'
              ? '开赛后，已报名用户可查看题目。'
              : !contest.registered
                ? '报名后可查看题目。'
                : '暂无题目'
        }}
      </p>
    </template>
  </main>
</template>
<style scoped>
h1 {
  overflow-wrap: anywhere;
}
.contest-controls {
  margin-bottom: 24px;
}
.problem-list-heading {
  margin-top: 32px;
}
</style>
