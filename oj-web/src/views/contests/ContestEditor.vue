<script setup lang="ts">
import { difficultyLabel } from '../../utils/difficulty'
import { computed, onMounted, onUnmounted, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import {
  getAdminContest,
  saveContest,
  listAdminProblems,
  errorMessage,
  type AdminProblem,
  type ContestInput,
} from '../../api/oj'
import ProblemDescription from '../../components/ProblemDescription.vue'
import { localInput } from './format'

const route = useRoute()
const router = useRouter()
const id = route.params.id ? Number(route.params.id) : undefined
const form = ref<ContestInput>({
  score_rule: {
    score_mode: 'ACM',
    penalty_minutes: 20,
    penalize_compile_error: false,
  },
  contest_name: '',
  description: '',
  task_ids: [],
  start_time: '',
  end_time: '',
})
const problems = ref<AdminProblem[]>([])
const selected = computed(() => form.value.task_ids)
const byId = computed(() => new Map(problems.value.map((t) => [t.task_id, t])))
const query = ref('')
const available = computed(() =>
  problems.value.filter(
    (t) =>
      (t.contest_id === null || t.contest_id === id) &&
      !selected.value.includes(t.task_id) &&
      (t.task_id + ' ' + t.task_name)
        .toLowerCase()
        .includes(query.value.trim().toLowerCase()),
  ),
)
const locked = ref(false)
const ended = ref(false)
const initialEnd = ref('')
const loading = ref(true)
const saving = ref(false)
const error = ref('')
const loadError = ref('')
const preview = ref(false)
const controller = new AbortController()
const { signal } = controller
onUnmounted(() => controller.abort())
onMounted(async () => {
  try {
    problems.value = await listAdminProblems(signal)
    if (id) {
      const data = await getAdminContest(id, signal)
      locked.value = data.status !== 'UPCOMING'
      ended.value = data.status === 'ENDED'
      initialEnd.value = localInput(data.end_time)
      form.value = {
        score_rule: data.score_rule,
        contest_name: data.contest_name,
        description: data.description,
        task_ids: data.task_ids,
        start_time: localInput(data.start_time),
        end_time: localInput(data.end_time),
      }
    }
  } catch (e) {
    if (!signal.aborted) loadError.value = errorMessage(e)
  } finally {
    loading.value = false
  }
})
function move(index: number, offset: number) {
  const ids = selected.value
  const [item] = ids.splice(index, 1)
  ids.splice(index + offset, 0, item!)
}
async function save() {
  if (saving.value) return
  const start = new Date(form.value.start_time)
  const end = new Date(form.value.end_time)
  if (!form.value.contest_name.trim() || !(end > start)) {
    error.value = '请填写比赛名称，并确保结束时间晚于开始时间'
    return
  }
  saving.value = true
  try {
    const result = await saveContest(
      id,
      {
        ...form.value,
        start_time: start.toISOString(),
        end_time: end.toISOString(),
      },
      signal,
    )
    if (!signal.aborted) await router.replace('/contests/' + result.contest_id)
  } catch (e) {
    if (!signal.aborted) error.value = errorMessage(e)
  } finally {
    saving.value = false
  }
}
</script>
<template>
  <main class="page-shell">
    <RouterLink class="back-link" to="/admin/contests">‹ 比赛管理</RouterLink>
    <div class="page-heading">
      <h1>{{ id ? '编辑比赛' : '创建比赛' }}</h1>
    </div>
    <p v-if="loading" class="muted">正在加载…</p>
    <p v-else-if="loadError" role="alert" class="error-text">{{ loadError }}</p>
    <form v-else @submit.prevent="save">
      <div class="columns">
        <section>
          <label class="form-field"
            >比赛名称<input
              v-model.trim="form.contest_name"
              maxlength="128"
              required
          /></label>
          <div class="contest-controls">
            <label class="form-field"
              >开始时间<input
                v-model="form.start_time"
                :disabled="locked"
                type="datetime-local"
                step="1"
                required
            /></label>
            <label class="form-field"
              >结束时间<input
                v-model="form.end_time"
                :disabled="ended"
                :min="locked ? initialEnd : undefined"
                type="datetime-local"
                step="1"
                required
            /></label>
          </div>
          <p class="muted">按本地时间填写，比赛结束前均可报名。</p>
          <fieldset :disabled="locked">
            <legend>ACM 计分</legend>
            <label class="form-field"
              >每次错误罚时（分钟）<input
                v-model.number="form.score_rule.penalty_minutes"
                type="number"
                min="0"
                step="1"
                required
            /></label>
            <label
              ><input
                type="checkbox"
                v-model="form.score_rule.penalize_compile_error"
              />
              编译错误计罚</label
            >
          </fieldset>
          <div class="page-heading">
            <label for="description">比赛描述 · Markdown</label
            ><button
              type="button"
              class="text-button"
              @click="preview = !preview"
            >
              {{ preview ? '继续编辑' : '预览' }}
            </button>
          </div>
          <ProblemDescription v-if="preview" :description="form.description" />
          <textarea
            v-else
            id="description"
            v-model="form.description"
            rows="12"
            placeholder="填写赛制、参赛说明和注意事项"
          ></textarea>
        </section>
        <section>
          <strong>比赛题目 · {{ selected.length }}</strong>
          <p v-if="locked" class="muted">
            开赛后题单、开始时间和计分规则已锁定。
          </p>
          <p v-else class="muted">
            按下方顺序展示。保存后，移出比赛的题目将在题库公开。
          </p>
          <ol>
            <li v-for="(tid, i) in selected" :key="tid">
              <div class="row">
                <span>#{{ tid }} {{ byId.get(tid)?.task_name }}</span>
                <button
                  v-if="!locked"
                  type="button"
                  class="text-button"
                  :disabled="!i"
                  @click="move(i, -1)"
                >
                  上移
                </button>
                <button
                  v-if="!locked"
                  type="button"
                  class="text-button"
                  :disabled="i === selected.length - 1"
                  @click="move(i, 1)"
                >
                  下移
                </button>
                <button
                  v-if="!locked"
                  type="button"
                  class="text-button"
                  @click="selected.splice(i, 1)"
                >
                  移除
                </button>
              </div>
            </li>
          </ol>
          <input
            v-if="!locked"
            v-model="query"
            type="search"
            aria-label="搜索可添加的题目"
            placeholder="搜索可添加的题号或名称"
            @keydown.enter.prevent
          />
          <div v-if="!locked" class="options">
            <button
              v-for="t in available"
              :key="t.task_id"
              type="button"
              class="row text-button"
              @click="selected.push(t.task_id)"
            >
              <span>#{{ t.task_id }} {{ t.task_name }}</span
              ><small class="muted">{{ difficultyLabel(t.difficulty) }}</small>
              ＋ 添加
            </button>
            <p v-if="!available.length" class="muted">没有可添加的题目</p>
          </div>
        </section>
      </div>
      <div class="editor-actions">
        <p v-if="error" role="alert" class="error-text">{{ error }}</p>
        <RouterLink class="text-button" to="/admin/contests">取消</RouterLink
        ><button class="primary-button" :disabled="saving">
          {{ saving ? '保存中…' : '保存比赛' }}
        </button>
      </div>
    </form>
  </main>
</template>
<style scoped>
fieldset {
  border: 1px solid var(--line);
  padding: 14px;
  border-radius: 8px;
  display: grid;
  gap: 12px;
  font-size: 14px;
}
fieldset input[type='checkbox'] {
  width: auto;
}

.columns {
  display: grid;
  grid-template-columns: 1.1fr 1fr;
  gap: 36px;
  margin-bottom: 30px;
}
section {
  min-width: 0;
}
input,
textarea {
  box-sizing: border-box;
  width: 100%;
  font: inherit;
  padding: 10px;
  border: 1px solid #ccc;
  border-radius: 6px;
  background: white;
}
textarea {
  resize: vertical;
}
.contest-controls {
  margin-top: 18px;
}
.form-field {
  flex: 1;
  min-width: min(220px, 100%);
}
.page-heading {
  margin: 22px 0 10px;
}
ol {
  padding-left: 24px;
}
.row {
  display: flex;
  align-items: center;
  gap: 10px;
  width: 100%;
  padding: 9px 0;
  border-bottom: 1px solid var(--line);
  font-size: 14px;
  white-space: nowrap;
}
.row span {
  flex: 1;
  text-align: left;
  white-space: normal;
  overflow-wrap: anywhere;
}
button:disabled {
  opacity: 0.35;
  cursor: default;
}
.options {
  max-height: 300px;
  overflow: auto;
}
.muted {
  font-size: 14px;
}
@media (max-width: 850px) {
  .columns {
    grid-template-columns: 1fr;
  }
}
</style>
