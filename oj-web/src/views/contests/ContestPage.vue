<script setup lang="ts">
import { computed, onMounted, onUnmounted, ref, watch } from 'vue'
import { useRoute } from 'vue-router'
import {
  getContest,
  registerContest,
  errorMessage,
  statusLabels,
  type ContestDetail,
  getAccount,
  getPersonalScore,
  type PersonalScore,
  type ContestTaskProgress,
} from '../../api/oj'
import { useAuthStore } from '../../stores/auth'
import ProblemDescription from '../../components/ProblemDescription.vue'
import DifficultyStars from '../../components/DifficultyStars.vue'
import { displayTime } from './format'
import ContestScoreboard from './ContestScoreboard.vue'
import MySubmissions from './MySubmissions.vue'
import { judgeLabel } from '../../utils/judge'

const route = useRoute()
const id = Number(route.params.id)
const tab = computed(() => route.query.tab)
const mine = ref<PersonalScore>()

const auth = useAuthStore()
const contest = ref<ContestDetail>()

const progressError = ref('')
const tasks = computed(
  () =>
    contest.value?.tasks.map((task) => ({
      ...task,
      progress: mine.value?.progress[task.task_id],
    })) ?? [],
)
const saving = ref(false)
const error = ref('')
const retry = ref(0)
const secondsLeft = ref(0)
let deadline = 0
let clock: number
let request: AbortController
const solved = computed(
  () => tasks.value.filter((task) => task.progress?.accepted).length,
)
const percent = new Intl.NumberFormat('zh-CN', {
  style: 'percent',
  maximumFractionDigits: 1,
})
const canOpenTasks = computed(
  () =>
    auth.account?.is_admin ||
    (contest.value?.status === 'RUNNING' && secondsLeft.value > 0),
)
const countdown = computed(() => {
  const days = Math.floor(secondsLeft.value / 86400)
  const hours = Math.floor(secondsLeft.value / 3600) % 24
  const minutes = Math.floor(secondsLeft.value / 60) % 60
  const seconds = secondsLeft.value % 60
  const time = [hours, minutes, seconds]
    .map((value) => String(value).padStart(2, '0'))
    .join(':')
  return days ? `${days} 天 ${time}` : time
})

function tick() {
  secondsLeft.value = Math.max(
    0,
    Math.ceil((deadline - performance.now()) / 1000),
  )
}

function progressLabel(progress?: ContestTaskProgress | null) {
  if (!progress) return '未提交'
  if (progress.accepted) return '通过'
  if (progress.pending) return '等待判题'
  return judgeLabel(progress.result ?? progress.status)
}

watch(
  [() => auth.token, retry],
  async ([token], previous, cleanup) => {
    const controller = new AbortController()
    request = controller
    const { signal } = controller
    let timer: number | undefined
    cleanup(() => {
      controller.abort()
      clearTimeout(timer)
    })
    error.value = ''
    if (token !== previous[0]) {
      contest.value = undefined
      mine.value = undefined
      progressError.value = ''
    }
    try {
      const data = await getContest(id, signal)
      if (signal.aborted) return
      contest.value = data
      const serverTime = Date.parse(data.server_time)
      deadline = performance.now() + Date.parse(data.end_time) - serverTime
      tick()
      const boundary = Date.parse(
        data.status === 'UPCOMING' ? data.start_time : data.end_time,
      )
      if (
        data.status !== 'UPCOMING' &&
        data.registered &&
        !auth.account?.is_admin
      ) {
        try {
          const account = auth.account ?? (await getAccount(signal))
          const stats = account.is_admin
            ? undefined
            : await getPersonalScore(id, signal)
          if (signal.aborted) return
          mine.value = stats
          progressError.value = ''
        } catch {
          if (signal.aborted) return
          progressError.value = '暂时无法加载做题进度'
        }
      } else {
        mine.value = undefined
        progressError.value = ''
      }
      const pending = tasks.value.some((task) => task.progress?.pending)
      const polling =
        pending ||
        (data.registered && data.status === 'RUNNING') ||
        (data.status === 'ENDED' && mine.value?.is_final === false)
      if (polling || data.status !== 'ENDED') {
        timer = window.setTimeout(
          () => retry.value++,
          Math.min(
            polling ? (pending ? 3000 : 15000) : 2147483647,
            data.status === 'ENDED'
              ? Infinity
              : Math.max(250, boundary - serverTime + 250),
          ),
        )
      }
    } catch (e) {
      if (!signal.aborted) error.value = errorMessage(e)
    }
  },
  { immediate: true },
)
onMounted(() => {
  clock = window.setInterval(tick, 1000)
})
onUnmounted(() => clearInterval(clock))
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
      <nav class="tabs" aria-label="比赛页面">
        <RouterLink :class="{ active: !tab }" :to="{ query: {} }"
          >比赛详情</RouterLink
        >
        <RouterLink
          v-if="contest.status !== 'UPCOMING' || auth.account?.is_admin"
          :class="{ active: tab === 'ranking' }"
          :to="{ query: { tab: 'ranking' } }"
          >排行榜</RouterLink
        >
        <RouterLink
          v-if="
            contest.registered &&
            contest.status !== 'UPCOMING' &&
            !auth.account?.is_admin
          "
          :class="{ active: tab === 'submissions' }"
          :to="{ query: { tab: 'submissions' } }"
          >我的提交</RouterLink
        >
      </nav>
      <p class="rules">
        ACM ·
        通过题数越多，排名越高。同题数先比总罚时，再比最后通过时间。每道通过题计首次通过耗时，此前每次有效错误加
        {{ contest.score_rule.penalty_minutes }} 分钟。编译错误{{
          contest.score_rule.penalize_compile_error ? '计罚' : '不计罚'
        }}。
      </p>
      <ContestScoreboard
        v-if="
          tab === 'ranking' &&
          (contest.status !== 'UPCOMING' || auth.account?.is_admin)
        "
        :id="id"
        :status="contest.status"
      />
      <MySubmissions
        v-else-if="
          tab === 'submissions' &&
          contest.registered &&
          contest.status !== 'UPCOMING' &&
          !auth.account?.is_admin
        "
        :id="id"
        :key="auth.account?.user_id"
      />
      <template v-else>
        <p v-if="mine" class="personal">
          我的排名
          <strong>#{{ mine.rank }} / {{ mine.participant_count }}</strong> ·
          通过 {{ mine.solved_count }} / {{ mine.task_count }} 题 · 罚时
          {{ mine.penalty }} 分钟
        </p>
        <ProblemDescription :description="contest.description" />
        <div class="problem-list-heading">
          <span>比赛题目 {{ contest.task_count }} 道</span>
          <span v-if="mine && contest.status === 'RUNNING' && !progressError">
            比赛时段内已完成 {{ solved }} / {{ contest.task_count }} （{{
              percent.format(
                contest.task_count ? solved / contest.task_count : 0,
              )
            }}）
          </span>
          <strong v-if="contest.status !== 'UPCOMING'" class="countdown">
            {{
              secondsLeft > 0 && contest.status === 'RUNNING'
                ? '距截止 ' + countdown
                : '比赛已结束'
            }}
          </strong>
        </div>
        <p v-if="progressError" class="muted">{{ progressError }}</p>
        <ul v-if="contest.tasks.length" class="problem-list">
          <li v-for="(task, index) in tasks" :key="task.task_id">
            <div class="contest-task">
              <div class="task-title">
                <span class="problem-id"
                  >{{ mine?.task_results[index]?.label ?? index + 1 }}.</span
                >
                <RouterLink
                  v-if="canOpenTasks"
                  :to="{
                    name: 'problem',
                    params: { id: task.task_id },
                  }"
                >
                  {{ task.task_name }}
                </RouterLink>
                <span v-else>{{ task.task_name }}</span>
                <DifficultyStars :value="task.difficulty" />
              </div>
              <div
                v-if="mine && contest.status === 'RUNNING' && !progressError"
                class="task-stats"
              >
                <span
                  class="task-status"
                  :class="{
                    passed: task.progress?.accepted,
                    pending: task.progress?.pending && !task.progress?.accepted,
                    failed:
                      task.progress &&
                      !task.progress.accepted &&
                      !task.progress.pending,
                  }"
                  >{{ progressLabel(task.progress) }}</span
                >
                <span v-if="task.progress" class="muted"
                  >已提交 {{ task.progress.submitted }} 次</span
                >
                <span v-if="task.progress?.judged" class="muted">
                  通过率
                  {{
                    percent.format(
                      task.progress.accepted / task.progress.judged,
                    )
                  }}
                </span>
                <RouterLink
                  v-if="task.progress"
                  :to="{
                    name: 'submission',
                    params: { id: task.progress.record_id },
                    query: { from: 'contest', contest: id },
                  }"
                  >查看提交 ›</RouterLink
                >
              </div>
            </div>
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
    </template>
  </main>
</template>
<style scoped>
.tabs {
  display: flex;
  gap: 24px;
  border-bottom: 1px solid var(--line);
}
.tabs a {
  padding: 10px 0;
  color: var(--muted);
  border-bottom: 2px solid transparent;
}
.tabs a.active,
.tabs a:hover {
  border-color: var(--action);
  color: var(--action);
}
.rules {
  color: var(--muted);
  font-size: 13px;
  line-height: 1.8;
  margin: 15px 0 22px;
}
.personal {
  padding: 14px 16px;
  background: #eff5ff;
  border-radius: 8px;
  font-size: 14px;
}

h1 {
  overflow-wrap: anywhere;
}
.contest-controls {
  margin-bottom: 24px;
}
.problem-list-heading {
  margin-top: 32px;
  justify-content: flex-start;
  flex-wrap: wrap;
  column-gap: 20px;
}
.countdown {
  margin-left: auto;
  color: #242424;
  font-variant-numeric: tabular-nums;
}
.contest-task,
.task-title,
.task-stats {
  display: flex;
  align-items: baseline;
  flex-wrap: wrap;
  gap: 8px;
}
.contest-task {
  justify-content: space-between;
  padding: 14px;
}
.task-stats {
  gap: 6px 12px;
  font-size: 13px;
}
.task-title {
  min-width: 0;
  overflow-wrap: anywhere;
}
.contest-task a {
  display: inline;
  padding: 0;
}
.contest-task a:hover {
  background: transparent;
  text-decoration: underline;
}
.task-status {
  color: var(--muted);
  font-weight: 600;
}
.task-status.passed {
  color: #176345;
}
.task-status.pending {
  color: #8b5a11;
}
.task-status.failed {
  color: #a82d28;
}
</style>
