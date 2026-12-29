<script setup lang="ts">
import { computed, onMounted, onUnmounted, ref } from 'vue'
import { errorMessage, listProblems, type Problem } from '../../api/oj'
import DifficultyStars from '../../components/DifficultyStars.vue'
import { difficultyLevels } from '../../utils/difficulty'

const problems = ref<Problem[]>([])
const query = ref('')
const selectedLevel = ref<number | null>(null)
const filtersOpen = ref(false)
const loading = ref(true)
const error = ref('')
const controller = new AbortController()
const hasFilters = computed(
  () => Boolean(query.value.trim()) || selectedLevel.value !== null,
)
const rows = computed(() => {
  const keyword = query.value.trim().toLowerCase()
  return problems.value.filter(
    ({ task_id, task_name, difficulty }) =>
      (selectedLevel.value === null || difficulty === selectedLevel.value) &&
      (String(task_id).includes(keyword) ||
        task_name.toLowerCase().includes(keyword)),
  )
})

function clearFilters() {
  query.value = ''
  selectedLevel.value = null
}

onMounted(async () => {
  try {
    problems.value = await listProblems(controller.signal)
  } catch (cause) {
    if (!controller.signal.aborted) error.value = errorMessage(cause)
  } finally {
    loading.value = false
  }
})
onUnmounted(() => controller.abort())
</script>

<template>
  <main class="page-shell">
    <div class="page-heading">
      <h1>题库</h1>
    </div>
    <div class="catalog-layout">
      <aside class="filter-panel" aria-label="题目筛选">
        <h2 class="filter-title">题目筛选</h2>
        <button
          class="filter-toggle"
          type="button"
          :aria-expanded="filtersOpen"
          aria-controls="catalog-filters"
          @click="filtersOpen = !filtersOpen"
        >
          题目筛选<span v-if="hasFilters" class="muted"> · 筛选中</span>
          <span class="filter-chevron" aria-hidden="true">{{
            filtersOpen ? '−' : '+'
          }}</span>
        </button>
        <div
          id="catalog-filters"
          class="filter-body"
          :class="{ 'is-open': filtersOpen }"
        >
          <label class="search-label" for="catalog-search">搜索题目</label>
          <div class="search-box">
            <span class="search-icon" aria-hidden="true"></span>
            <input
              id="catalog-search"
              v-model="query"
              type="search"
              placeholder="题号或题目名称"
            />
          </div>
          <fieldset>
            <legend>难度</legend>
            <div class="star-filter">
              <button
                v-for="level in difficultyLevels"
                :key="level.value"
                type="button"
                :class="{
                  filled:
                    selectedLevel !== null && level.value <= selectedLevel,
                }"
                :aria-label="`${level.value} 星 · ${level.label}`"
                :title="`${level.value} 星 · ${level.label}`"
                :aria-pressed="selectedLevel === level.value"
                @click="
                  selectedLevel =
                    selectedLevel === level.value ? null : level.value
                "
              >
                <span aria-hidden="true">{{
                  selectedLevel !== null && level.value <= selectedLevel
                    ? '★'
                    : '☆'
                }}</span>
              </button>
            </div>
          </fieldset>
          <button
            v-if="hasFilters"
            class="text-button clear-filters"
            type="button"
            @click="clearFilters"
          >
            清空筛选
          </button>
        </div>
      </aside>
      <section class="catalog-results" aria-label="题目列表">
        <div class="catalog-heading">
          <h2>题目列表</h2>
          <span v-if="!loading && !error" class="muted" role="status"
            >共 {{ rows.length }} 道题</span
          >
        </div>
        <p v-if="loading" class="catalog-message muted" role="status">
          正在加载题目…
        </p>
        <p v-if="error" class="catalog-message error-text" role="alert">
          {{ error }}
        </p>
        <p
          v-if="!loading && !error && !rows.length"
          class="catalog-message muted"
        >
          {{ hasFilters ? '没有找到符合条件的题目' : '暂无题目' }}
        </p>
        <ul v-if="rows.length" class="problem-list catalog-list">
          <li v-for="problem in rows" :key="problem.task_id">
            <RouterLink
              :to="{ name: 'problem', params: { id: problem.task_id } }"
            >
              <span class="problem-id">{{ problem.task_id }}.</span>
              <span class="problem-name">{{ problem.task_name }}</span>
              <DifficultyStars :value="problem.difficulty" />
              <span class="row-arrow" aria-hidden="true">›</span>
            </RouterLink>
          </li>
        </ul>
      </section>
    </div>
  </main>
</template>

<style scoped>
.catalog-layout {
  display: grid;
  grid-template-columns: 248px minmax(0, 1fr);
  gap: 20px;
  align-items: start;
}
.filter-panel,
.catalog-results {
  border: 1px solid var(--line);
  border-radius: 12px;
  background: #fff;
}
.filter-title,
.catalog-heading h2 {
  margin: 0;
  font-size: 15px;
}
.filter-title,
.catalog-heading {
  padding: 14px 16px;
  border-bottom: 1px solid var(--line);
}
.filter-toggle {
  display: none;
}
.filter-body {
  padding: 16px;
}
.search-label,
legend {
  font-size: 13px;
  font-weight: 600;
}
.search-box {
  margin-top: 8px;
  border-radius: 8px;
  padding-inline: 10px;
}
.search-box input {
  flex: 1;
  width: 0;
  min-width: 0;
  font-size: 13px;
}
fieldset {
  min-width: 0;
  margin: 20px 0 0;
  padding: 0;
  border: 0;
}
legend {
  padding: 0 0 8px;
}
.star-filter {
  display: flex;
  gap: 3px;
}
.star-filter button {
  width: 38px;
  min-height: 36px;
  padding: 0;
  border: 0;
  border-radius: 6px;
  background: transparent;
  color: #727272;
  font-size: 24px;
}
.star-filter button.filled {
  color: #966000;
}
.star-filter button:hover {
  background: #f7f0e2;
}
.clear-filters {
  margin-top: 12px;
  font-size: 13px;
}
.catalog-heading {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  font-size: 13px;
}
.catalog-message {
  margin: 0;
  padding: 16px;
}
.catalog-list {
  margin: 0;
  padding: 8px;
}
.catalog-list a {
  display: grid;
  grid-template-columns: auto minmax(0, 1fr) auto auto;
  align-items: center;
  gap: 10px;
}
.problem-name {
  overflow-wrap: anywhere;
}
@media (max-width: 650px) {
  .catalog-layout {
    grid-template-columns: minmax(0, 1fr);
    gap: 12px;
  }
  .filter-title,
  .filter-body:not(.is-open) {
    display: none;
  }
  .filter-toggle {
    display: flex;
    align-items: center;
    gap: 4px;
    width: 100%;
    padding: 12px 14px;
    border: 0;
    border-radius: 12px;
    background: transparent;
    color: inherit;
    font-weight: 600;
    text-align: left;
  }
  .filter-chevron {
    margin-left: auto;
  }
  .filter-body {
    border-top: 1px solid var(--line);
  }
  .catalog-list a {
    padding-inline: 8px;
  }
}
</style>
