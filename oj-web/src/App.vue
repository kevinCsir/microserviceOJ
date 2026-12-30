<script setup lang="ts">
import { ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { errorMessage, getAccount } from './api/oj'
import AccountMenu from './components/AccountMenu.vue'
import AuthDialog from './components/AuthDialog.vue'
import { useAuthStore } from './stores/auth'

const auth = useAuthStore()
const route = useRoute()
const router = useRouter()
const accountError = ref('')
const accountRetry = ref(0)

watch(
  [() => auth.token, accountRetry],
  async ([token], _, onCleanup) => {
    accountError.value = ''
    if (!token) return

    const controller = new AbortController()
    onCleanup(() => controller.abort())
    try {
      const account = await getAccount(controller.signal)
      if (!controller.signal.aborted && auth.token === token && !auth.account)
        auth.account = account
    } catch (cause) {
      if (!controller.signal.aborted && auth.token === token) {
        accountError.value = errorMessage(cause)
      }
    }
  },
  { immediate: true },
)

watch(
  () => auth.token,
  (token) => {
    if (!token && route.meta.requiresAuth) {
      if (auth.dialog) auth.open('login', route.fullPath)
      void router.replace({ name: 'problems' })
    }
  },
)
</script>

<template>
  <header class="topbar">
    <div class="nav-shell">
      <RouterLink class="brand" to="/">
        <span class="brand-mark" aria-hidden="true">&lt;/&gt;</span>
        Microservice OJ
      </RouterLink>
      <nav class="main-nav" aria-label="主导航">
        <RouterLink to="/">首页</RouterLink>
        <RouterLink
          :to="{ name: 'problems' }"
          :class="{ active: route.name === 'problem' }"
          >题库</RouterLink
        >
        <RouterLink to="/contests" :class="{ active: route.name === 'contest' }"
          >比赛</RouterLink
        >
        <RouterLink
          :to="{ name: 'submissions' }"
          :class="{ active: route.name === 'submission' }"
          >提交记录</RouterLink
        >
        <RouterLink
          v-if="auth.account?.is_admin"
          :to="{ name: 'admin' }"
          :class="{
            active: route.path.startsWith('/admin/'),
          }"
          >管理后台</RouterLink
        >
      </nav>
      <div class="account">
        <AccountMenu v-if="auth.token" />
        <template v-else>
          <button
            class="text-button"
            type="button"
            @click="auth.open('register')"
          >
            注册
          </button>
          <span aria-hidden="true">·</span>
          <button class="text-button" type="button" @click="auth.open('login')">
            登录
          </button>
        </template>
      </div>
    </div>
  </header>
  <main
    v-if="route.meta.requiresAdmin && auth.token && !auth.account?.is_admin"
    class="page-shell"
  >
    <h1>管理后台</h1>
    <template v-if="accountError">
      <p class="error-text" role="alert">{{ accountError }}</p>
      <button class="primary-button" type="button" @click="accountRetry++">
        重试
      </button>
    </template>
    <p v-else-if="!auth.account" role="status">正在核对账号权限…</p>
    <p v-else role="alert">需要管理员权限</p>
  </main>
  <RouterView
    v-else-if="!route.meta.requiresAuth || auth.token"
    v-slot="{ Component }"
  >
    <component :is="Component" :key="route.path" />
  </RouterView>
  <AuthDialog />
</template>
