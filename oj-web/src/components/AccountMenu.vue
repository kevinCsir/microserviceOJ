<script setup lang="ts">
import { onMounted, onUnmounted, ref, watch } from 'vue'
import { useRoute } from 'vue-router'
import { useAuthStore } from '../stores/auth'
import UserAvatar from './UserAvatar.vue'

const auth = useAuthStore()
const route = useRoute()
const open = ref(false)
const wrapper = ref<HTMLElement>()
const trigger = ref<HTMLButtonElement>()

function clickOutside(event: PointerEvent) {
  if (!wrapper.value?.contains(event.target as Node)) open.value = false
}

function escape(event: KeyboardEvent) {
  if (event.key !== 'Escape' || !open.value) return
  open.value = false
  trigger.value?.focus()
}

watch(
  () => route.fullPath,
  () => {
    open.value = false
  },
)
onMounted(() => {
  document.addEventListener('pointerdown', clickOutside)
  document.addEventListener('keydown', escape)
})
onUnmounted(() => {
  document.removeEventListener('pointerdown', clickOutside)
  document.removeEventListener('keydown', escape)
})
</script>

<template>
  <div ref="wrapper" class="account-menu">
    <button
      ref="trigger"
      class="avatar-trigger"
      type="button"
      aria-label="账号菜单"
      :aria-expanded="open"
      aria-controls="account-menu-panel"
      @click="open = !open"
    >
      <UserAvatar :name="auth.account?.user_name" :src="auth.account?.avatar" />
    </button>
    <div v-show="open" id="account-menu-panel" class="account-panel">
      <RouterLink
        class="account-summary"
        :to="{ name: 'profile' }"
        @click="open = false"
      >
        <UserAvatar
          :name="auth.account?.user_name"
          :src="auth.account?.avatar"
        />
        <span class="account-identity">
          <strong>{{
            auth.account?.display_name || auth.account?.user_name || '我的主页'
          }}</strong>
          <small v-if="auth.account" class="muted"
            >@{{ auth.account.user_name }}</small
          >
        </span>
        <span aria-hidden="true">›</span>
      </RouterLink>
      <RouterLink
        class="account-item"
        :to="{ name: 'profile-edit' }"
        @click="open = false"
      >
        编辑个人资料
      </RouterLink>
      <button
        class="account-item sign-out"
        type="button"
        @click="auth.setToken(null)"
      >
        退出登录
      </button>
    </div>
  </div>
</template>

<style scoped>
.account-menu {
  position: relative;
}
.avatar-trigger {
  display: grid;
  padding: 2px;
  border: 0;
  border-radius: 50%;
  background: transparent;
}
.avatar-trigger:hover,
.avatar-trigger[aria-expanded='true'] {
  background: #c9ded1;
}
.account-panel {
  position: absolute;
  z-index: 20;
  top: calc(100% + 10px);
  right: 0;
  width: min(264px, calc(100vw - 24px));
  padding: 8px;
  border: 1px solid var(--line);
  border-radius: 14px;
  background: #fff;
  box-shadow: 0 12px 32px #1b29201c;
  color: #242424;
}
.account-summary {
  display: flex;
  align-items: center;
  gap: 12px;
  padding: 10px;
  border-radius: 8px;
  --avatar-size: 44px;
}
.account-identity {
  display: grid;
  flex: 1;
  min-width: 0;
  gap: 3px;
}
.account-identity > * {
  overflow: hidden;
  text-overflow: ellipsis;
}
.account-item {
  display: block;
  width: 100%;
  padding: 10px;
  border: 0;
  border-radius: 8px;
  background: transparent;
  color: inherit;
  text-align: left;
}
.sign-out {
  margin-top: 5px;
  border-top: 1px solid var(--line);
  border-top-left-radius: 0;
  border-top-right-radius: 0;
}
.account-summary:hover,
.account-item:hover {
  background: var(--surface);
}
</style>
