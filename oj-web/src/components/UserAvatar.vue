<script setup lang="ts">
import { computed } from 'vue'

const props = defineProps<{ name?: string; src?: string }>()
const initial = computed(() =>
  [...(props.name?.trim() || '?')][0].toUpperCase(),
)
</script>

<template>
  <span class="avatar" aria-hidden="true">
    <img v-if="src" :src="src" alt="" />
    <span v-else>{{ initial }}</span>
  </span>
</template>

<style scoped>
.avatar {
  display: inline-grid;
  place-items: center;
  width: var(--avatar-size, 36px);
  aspect-ratio: 1;
  flex: none;
  overflow: hidden;
  border-radius: 50%;
  background: #e4efe8;
  color: #245743;
  font-size: var(--avatar-font, 15px);
  font-weight: 700;
}
.avatar img {
  width: 100%;
  height: 100%;
  object-fit: cover;
}
</style>
