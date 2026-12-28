<script setup lang="ts">
import { computed } from 'vue'
import { renderDescription } from '../utils/description'

const props = defineProps<{ description: string }>()
const html = computed(() => renderDescription(props.description))
</script>

<template>
  <!-- eslint-disable-next-line vue/no-v-html -- Markdown rendering has raw HTML disabled. -->
  <div class="description" v-html="html"></div>
</template>

<style scoped>
.description :deep(img) {
  display: block;
  max-width: 100%;
  height: auto;
  margin-block: 10px;
}

.description :deep(pre) {
  overflow-x: auto;
  padding: 12px;
  background: var(--surface);
  border: 1px solid var(--line);
  border-radius: 6px;
}

.description :deep(table) {
  display: block;
  overflow-x: auto;
  border-collapse: collapse;
}

.description :deep(th),
.description :deep(td) {
  padding: 6px 10px;
  border: 1px solid var(--line);
}
</style>
