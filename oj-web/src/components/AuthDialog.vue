<script setup lang="ts">
import { ElButton, ElDialog, ElInput } from 'element-plus'
import { computed, onUnmounted, ref, watch } from 'vue'
import { useRouter } from 'vue-router'
import { errorMessage, login, register } from '../api/oj'
import { useAuthStore } from '../stores/auth'

const auth = useAuthStore()
const router = useRouter()
const visible = computed({
  get: () => Boolean(auth.dialog),
  set: (value) => {
    if (!value) auth.close()
  },
})
const registering = computed(() => auth.dialog?.mode === 'register')
const userName = ref('')
const password = ref('')
const confirmation = ref('')
const error = ref('')
const notice = ref('')
const busy = ref(false)
const accountInput = ref<InstanceType<typeof ElInput>>()
let request: AbortController | undefined

watch(
  () => auth.dialog,
  (dialog) => {
    request?.abort()
    busy.value = false
    password.value = ''
    confirmation.value = ''
    error.value = ''
    notice.value = ''
    if (!dialog) userName.value = ''
  },
  { flush: 'sync' },
)

onUnmounted(() => request?.abort())

async function submit() {
  if (busy.value || !auth.dialog) return
  error.value = ''
  if (registering.value && password.value !== confirmation.value) {
    error.value = '两次输入的密码不一致'
    return
  }

  const { mode, next } = auth.dialog
  const body = { user_name: userName.value, password: password.value }
  const controller = new AbortController()
  request = controller
  busy.value = true
  try {
    if (mode === 'register') {
      await register(body, controller.signal)
      if (controller.signal.aborted) return
      auth.open('login', next)
      notice.value = '注册成功，请登录'
      return
    }
    const data = await login(body, controller.signal)
    if (controller.signal.aborted) return
    auth.setToken(data.access_token)
    auth.close()
    if (next) await router.push(next)
  } catch (cause) {
    if (!controller.signal.aborted) error.value = errorMessage(cause)
  } finally {
    if (request === controller) {
      request = undefined
      busy.value = false
    }
  }
}
</script>

<template>
  <ElDialog
    v-model="visible"
    :title="registering ? '注册' : '登录'"
    class="auth-dialog"
    modal-class="auth-overlay"
    width="min(400px, calc(100% - 32px))"
    align-center
    append-to-body
    @opened="accountInput?.focus()"
  >
    <form class="auth-form" @submit.prevent="submit">
      <div class="form-field">
        <label for="auth-username">用户 ID</label>
        <ElInput
          id="auth-username"
          ref="accountInput"
          v-model="userName"
          autocomplete="username"
          required
          :maxlength="64"
        />
      </div>
      <div class="form-field">
        <label for="auth-password">密码</label>
        <ElInput
          id="auth-password"
          v-model="password"
          type="password"
          :autocomplete="registering ? 'new-password' : 'current-password'"
          required
          :minlength="registering ? 6 : undefined"
          :maxlength="128"
          show-password
        />
      </div>
      <div v-if="registering" class="form-field">
        <label for="auth-confirmation">确认密码</label>
        <ElInput
          id="auth-confirmation"
          v-model="confirmation"
          type="password"
          autocomplete="new-password"
          required
          :minlength="6"
          :maxlength="128"
        />
      </div>
      <p v-if="error" class="error-text" role="alert">{{ error }}</p>
      <p v-if="notice" class="notice-text" role="status">{{ notice }}</p>
      <ElButton class="auth-submit" native-type="submit" :loading="busy">{{
        registering ? '注册' : '登录'
      }}</ElButton>
    </form>
    <div class="auth-switch">
      {{ registering ? '已有账号？' : '还没有账号？' }}
      <button
        class="text-button"
        type="button"
        @click="
          auth.open(registering ? 'login' : 'register', auth.dialog?.next)
        "
      >
        {{ registering ? '返回登录' : '注册账号' }}
      </button>
    </div>
  </ElDialog>
</template>
