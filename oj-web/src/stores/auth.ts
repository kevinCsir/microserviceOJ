import { defineStore } from 'pinia'
import { shallowRef, ref } from 'vue'
import type { RouteLocationRaw } from 'vue-router'
import type { Account } from '../api/oj'

type AuthMode = 'login' | 'register'
const tokenKey = 'oj_token'

export const useAuthStore = defineStore('auth', () => {
  const token = ref(localStorage.getItem(tokenKey))
  const account = shallowRef<Account | null>(null)
  const dialog = shallowRef<{ mode: AuthMode; next?: RouteLocationRaw }>()

  function open(mode: AuthMode, next?: RouteLocationRaw) {
    dialog.value = { mode, next }
  }

  function close() {
    dialog.value = undefined
  }

  function setToken(value: string | null) {
    account.value = null
    token.value = value
    if (value) localStorage.setItem(tokenKey, value)
    else localStorage.removeItem(tokenKey)
  }

  return { token, account, dialog, open, close, setToken }
})
