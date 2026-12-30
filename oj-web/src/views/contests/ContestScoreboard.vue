<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { ElPagination } from 'element-plus'
import {
  errorMessage,
  getRanking,
  type Ranking,
  type ScoreCell,
} from '../../api/oj'
import { useAuthStore } from '../../stores/auth'

const props = defineProps<{ id: number; status: string }>()
const auth = useAuthStore()
const keyword = ref('')
const page = ref(1)
const refresh = ref(0)
const board = ref<Ranking>()
const loading = ref(false)
const error = ref('')
const updated = ref('')
const rows = computed(() => {
  const data = board.value
  if (!data) return []
  return !keyword.value.trim() &&
    data.me &&
    !data.items.some((r) => r.user_id === data.me?.user_id)
    ? [data.me, ...data.items]
    : data.items
})
watch(keyword, () => (page.value = 1))
watch(
  [page, keyword, refresh, () => props.status, () => auth.token],
  (_, previous, cleanup) => {
    const request = new AbortController()
    const { signal } = request
    let timer: number
    if (
      previous[4] !== auth.token ||
      previous[0] !== page.value ||
      previous[1] !== keyword.value
    )
      board.value = undefined
    async function load() {
      loading.value = true
      try {
        const data = await getRanking(
          props.id,
          page.value,
          keyword.value.trim(),
          signal,
        )
        if (signal.aborted) return
        board.value = data
        error.value = ''
        updated.value = new Date().toLocaleTimeString('zh-CN', {
          hour12: false,
        })
      } catch (e) {
        if (!signal.aborted) error.value = errorMessage(e)
      } finally {
        if (!signal.aborted) {
          loading.value = false
          if (!board.value?.is_final) timer = window.setTimeout(load, 15000)
        }
      }
    }
    timer = window.setTimeout(load, keyword.value ? 220 : 0)
    cleanup(() => {
      request.abort()
      clearTimeout(timer)
    })
  },
  { immediate: true },
)
function mark(cell: ScoreCell) {
  if (cell.accepted)
    return '+' + (cell.wrong_count || '') + (cell.pending ? ' ?' : '')
  if (cell.pending) return '?'
  return cell.wrong_count ? '-' + cell.wrong_count : '—'
}
function elapsed(minutes: number) {
  return [Math.floor(minutes / 60), minutes % 60]
    .map((x) => String(x).padStart(2, '0'))
    .join(':')
}
</script>
<template>
  <section aria-label="比赛排行榜">
    <div class="tools">
      <label class="search-box"
        ><span class="search-icon"></span
        ><input
          v-model="keyword"
          type="search"
          placeholder="搜索用户名或昵称"
          aria-label="搜索用户名或昵称"
      /></label>
      <div class="sync">
        <span v-if="updated" class="muted"
          >{{ updated }} 更新{{
            board?.is_final ? '' : ' · 每 15 秒刷新'
          }}</span
        >
        <button class="text-button" :disabled="loading" @click="refresh++">
          ↻ 刷新
        </button>
      </div>
    </div>
    <p v-if="error" role="alert" class="error-text">{{ error }}</p>
    <p v-if="!board && loading" class="muted">正在计算排名…</p>
    <template v-if="board">
      <div class="summary">
        <strong>{{
          board.is_final
            ? '最终排名'
            : board.status === 'ENDED'
              ? '成绩结算中'
              : board.status === 'UPCOMING'
                ? '赛前预览'
                : '实时排名'
        }}</strong>
        <span>{{ board.participant_count }} 人参赛</span>
        <span v-if="board.pending_count"
          >{{ board.pending_count }} 次提交待判，名次可能变化</span
        >
        <span v-if="board.me" class="mine"
          >我的排名 <strong>#{{ board.me.rank }}</strong> · 通过
          {{ board.me.solved_count }} 题 · 罚时
          {{ board.me.penalty }} 分钟</span
        >
      </div>
      <p v-if="!board.total" class="muted">
        {{ keyword ? '没有匹配的参赛者' : '暂无参赛者' }}
      </p>
      <div
        v-if="rows.length"
        class="scroll"
        tabindex="0"
        aria-label="成绩表，可左右滚动"
      >
        <table>
          <thead>
            <tr>
              <th>排名</th>
              <th class="name">参赛者</th>
              <th>通过</th>
              <th>罚时<small>分钟</small></th>
              <th v-for="task in board.tasks" :key="task.label">
                {{ task.label
                }}<small title="通过人数 / 尝试人数"
                  >{{ task.accepted_count }} / {{ task.attempted_count }}</small
                >
              </th>
            </tr>
          </thead>
          <tbody>
            <tr
              v-for="row in rows"
              :key="row.user_id"
              :class="{ self: row.user_id === board.me?.user_id }"
            >
              <td>
                <b :class="{ top: row.rank <= 3 }">{{ row.rank }}</b>
              </td>
              <th scope="row" class="name">
                {{ row.display_name || row.user_name }}
                <span v-if="row.user_id === board.me?.user_id">我</span
                ><small v-if="row.display_name">@{{ row.user_name }}</small>
              </th>
              <td>
                <strong>{{ row.solved_count }}</strong>
              </td>
              <td>{{ row.penalty }}</td>
              <td v-for="cell in row.task_results" :key="cell.label">
                <div
                  :class="[
                    'mark',
                    cell.pending
                      ? 'waiting'
                      : cell.first_blood
                        ? 'first'
                        : cell.accepted
                          ? 'passed'
                          : cell.wrong_count
                            ? 'failed'
                            : '',
                  ]"
                  :title="
                    cell.label +
                    ' · 错误 ' +
                    cell.wrong_count +
                    ' 次 · 罚时 ' +
                    cell.penalty +
                    ' 分钟' +
                    (cell.first_blood ? ' · 首个通过' : '')
                  "
                >
                  {{ mark(cell)
                  }}<small v-if="cell.accepted_minutes !== null">{{
                    elapsed(cell.accepted_minutes)
                  }}</small>
                </div>
              </td>
            </tr>
          </tbody>
        </table>
      </div>
      <div class="legend">
        <span class="first">首个通过</span><span class="passed">+ 通过</span
        ><span class="failed">− 未通过</span><span class="waiting">? 待判</span
        ><span
          >数字为计罚错误次数，小字为首次通过耗时（时:分）。表头为通过人数 /
          尝试人数。</span
        >
      </div>
      <ElPagination
        v-if="board.total > 50"
        v-model:current-page="page"
        :total="board.total"
        :page-size="50"
        layout="prev,pager,next"
      />
    </template>
  </section>
</template>
<style scoped>
.tools,
.sync,
.summary,
.legend {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 12px;
  font-size: 14px;
}
.tools {
  justify-content: space-between;
}
.sync,
.legend {
  font-size: 13px;
}
.summary {
  margin: 20px 0 14px;
}
.mine {
  margin-left: auto;
}
.scroll {
  overflow: auto;
  border: 1px solid var(--line);
  border-radius: 10px;
  max-height: 68vh;
}
table {
  font-size: 14px;
  border-spacing: 0;
  width: 100%;
  text-align: center;
  font-variant-numeric: tabular-nums;
}
td,
th {
  padding: 7px 8px;
  min-width: 58px;
  border-bottom: 1px solid var(--line);
}
thead th {
  position: sticky;
  top: 0;
  z-index: 2;
  background: var(--surface);
  padding-block: 12px;
}
.name {
  min-width: 125px;
  max-width: 220px;
  overflow-wrap: anywhere;
  text-align: left;
}
.name span {
  font-size: 11px;
  color: #285390;
}
small {
  display: block;
  font-size: 12px;
  font-weight: 400;
  margin-top: 2px;
}
th small {
  color: var(--muted);
}
.self {
  background: #eff5ff;
}
.top {
  color: #995408;
}
.mark {
  display: grid;
  align-content: center;
  border-radius: 6px;
  min-width: 54px;
  min-height: 45px;
  font-weight: 650;
  color: var(--muted);
}
.legend {
  margin: 16px 0;
  color: var(--muted);
  gap: 8px;
}
.legend span {
  padding: 4px 7px;
  border-radius: 5px;
}
.first {
  background: #116547;
  color: white;
}
.passed {
  background: #ddf5e9;
  color: #13583a;
}
.failed {
  background: #ffebeb;
  color: #9c2525;
}
.waiting {
  background: #fff3cd;
  color: #735400;
}
@media (max-width: 650px) {
  .mine {
    margin-left: 0;
  }
  .name {
    min-width: 90px;
  }
  td,
  th {
    padding: 5px;
    min-width: 42px;
  }
}
</style>
