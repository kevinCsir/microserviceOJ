<script setup lang="ts">
import { computed, nextTick, ref, watch } from 'vue'
import type { Activity } from '../api/oj'

const props = defineProps<{ activity: Activity }>()
const colors = ['#edf0ee', '#a9dfb8', '#64c487', '#329b5e', '#167041']
const dayMs = 86_400_000
const selected = ref('')
const grid = ref<HTMLElement>()

const calendar = computed(() => {
  // Date-only values are server calendar days. UTC here keeps browser DST out of the grid.
  const first = Date.parse(props.activity.start)
  const last = Date.parse(props.activity.end)
  const offset = (new Date(first).getUTCDay() + 6) % 7
  const counts = new Map(
    props.activity.days.map(({ date, count }) => [date, count]),
  )
  const cells = []
  const months = []
  for (let time = first, index = offset; time <= last; time += dayMs, index++) {
    const day = new Date(time)
    const date = day.toISOString().slice(0, 10)
    const column = Math.floor(index / 7) + 1
    const count = counts.get(date) ?? 0
    const level =
      count === 0 ? 0 : count < 3 ? 1 : count < 6 ? 2 : count < 10 ? 3 : 4
    cells.push({ date, column, row: (index % 7) + 2, count, level })
    if (day.getUTCDate() === 1 || (time === first && day.getUTCDate() <= 14)) {
      months.push({ column, label: `${day.getUTCMonth() + 1}月` })
    }
  }
  return { cells, months, columns: cells.at(-1)?.column ?? 1 }
})

watch(
  () => props.activity.end,
  (end) => {
    selected.value = end
  },
  { immediate: true },
)
const selection = computed(() =>
  calendar.value.cells.find(({ date }) => date === selected.value),
)

async function navigate(event: KeyboardEvent, index: number) {
  const offsets: Record<string, number> = {
    ArrowUp: -1,
    ArrowDown: 1,
    ArrowLeft: -7,
    ArrowRight: 7,
  }
  const offset = offsets[event.key]
  if (offset === undefined) return
  event.preventDefault()
  const cell = calendar.value.cells[index + offset]
  if (!cell) return
  selected.value = cell.date
  await nextTick()
  grid.value
    ?.querySelector<HTMLButtonElement>(`[data-date="${cell.date}"]`)
    ?.focus()
}
</script>

<template>
  <div class="calendar-scroll">
    <div
      ref="grid"
      class="calendar"
      role="group"
      aria-label="提交日历，可用方向键查看日期"
      :style="{ '--columns': calendar.columns }"
    >
      <span
        v-for="month in calendar.months"
        :key="month.column"
        class="month"
        :style="{ gridColumn: month.column }"
      >
        {{ month.label }}
      </span>
      <button
        v-for="(cell, index) in calendar.cells"
        :key="cell.date"
        type="button"
        class="calendar-day"
        :data-date="cell.date"
        :tabindex="cell.date === selected ? 0 : -1"
        :aria-label="`${cell.date}，${cell.count} 次提交`"
        :title="`${cell.date} · ${cell.count} 次提交`"
        :style="{
          gridColumn: cell.column,
          gridRow: cell.row,
          background: colors[cell.level],
        }"
        @click="selected = cell.date"
        @focus="selected = cell.date"
        @keydown="navigate($event, index)"
      ></button>
    </div>
  </div>
  <div class="calendar-footer">
    <span v-if="selection"
      >{{ selection.date }} · {{ selection.count }} 次提交</span
    >
    <span class="legend" aria-label="颜色越深，提交次数越多">
      少
      <i
        v-for="color in colors"
        :key="color"
        :style="{ background: color }"
      ></i>
      多
    </span>
  </div>
</template>

<style scoped>
.calendar-scroll {
  overflow-x: auto;
}
.calendar {
  display: grid;
  grid-template-columns: repeat(var(--columns), minmax(9px, 1fr));
  grid-template-rows: 20px repeat(7, auto);
  gap: 3px;
  padding: 3px;
}
.calendar-day {
  width: 100%;
  min-width: 0;
  aspect-ratio: 1;
  padding: 0;
  border: 0;
  border-radius: 3px;
}
.calendar-day:hover,
.calendar-day:focus-visible {
  outline: 1px solid #245743;
  outline-offset: 1px;
}
.month {
  grid-row: 1;
  align-self: center;
  color: var(--muted);
  font-size: 11px;
  white-space: nowrap;
}
.calendar-footer,
.legend {
  display: flex;
  align-items: center;
  gap: 5px;
  color: var(--muted);
  font-size: 12px;
}
.calendar-footer {
  justify-content: space-between;
  margin-top: 10px;
}
.legend i {
  width: 11px;
  aspect-ratio: 1;
  border-radius: 3px;
}
</style>
