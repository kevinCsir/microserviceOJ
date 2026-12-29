<script setup lang="ts">
import { ElPagination } from 'element-plus'
import { computed, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { errorMessage, listSubmissions, type Submission } from '../../api/oj'
import { submissionLabel } from '../../utils/judge'

const submissions = ref<Submission[]>([])
const route = useRoute()
const router = useRouter()
const page = computed(() => {
  const rawPage = route.query.page
  const value =
    typeof rawPage === 'string' && /^\d+$/.test(rawPage) ? Number(rawPage) : 1
  return Number.isSafeInteger(value) && value >= 1 ? value : 1
})
const pageSize = ref(20)
const total = ref(0)
const loading = ref(true)
const error = ref('')

function changePage(value: number) {
  void router.push({
    name: 'submissions',
    query: { page: value > 1 ? value : undefined },
  })
}

watch(
  page,
  async (value, _, onCleanup) => {
    const controller = new AbortController()
    onCleanup(() => controller.abort())
    loading.value = true
    error.value = ''
    try {
      const data = await listSubmissions(value, controller.signal)
      if (controller.signal.aborted) return
      submissions.value = data.items
      pageSize.value = data.page_size
      total.value = data.total
    } catch (cause) {
      if (!controller.signal.aborted) error.value = errorMessage(cause)
    } finally {
      if (!controller.signal.aborted) loading.value = false
    }
  },
  { immediate: true },
)
</script>

<template>
  <main class="page-shell">
    <RouterLink class="back-link" :to="{ name: 'profile' }"
      >‹ 返回我的主页</RouterLink
    >
    <div class="page-heading"><h1>提交记录</h1></div>
    <p v-if="loading" class="muted" role="status">正在加载提交记录…</p>
    <p v-else-if="error" class="error-text" role="alert">{{ error }}</p>
    <p v-else-if="!submissions.length" class="muted">暂无提交记录</p>
    <div v-else class="table-wrap">
      <table class="data-table">
        <thead>
          <tr>
            <th>提交编号</th>
            <th>题目编号</th>
            <th>结果</th>
            <th>提交时间</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="item in submissions" :key="item.record_id">
            <td>
              <RouterLink
                :to="{
                  name: 'submission',
                  params: { id: item.record_id },
                  query: { page: page > 1 ? page : undefined },
                }"
                >#{{ item.record_id }}</RouterLink
              >
            </td>
            <td>{{ item.task_id }}</td>
            <td :class="{ accepted: item.result === 'ACCEPTED' }">
              {{ submissionLabel(item) }}
            </td>
            <td>{{ item.created_at.replace('T', ' ') }}</td>
          </tr>
        </tbody>
      </table>
    </div>
    <ElPagination
      v-if="total > pageSize"
      :current-page="page"
      :page-size="pageSize"
      :total="total"
      layout="prev, pager, next"
      @current-change="changePage"
    />
  </main>
</template>
