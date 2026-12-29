<script setup lang="ts">
import { computed } from 'vue'
import { difficultyLevels, getDifficultyLevel } from '../utils/difficulty'

const props = defineProps<{ value: number | null }>()
const level = computed(() => getDifficultyLevel(props.value))
</script>

<template>
  <span
    v-if="level"
    class="difficulty-stars"
    role="img"
    :aria-label="`${level.value} 星 · ${level.label}`"
    :title="level.label"
  >
    <span aria-hidden="true"
      >{{ '★'.repeat(level.value)
      }}<span class="empty">{{
        '★'.repeat(difficultyLevels.length - level.value)
      }}</span></span
    >
  </span>
  <span v-else class="difficulty-stars muted">未定级</span>
</template>

<style scoped>
.difficulty-stars {
  color: #966000;
  font-size: 13px;
  letter-spacing: 0.06em;
  white-space: nowrap;
}
.empty {
  color: #ccc;
}
.muted {
  color: var(--muted);
}
</style>
