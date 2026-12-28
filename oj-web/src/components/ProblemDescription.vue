<script setup lang="ts">
import { computed } from 'vue'
import { descriptionParts } from '../utils/description'

const props = defineProps<{ description: string }>()
const parts = computed(() => descriptionParts(props.description))
</script>

<template>
  <div class="description">
    <template v-for="(part, index) in parts" :key="index">
      <img
        v-if="'src' in part"
        :src="part.src"
        :alt="part.alt"
        loading="lazy"
        referrerpolicy="no-referrer"
      />
      <span v-else>{{ part.text }}</span>
    </template>
  </div>
</template>

<style scoped>
img {
  display: block;
  max-width: 100%;
  height: auto;
  margin-block: 10px;
}
</style>
