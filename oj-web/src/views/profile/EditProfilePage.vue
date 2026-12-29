<script setup lang="ts">
import { onMounted, onUnmounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import {
  errorMessage,
  getProfile,
  saveProfile,
  type ProfileFields,
} from '../../api/oj'
import UserAvatar from '../../components/UserAvatar.vue'
import { useAuthStore } from '../../stores/auth'

const auth = useAuthStore()
const router = useRouter()
const controller = new AbortController()
const form = ref<ProfileFields>()
const username = ref('')
const loadError = ref('')
const saveError = ref('')
const avatarError = ref('')
const processing = ref(false)
const saving = ref(false)

async function load() {
  loadError.value = ''
  try {
    const profile = await getProfile(controller.signal)
    if (controller.signal.aborted) return
    const { display_name, signature, birthday, avatar } = profile
    form.value = { display_name, signature, birthday, avatar }
    username.value = profile.user_name
  } catch (cause) {
    if (!controller.signal.aborted) loadError.value = errorMessage(cause)
  }
}

async function chooseAvatar(event: Event) {
  const input = event.target as HTMLInputElement
  const file = input.files?.[0]
  input.value = ''
  avatarError.value = ''
  if (!file || !form.value || processing.value || saving.value) return
  if (
    !['image/jpeg', 'image/png', 'image/webp'].includes(file.type) ||
    file.size > 5 * 1024 * 1024
  ) {
    avatarError.value = '请选择 5 MiB 以内的 PNG、JPEG 或 WebP 图片'
    return
  }

  processing.value = true
  try {
    const bitmap = await createImageBitmap(file)
    try {
      if (controller.signal.aborted) return
      const canvas = document.createElement('canvas')
      canvas.width = canvas.height = 128
      const context = canvas.getContext('2d')
      if (!context) throw new Error('Canvas unavailable')
      const size = Math.min(bitmap.width, bitmap.height)
      context.fillStyle = '#fff'
      context.fillRect(0, 0, 128, 128)
      context.drawImage(
        bitmap,
        (bitmap.width - size) / 2,
        (bitmap.height - size) / 2,
        size,
        size,
        0,
        0,
        128,
        128,
      )
      const avatar = canvas.toDataURL('image/jpeg', 0.85)
      if (!avatar.startsWith('data:image/jpeg;base64,'))
        throw new Error('JPEG unavailable')
      form.value.avatar = avatar
    } finally {
      bitmap.close()
    }
  } catch {
    if (!controller.signal.aborted)
      avatarError.value = '无法读取这张图片，请重新选择'
  } finally {
    processing.value = false
  }
}

function removeAvatar() {
  if (!form.value) return
  form.value.avatar = ''
  avatarError.value = ''
}

async function save() {
  if (!form.value || saving.value || processing.value) return
  const token = auth.token
  saving.value = true
  saveError.value = ''
  try {
    const profile = await saveProfile(form.value, controller.signal)
    if (controller.signal.aborted || auth.token !== token) return
    const { user_id, user_name, is_admin, display_name, avatar } = profile
    auth.account = { user_id, user_name, is_admin, display_name, avatar }
    await router.push({ name: 'profile' })
  } catch (cause) {
    if (!controller.signal.aborted) saveError.value = errorMessage(cause)
  } finally {
    saving.value = false
  }
}

onMounted(load)
onUnmounted(() => controller.abort())
</script>

<template>
  <main class="page-shell edit-page">
    <RouterLink class="back-link" :to="{ name: 'profile' }"
      >‹ 我的主页</RouterLink
    >
    <h1>编辑个人资料</h1>
    <template v-if="loadError">
      <p class="error-text" role="alert">{{ loadError }}</p>
      <button class="primary-button" type="button" @click="load">重试</button>
    </template>
    <p v-else-if="!form" class="muted" role="status">正在加载个人资料…</p>
    <form v-else @submit.prevent="save">
      <fieldset :disabled="saving">
        <div class="avatar-field">
          <UserAvatar :name="username" :src="form.avatar" />
          <div>
            <label for="profile-avatar">头像</label>
            <input
              id="profile-avatar"
              type="file"
              accept="image/png,image/jpeg,image/webp"
              :disabled="processing"
              @change="chooseAvatar"
            />
            <button
              v-if="form.avatar"
              class="text-button muted"
              type="button"
              :disabled="processing"
              @click="removeAvatar"
            >
              移除头像
            </button>
            <p class="muted hint">
              PNG、JPEG 或 WebP，最大 5 MiB。图片会居中裁成正方形。
            </p>
            <p v-if="processing" class="muted" role="status">正在处理头像…</p>
            <p v-if="avatarError" class="error-text" role="alert">
              {{ avatarError }}
            </p>
          </div>
        </div>
        <label for="profile-username">用户名</label>
        <input id="profile-username" :value="username" readonly />
        <label for="profile-name">昵称</label>
        <input
          id="profile-name"
          v-model="form.display_name"
          maxlength="32"
          :placeholder="username"
        />
        <label for="profile-signature">个性签名</label>
        <textarea
          id="profile-signature"
          v-model="form.signature"
          rows="3"
          maxlength="160"
        />
        <label for="profile-birthday">生日（仅自己可见）</label>
        <input id="profile-birthday" v-model="form.birthday" type="date" />
      </fieldset>
      <p v-if="saveError" class="error-text" role="alert">{{ saveError }}</p>
      <div class="edit-actions">
        <button
          class="primary-button"
          type="submit"
          :disabled="saving || processing"
        >
          {{ saving ? '正在保存…' : '保存资料' }}
        </button>
        <RouterLink class="text-button muted" :to="{ name: 'profile' }"
          >取消</RouterLink
        >
      </div>
    </form>
  </main>
</template>

<style scoped>
.edit-page {
  max-width: 620px;
}
form {
  margin-top: 20px;
  padding: clamp(14px, 4vw, 26px);
  border: 1px solid var(--line);
  border-radius: 14px;
}
fieldset {
  display: grid;
  min-width: 0;
  gap: 10px;
  padding: 0;
  margin: 0;
  border: 0;
}
label {
  display: block;
  font-size: 14px;
  font-weight: 600;
}
fieldset > input,
textarea {
  width: 100%;
  margin-bottom: 8px;
  padding: 9px 11px;
  border: 1px solid #d8d8d8;
  border-radius: 8px;
  font: inherit;
}
input[readonly] {
  background: var(--surface);
}
textarea {
  resize: vertical;
}
.avatar-field {
  display: flex;
  align-items: flex-start;
  gap: 14px;
  margin-bottom: 8px;
  --avatar-size: 64px;
  --avatar-font: 24px;
}
.avatar-field > div {
  min-width: 0;
}
input[type='file'] {
  display: block;
  max-width: 100%;
  margin-block: 6px;
  font-size: 13px;
}
.hint {
  margin: 4px 0;
  font-size: 12px;
}
.edit-actions {
  display: flex;
  align-items: center;
  gap: 14px;
  margin-top: 14px;
}
</style>
