<script setup lang="ts">
import { ref, watch } from 'vue'
import { ElPagination } from 'element-plus'
import {
  getContestSubmissions,
  errorMessage,
  type MyContestSubmissions,
} from '../../api/oj'
import { judgeLabel } from '../../utils/judge'
const props = defineProps<{ id: number }>()
const page = ref(1)
const result = ref<MyContestSubmissions>()
const error = ref('')
watch(
  page,
  (_, __, cleanup) => {
    const controller = new AbortController()
    const { signal } = controller
    let timer: number
    result.value = undefined
    async function load() {
      try {
        const data = await getContestSubmissions(props.id, page.value, signal)
        if (signal.aborted) return
        result.value = data
        error.value = ''
        if (data.items.some((t) => ['QUEUED', 'JUDGING'].includes(t.status)))
          timer = window.setTimeout(load, 3000)
      } catch (e) {
        if (!signal.aborted) error.value = errorMessage(e)
      }
    }
    void load()
    cleanup(() => {
      controller.abort()
      clearTimeout(timer)
    })
  },
  { immediate: true },
)
</script>
<template>
  <p v-if="error" class="error-text">{{ error }}</p>
  <p v-else-if="!result" class="muted">正在加载提交…</p>
  <p v-else-if="!result.total" class="muted">本场暂无提交</p>
  <template v-else>
    <div class="table-wrap">
      <table class="data-table">
        <thead>
          <tr>
            <th>提交编号</th>
            <th>题号</th>
            <th>结果</th>
            <th>提交时间</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="item in result.items" :key="item.record_id">
            <td>
              <RouterLink
                :to="{
                  name: 'submission',
                  params: { id: item.record_id },
                  query: { from: 'contest', contest: id, tab: 'submissions' },
                }"
                >#{{ item.record_id }}</RouterLink
              >
            </td>
            <td>{{ item.label }}</td>
            <td>{{ judgeLabel(item.result ?? item.status) }}</td>
            <td>
              {{
                new Date(item.created_at).toLocaleString('zh-CN', {
                  hour12: false,
                })
              }}
            </td>
          </tr>
        </tbody>
      </table>
    </div>
    <ElPagination
      v-if="result.total > 20"
      v-model:current-page="page"
      :total="result.total"
      :page-size="20"
      layout="prev,pager,next"
    />
  </template>
</template>
