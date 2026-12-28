<script setup lang="ts">
import { ElPagination } from 'element-plus'
import { ref, watch } from 'vue'
import { errorMessage, listSubmissions, type Submission } from '../../api/oj'
import { submissionLabel } from '../../utils/judge'

const submissions = ref<Submission[]>([])
const page = ref(1)
const pageSize = ref(20)
const total = ref(0)
const loading = ref(true)
const error = ref('')

watch(
  page,
  async (value, _, onCleanup) => {
    const controller = new AbortController()
    onCleanup(() => controller.abort())
    loading.value = true
    error.value = ''
    try {
      const data = await listSubmissions(value, controller.signal)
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
                :to="{ name: 'submission', params: { id: item.record_id } }"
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
      v-model:current-page="page"
      :page-size="pageSize"
      :total="total"
      layout="prev, pager, next"
    />
  </main>
</template>
