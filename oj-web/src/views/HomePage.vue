<script setup lang="ts">
import { computed, ref, watch, onUnmounted, shallowRef } from 'vue'
import {
  errorMessage,
  getActivity,
  getDailyRanking,
  latestProblems,
  listContests,
  registerContest,
  type Contest,
} from '../api/oj'
import { useAuthStore } from '../stores/auth'
import DifficultyStars from '../components/DifficultyStars.vue'
import { displayTime, formatCountdown } from './contests/format'

const auth = useAuthStore()
const refresh = ref(0)
const now = ref(performance.now())
const clock = setInterval(() => (now.value = performance.now()), 1000)
const poll = setInterval(() => refresh.value++, 60000)
onUnmounted(() => {
  clearInterval(clock)
  clearInterval(poll)
})

// Refresh independently so a failed request doesn't blank the other panels.
function usePanel<T>(load: (signal: AbortSignal) => Promise<T>) {
  const data = shallowRef<T>()
  const error = ref('')
  watch(
    [() => auth.token, refresh],
    ([token], [previous], cleanup) => {
      if (token !== previous) data.value = undefined
      const controller = new AbortController()
      cleanup(() => controller.abort())
      load(controller.signal)
        .then((value) => {
          if (controller.signal.aborted) return
          data.value = value
          error.value = ''
        })
        .catch((e) => {
          if (!controller.signal.aborted) error.value = errorMessage(e)
        })
    },
    { immediate: true },
  )
  return { data, error }
}
const { data: ranking, error: rankError } = usePanel(getDailyRanking)
const { data: problems, error: problemError } = usePanel(latestProblems)
const { data: total, error: totalError } = usePanel(async (signal) =>
  auth.token ? (await getActivity(signal)).solved : undefined,
)
const { data: schedule, error: contestError } = usePanel(async (signal) => {
  const groups = await Promise.all(
    (['RUNNING', 'UPCOMING'] as const).map(async (status) => {
      const { items } = await listContests(
        false,
        { status, nearest: true, page: 1, page_size: 4, keyword: '' },
        signal,
      )
      const received = performance.now()
      return {
        status,
        items: items.map((c) => ({
          ...c,
          deadline:
            received +
            Date.parse(status === 'RUNNING' ? c.end_time : c.start_time) -
            Date.parse(c.server_time),
        })),
      }
    }),
  )
  if (!signal.aborted) now.value = performance.now()
  return groups
})
const featured = computed(
  () => schedule.value?.flatMap((group) => group.items)[0],
)
const running = computed(() => featured.value?.status === 'RUNNING')
const remaining = computed(() =>
  Math.max(0, Math.ceil(((featured.value?.deadline ?? 0) - now.value) / 1000)),
)
const transition = computed(() =>
  schedule.value?.some((group) =>
    group.items.some((item) => item.deadline <= now.value),
  ),
)
watch(transition, (expired) => {
  if (expired) refresh.value++
})

const joining = ref<number>()
const joinError = ref('')
let registration: AbortController | undefined
watch(
  () => auth.token,
  () => {
    registration?.abort()
    joinError.value = ''
    joining.value = undefined
  },
)
onUnmounted(() => registration?.abort())
async function join(contest: Contest) {
  if (!auth.token) return auth.open('login', '/contests/' + contest.contest_id)
  const controller = new AbortController()
  registration = controller
  joining.value = contest.contest_id
  joinError.value = ''
  try {
    await registerContest(contest.contest_id, controller.signal)
    if (!controller.signal.aborted) {
      contest.registered = true
      refresh.value++
    }
  } catch (e) {
    if (!controller.signal.aborted) joinError.value = errorMessage(e)
  } finally {
    if (!controller.signal.aborted) joining.value = undefined
  }
}
</script>
<template>
  <main class="page-shell home">
    <div class="feed">
      <section>
        <header>
          <h1>近期比赛</h1>
          <RouterLink to="/contests">全部比赛 ›</RouterLink>
        </header>
        <p v-if="contestError" class="error-text" role="alert">
          {{ contestError }}
        </p>
        <p v-else-if="!schedule" class="muted">正在加载比赛…</p>
        <p v-else-if="!featured" class="muted">暂无进行中或即将开始的比赛</p>
        <div v-for="group in schedule" :key="group.status">
          <article v-for="c in group.items" :key="c.contest_id">
            <div class="line">
              <span class="state" :class="c.status">{{
                c.status === 'RUNNING' ? '进行中' : '即将开始'
              }}</span>
              <RouterLink class="title" :to="'/contests/' + c.contest_id">{{
                c.contest_name
              }}</RouterLink>
              <small v-if="c.registered">已报名</small>
            </div>
            <p class="muted">
              {{ displayTime(c.start_time) }} – {{ displayTime(c.end_time) }}
            </p>
            <p v-if="c.description" class="summary">{{ c.description }}</p>
            <div class="line">
              <span class="muted"
                >{{ c.task_count }} 题 · {{ c.participant_count }} 人报名</span
              >
              <RouterLink
                v-if="c.status === 'RUNNING'"
                :to="'/contests/' + c.contest_id + '?tab=ranking'"
                >查看排名</RouterLink
              >
              <RouterLink :to="'/contests/' + c.contest_id"
                >{{
                  c.registered && c.status === 'RUNNING'
                    ? '进入比赛'
                    : '比赛详情'
                }}
                ›</RouterLink
              >
            </div>
          </article>
        </div>
      </section>
      <section>
        <header>
          <h2>最新题目</h2>
          <RouterLink to="/problems">全部题目 ›</RouterLink>
        </header>
        <p v-if="problemError" class="error-text" role="alert">
          {{ problemError }}
        </p>
        <p v-else-if="!problems?.length" class="muted">
          {{ problems ? '暂无公开题目' : '正在加载题目…' }}
        </p>
        <template v-else>
          <div class="problem muted">
            <span>题号</span><span>题目</span><span>难度</span
            ><span>通过率</span>
          </div>
          <RouterLink
            v-for="p in problems"
            :key="p.task_id"
            class="problem"
            :to="'/problems/' + p.task_id"
            ><span class="muted">{{ p.task_id }}</span
            ><strong>{{ p.task_name }}</strong
            ><DifficultyStars :value="p.difficulty" /><span>{{
              p.judged_count
                ? ((100 * p.accepted_count) / p.judged_count).toFixed(1) + '%'
                : '—'
            }}</span></RouterLink
          >
        </template>
      </section>
    </div>
    <aside>
      <section
        v-if="featured"
        class="timer"
        :class="[featured.status, { urgent: running && remaining <= 900 }]"
      >
        <div class="line">
          <span class="state">{{ running ? '进行中' : '即将开始' }}</span
          ><span>{{ featured.participant_count }} 人报名</span>
        </div>
        <h2>
          <RouterLink :to="'/contests/' + featured.contest_id">{{
            featured.contest_name
          }}</RouterLink>
        </h2>
        <div>距离比赛{{ running ? '结束' : '开始' }}</div>
        <div role="timer">{{ formatCountdown(remaining) }}</div>
        <div class="actions">
          <button
            v-if="!featured.registered && !auth.account?.is_admin"
            class="primary-button"
            :disabled="!!joining"
            @click="join(featured)"
          >
            {{ joining ? '报名中…' : '立即报名' }}
          </button>
          <RouterLink
            v-else
            class="primary-button"
            :to="'/contests/' + featured.contest_id"
            >{{ running ? '进入比赛' : '查看比赛' }}</RouterLink
          >
          <RouterLink
            v-if="running"
            :to="'/contests/' + featured.contest_id + '?tab=ranking'"
            >查看排名</RouterLink
          >
          <RouterLink
            v-else-if="!featured.registered && !auth.account?.is_admin"
            :to="'/contests/' + featured.contest_id"
            >比赛详情</RouterLink
          >
        </div>
        <p v-if="joinError" role="alert">{{ joinError }}</p>
      </section>
      <section class="board">
        <header>
          <h2>24h 排行榜</h2>
          <span class="muted">通过题数</span>
        </header>
        <p v-if="rankError" class="error-text" role="alert">{{ rankError }}</p>
        <p v-else-if="!ranking?.items.length" class="muted">
          {{ ranking ? '过去 24 小时暂无通过记录' : '正在加载排名…' }}
        </p>
        <div
          v-for="row in ranking?.items"
          :key="row.user_id"
          class="row"
          :class="{ mine: row.user_id === ranking?.me?.user_id }"
        >
          <b>{{ row.rank }}</b
          ><span>{{ row.user_name }}</span
          ><strong>{{ row.solved }}</strong>
        </div>
        <footer>
          近 24 小时内通过的题目按题号去重，含比赛题。题数相同时，先达到者优先。
        </footer>
      </section>
      <section v-if="auth.token" class="board">
        <h2>我的统计</h2>
        <div class="stats">
          <div v-if="!auth.account?.is_admin">
            24h 排名<strong>{{
              ranking?.me ? '#' + ranking.me.rank : '—'
            }}</strong>
          </div>
          <div v-if="!auth.account?.is_admin">
            24h 通过<strong>{{
              ranking ? (ranking.me?.solved ?? 0) : '—'
            }}</strong>
          </div>
          <div>
            累计通过<strong>{{ total ?? '—' }}</strong>
          </div>
        </div>
        <p v-if="totalError" class="error-text">{{ totalError }}</p>
      </section>
    </aside>
  </main>
</template>
<style scoped>
.home {
  display: grid;
  grid-template-columns: minmax(0, 1fr) 320px;
  gap: 40px;
  font-size: 14px;
  overflow-wrap: anywhere;
}
.feed,
aside {
  display: flex;
  flex-direction: column;
  gap: 24px;
  min-width: 0;
}
.feed {
  gap: 36px;
}
header,
.line,
.actions,
.stats {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
}
h2 {
  font-size: 19px;
  margin: 0;
}
header {
  margin-bottom: 16px;
}
header > a,
footer,
.muted,
small {
  color: var(--muted);
  font-size: 13px;
}
a:not(.primary-button):hover {
  text-decoration: underline;
  text-underline-offset: 4px;
}
article,
.board,
.timer {
  border: 1px solid var(--line);
  border-radius: 14px;
  padding: 20px;
}
article {
  margin-top: 14px;
}
.line {
  justify-content: flex-start;
  flex-wrap: wrap;
}
.line > .muted,
.title {
  margin-right: auto;
}
.title {
  font-size: 18px;
  font-weight: 650;
}
.summary {
  display: -webkit-box;
  -webkit-line-clamp: 3;
  -webkit-box-orient: vertical;
  overflow: hidden;
  line-height: 1.75;
  color: #555;
  margin: 16px 0;
}
article .line:last-child {
  border-top: 1px solid var(--line);
  padding-top: 14px;
  margin-top: 16px;
  font-size: 13px;
}
.RUNNING {
  --accent: #10684f;
  --tint: #eff9f4;
}
.UPCOMING {
  --accent: #245cad;
  --tint: #f1f6ff;
}
.urgent {
  --accent: #b3312c;
  --tint: #fff3f1;
}
.state {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  color: var(--accent);
  background: var(--tint);
  font-weight: 600;
  font-size: 12px;
  border-radius: 6px;
  padding: 4px 8px;
}
.state:before {
  content: '';
  width: 7px;
  height: 7px;
  border-radius: 50%;
  background: currentColor;
}
.timer {
  background: var(--tint);
  border-color: color-mix(in srgb, var(--accent) 15%, white);
  color: var(--accent);
  font-size: 13px;
}
.timer .state {
  padding: 0;
}
.timer .line {
  justify-content: space-between;
}
.timer h2 {
  margin: 14px 0 20px;
  color: #202522;
}
[role='timer'] {
  font-size: 32px;
  font-weight: 650;
  font-variant-numeric: tabular-nums;
  margin: 2px 0 18px;
  letter-spacing: 0.02em;
}
.actions > * {
  flex: 1;
  text-align: center;
  font-size: 14px;
  border-radius: 8px;
  padding: 9px 6px;
  background: white;
}
.actions .primary-button {
  background: var(--accent);
}
.actions > *:hover {
  filter: brightness(0.94);
}
.problem,
.row {
  display: grid;
  align-items: center;
  gap: 10px;
  padding: 13px 8px;
  border-bottom: 1px solid var(--line);
  font-variant-numeric: tabular-nums;
}
.problem {
  grid-template-columns: 48px 1fr 110px 64px;
}
.problem > :last-child {
  text-align: right;
}
.problem:not(.muted):hover,
.mine {
  background: var(--surface);
}
.row {
  grid-template-columns: 26px 1fr auto;
  padding: 10px 4px;
}
.row b {
  background: var(--surface);
  text-align: center;
  border-radius: 6px;
  line-height: 24px;
  color: #686868;
  font-size: 13px;
}
.row:nth-of-type(1) b {
  color: #8a5400;
  background: #ffedb8;
}
.row:nth-of-type(2) b {
  color: #44556a;
  background: #e5ebf2;
}
.row:nth-of-type(3) b {
  color: #92481c;
  background: #fce1ce;
}
footer {
  margin-top: 14px;
  line-height: 1.65;
  font-size: 12px;
}
.stats {
  margin-top: 16px;
  font-size: 12px;
  color: var(--muted);
}
.stats strong {
  display: block;
  font-size: 20px;
  color: #242424;
  margin-top: 5px;
}
@media (max-width: 850px) {
  .home {
    display: flex;
    flex-direction: column;
    gap: 24px;
  }
  aside,
  .feed {
    display: contents;
  }
  .timer {
    order: -1;
  }
  article {
    padding: 16px;
  }
  .problem {
    grid-template-columns: 32px 1fr 84px 48px;
    font-size: 12px;
    gap: 6px;
    padding-inline: 0;
  }
}
</style>
