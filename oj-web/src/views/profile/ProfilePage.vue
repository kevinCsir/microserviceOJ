<script setup lang="ts">
import { onMounted, onUnmounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import {
  errorMessage,
  getActivity,
  getAccount,
  getProfile,
  listSubmissions,
  type Activity,
  type Profile,
} from '../../api/oj'
import SubmissionHeatmap from '../../components/SubmissionHeatmap.vue'
import UserAvatar from '../../components/UserAvatar.vue'
import { useAuthStore } from '../../stores/auth'

const router = useRouter()
const auth = useAuthStore()
const controller = new AbortController()
const profile = ref<Profile>()
const activity = ref<Activity>()
const profileError = ref('')
const activityError = ref('')
const recentError = ref('')
const openingTask = ref<number>()

async function openRecent(taskId: number) {
  if (openingTask.value !== undefined) return
  recentError.value = ''
  openingTask.value = taskId
  const { signal } = controller
  try {
    const account = profile.value ?? auth.account ?? (await getAccount(signal))
    if (signal.aborted) return
    const { items } = await listSubmissions(1, signal, {
      user_id: account.user_id,
      task_id: taskId,
      status: 'SUCCESS',
      result: 'ACCEPTED',
      page_size: 1,
    })
    if (signal.aborted) return
    const accepted = items[0]
    if (!accepted) {
      recentError.value = '这道题暂无通过记录'
      return
    }
    await router.push({
      name: 'submission',
      params: { id: accepted.record_id },
      query: { from: 'profile' },
    })
  } catch (cause) {
    if (!signal.aborted) recentError.value = errorMessage(cause)
  } finally {
    openingTask.value = undefined
  }
}

async function loadProfile() {
  profileError.value = ''
  try {
    profile.value = await getProfile(controller.signal)
  } catch (cause) {
    if (!controller.signal.aborted) profileError.value = errorMessage(cause)
  }
}

async function loadActivity() {
  activityError.value = ''
  try {
    activity.value = await getActivity(controller.signal)
  } catch (cause) {
    if (!controller.signal.aborted) activityError.value = errorMessage(cause)
  }
}

onMounted(() => {
  void loadProfile()
  void loadActivity()
})
onUnmounted(() => controller.abort())
</script>

<template>
  <main class="page-shell">
    <h1>我的主页</h1>
    <div class="profile-layout">
      <aside class="profile-card">
        <template v-if="profile">
          <UserAvatar :name="profile.user_name" :src="profile.avatar" />
          <h2>{{ profile.display_name || profile.user_name }}</h2>
          <p class="muted handle">@{{ profile.user_name }}</p>
          <p v-if="profile.signature" class="signature">
            {{ profile.signature }}
          </p>
          <p class="muted joined">
            加入于 {{ profile.created_at.slice(0, 10) }}
          </p>
          <RouterLink class="edit-link" :to="{ name: 'profile-edit' }"
            >编辑个人资料</RouterLink
          >
        </template>
        <template v-else-if="profileError">
          <p class="error-text" role="alert">{{ profileError }}</p>
          <button class="text-button" type="button" @click="loadProfile">
            重试
          </button>
        </template>
        <p v-else class="muted" role="status">正在加载个人资料…</p>
      </aside>
      <div v-if="activity" class="activity-column">
        <section class="profile-card statistics" aria-label="刷题概览">
          <div>
            <strong>{{ activity.solved }}</strong><span>已解题数</span>
          </div>
          <div>
            <strong>{{ activity.total }}</strong><span>近一年提交次数</span>
          </div>
          <div>
            <strong>{{ activity.active_days }}</strong><span
              >近一年活跃天数</span
            >
          </div>
        </section>
        <section class="profile-card">
          <h2>近一年提交</h2>
          <p class="muted streak">
            最长连续提交 {{ activity.longest_streak }} 天
          </p>
          <SubmissionHeatmap :activity="activity" />
        </section>
        <section class="profile-card">
          <div class="recent-heading">
            <h2>最近通过</h2>
            <RouterLink class="text-button muted" :to="{ name: 'submissions' }"
              >全部提交记录 ›</RouterLink
            >
          </div>
          <ul v-if="activity.recent.length" class="recent-list">
            <li v-for="problem in activity.recent" :key="problem.task_id">
              <button
                type="button"
                :aria-busy="openingTask === problem.task_id"
                :disabled="openingTask !== undefined"
                @click="openRecent(problem.task_id)"
              >
                <span>{{ problem.task_name }}</span>
                <time class="muted" :datetime="problem.created_at">{{
                  problem.created_at.slice(0, 10)
                }}</time>
              </button>
            </li>
          </ul>
          <p v-else class="muted">暂无通过记录。</p>
          <p v-if="openingTask !== undefined" class="muted" role="status">
            正在打开提交详情…
          </p>
          <p v-if="recentError" class="error-text" role="alert">
            {{ recentError }}
          </p>
        </section>
      </div>
      <section v-else class="profile-card">
        <template v-if="activityError">
          <p class="error-text" role="alert">{{ activityError }}</p>
          <button class="text-button" type="button" @click="loadActivity">
            重试
          </button>
        </template>
        <p v-else class="muted" role="status">正在加载刷题活动…</p>
      </section>
    </div>
  </main>
</template>

<style scoped>
.profile-layout {
  display: grid;
  grid-template-columns: minmax(190px, 248px) minmax(0, 1fr);
  align-items: start;
  gap: 16px;
  margin-top: 20px;
}
.activity-column {
  display: grid;
  min-width: 0;
  gap: 16px;
}
.profile-card {
  min-width: 0;
  padding: clamp(14px, 2vw, 22px);
  border: 1px solid var(--line);
  border-radius: 14px;
  background: #fff;
  box-shadow: 0 3px 12px #1b292008;
}
.profile-card h2 {
  margin: 0;
  font-size: 17px;
  overflow-wrap: anywhere;
}
aside {
  --avatar-size: 76px;
  --avatar-font: 29px;
}
.profile-card .avatar + h2 {
  margin-top: 12px;
}
.handle,
.joined,
.streak {
  margin-block: 5px 12px;
  font-size: 13px;
  overflow-wrap: anywhere;
}
.signature {
  margin-block: 15px;
  white-space: pre-wrap;
  overflow-wrap: anywhere;
}
.edit-link {
  display: block;
  padding: 9px;
  border-radius: 8px;
  background: #eaf4ed;
  color: #245743;
  font-size: 14px;
  font-weight: 600;
  text-align: center;
}
.edit-link:hover {
  background: #dceee1;
}
.statistics {
  display: grid;
  grid-template-columns: repeat(3, 1fr);
  gap: 8px;
}
.statistics div {
  display: grid;
  gap: 4px;
}
.statistics strong {
  font-size: clamp(20px, 3vw, 27px);
  font-variant-numeric: tabular-nums;
}
.statistics span,
.recent-heading a,
time {
  color: var(--muted);
  font-size: 13px;
}
.recent-heading,
.recent-list button {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
}
.recent-list {
  display: grid;
  gap: 6px;
  padding: 0;
  margin: 12px 0 0;
  list-style: none;
}
.recent-list button {
  width: 100%;
  padding: 10px;
  border: 0;
  border-radius: 8px;
  background: transparent;
  color: inherit;
  text-align: left;
  overflow-wrap: anywhere;
}
.recent-list li:nth-child(odd) button,
.recent-list button:hover {
  background: var(--surface);
}
time {
  flex: none;
}
@media (max-width: 800px) {
  .profile-layout {
    grid-template-columns: minmax(0, 1fr);
  }
}
</style>
