<script setup lang="ts">
import { ref, watch } from 'vue'
import { useRoute } from 'vue-router'
import { ElPagination } from 'element-plus'
import {
  listContests,
  errorMessage,
  statusLabels,
  type Contest,
  type ContestStatus,
} from '../../api/oj'
import { useAuthStore } from '../../stores/auth'
import AdminManagementNav from '../../components/AdminManagementNav.vue'
import { displayTime } from './format'

const admin = Boolean(useRoute().meta.requiresAdmin)
const auth = useAuthStore()
const items = ref<Contest[]>([])
const total = ref(0)
const page = ref(1)
const keyword = ref('')
const status = ref<ContestStatus | ''>('')
const mine = ref(false)
const loading = ref(true)
const error = ref('')
watch([keyword, status, mine, () => auth.token], () => {
  page.value = 1
  if (!auth.token) mine.value = false
})
watch(
  [keyword, status, mine, page, () => auth.token],
  (_, __, cleanup) => {
    const controller = new AbortController()
    const { signal } = controller
    loading.value = true
    error.value = ''
    const timer = setTimeout(async () => {
      try {
        const result = await listContests(
          admin,
          {
            page: page.value,
            keyword: keyword.value.trim(),
            status: status.value || undefined,
            registered: mine.value || undefined,
          },
          signal,
        )
        if (!signal.aborted) {
          items.value = result.items
          total.value = result.total
        }
      } catch (e) {
        if (!signal.aborted) error.value = errorMessage(e)
      } finally {
        if (!signal.aborted) loading.value = false
      }
    }, 180)
    cleanup(() => {
      clearTimeout(timer)
      controller.abort()
    })
  },
  { immediate: true },
)
</script>
<template>
  <main class="page-shell">
    <div class="page-heading">
      <AdminManagementNav v-if="admin" />
      <h1 v-else>比赛</h1>
      <RouterLink
        v-if="admin"
        class="primary-button"
        :to="{ name: 'contest-create' }"
        >创建比赛</RouterLink
      >
      <RouterLink
        v-else-if="auth.account?.is_admin"
        to="/admin/contests"
        class="primary-button"
        >比赛管理</RouterLink
      >
    </div>
    <div class="contest-controls">
      <label class="search-box"
        ><span class="search-icon" aria-hidden="true"></span
        ><input
          v-model="keyword"
          type="search"
          aria-label="搜索比赛"
          placeholder="搜索比赛名称"
      /></label>
      <select v-model="status" aria-label="比赛状态">
        <option value="">全部状态</option>
        <option v-for="(label, key) in statusLabels" :key="key" :value="key">
          {{ label }}
        </option>
      </select>
      <label v-if="auth.token && !admin"
        ><input v-model="mine" type="checkbox" /> 我已报名</label
      >
    </div>
    <p v-if="loading" class="muted" role="status">正在加载比赛…</p>
    <p v-else-if="error" class="error-text" role="alert">{{ error }}</p>
    <p v-else-if="!items.length" class="muted">暂无符合条件的比赛</p>
    <template v-else>
      <article v-for="item in items" :key="item.contest_id">
        <div class="contest-controls">
          <span class="contest-status" :class="item.status">{{
            statusLabels[item.status]
          }}</span>
          <RouterLink class="title" :to="'/contests/' + item.contest_id">{{
            item.contest_name
          }}</RouterLink>
          <span v-if="item.registered" class="muted">已报名</span>
          <RouterLink
            class="action"
            :to="
              admin
                ? '/admin/contests/' + item.contest_id + '/edit'
                : '/contests/' + item.contest_id
            "
            >{{ admin ? '编辑比赛' : '查看详情' }} ›</RouterLink
          >
        </div>
        <p class="muted">
          {{ displayTime(item.start_time) }} –
          {{ displayTime(item.end_time) }} · {{ item.task_count }} 题 ·
          {{ item.participant_count }}
          人报名
        </p>
        <p v-if="item.description" class="summary">{{ item.description }}</p>
      </article>
      <ElPagination
        v-if="total > 20"
        v-model:current-page="page"
        :total="total"
        :page-size="20"
        layout="prev,pager,next"
      />
    </template>
  </main>
</template>
<style scoped>
article {
  border-top: 1px solid var(--line);
  padding: 22px 0;
}
article:first-of-type {
  margin-top: 24px;
}
.title {
  font-size: 18px;
  font-weight: 650;
  overflow-wrap: anywhere;
}
.action {
  margin-left: auto;
}
a:hover {
  text-decoration: underline;
}
p {
  font-size: 14px;
  margin: 12px 0 0;
}
.summary {
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}
</style>
