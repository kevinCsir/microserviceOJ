<script setup lang="ts">
import { onMounted, onUnmounted, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import {
  createProblem,
  errorMessage,
  getAdminProblem,
  updateProblem,
} from '../api/oj'
import ProblemDescription from '../components/ProblemDescription.vue'
import {
  imageMarkdown,
  imageUrl,
  localImageMaxBytes,
  localImageTypes,
} from '../utils/description'
import { difficultyLevels, getDifficultyLevel } from '../utils/difficulty'

const route = useRoute()
const router = useRouter()
const editingId = route.name === 'admin-edit' ? String(route.params.id) : ''
const sourceId = editingId
const loadingSource = ref(Boolean(sourceId))
const sourceError = ref('')
const title = ref('')
const difficulty = ref<number | null | 'legacy'>(null)
const legacyDifficulty = ref<number>()
const contestId = ref<number | ''>('')
const description = ref('')
const tests = ref([{ id: 0, input: '', output: '' }])
const preview = ref(false)
const imageFormOpen = ref(false)
const imageMode = ref<'file' | 'link'>('file')
const imageFile = ref<File | null>(null)
const readingImage = ref(false)
const imageAddress = ref('')
const imageAlt = ref('')
const imageError = ref('')
const formError = ref('')
const saving = ref(false)
const requests = new AbortController()
let nextTestId = 1
let imageReader: FileReader | undefined

async function loadSource() {
  loadingSource.value = true
  sourceError.value = ''
  try {
    const problem = await getAdminProblem(sourceId, requests.signal)
    if (!requests.signal.aborted) {
      title.value = problem.task_name
      const currentDifficulty = problem.difficulty
      legacyDifficulty.value =
        currentDifficulty !== null && !getDifficultyLevel(currentDifficulty)
          ? currentDifficulty
          : undefined
      difficulty.value =
        legacyDifficulty.value === undefined ? currentDifficulty : 'legacy'
      contestId.value = problem.contest_id ?? ''
      description.value = problem.description
      tests.value = problem.tests.map((test, index) => ({
        id: index,
        input: String(test.input ?? ''),
        output: String(test.output ?? ''),
      }))
      nextTestId = tests.value.length
      preview.value = true
    }
  } catch (cause) {
    if (!requests.signal.aborted) sourceError.value = errorMessage(cause)
  } finally {
    loadingSource.value = false
  }
}

function addTest() {
  tests.value.push({ id: nextTestId++, input: '', output: '' })
}

function showPreview() {
  preview.value = true
  imageFormOpen.value = false
  imageFile.value = null
}

function toggleImageForm() {
  preview.value = false
  imageFormOpen.value = !imageFormOpen.value
  if (!imageFormOpen.value) imageFile.value = null
}

function changeImageMode(mode: 'file' | 'link') {
  if (imageMode.value === mode) return
  imageMode.value = mode
  imageFile.value = null
  imageError.value = ''
}

function selectImage(event: Event) {
  imageFile.value = (event.target as HTMLInputElement).files?.[0] ?? null
  imageError.value = ''
}

function readImage(file: File): Promise<string> {
  return new Promise((resolve, reject) => {
    const reader = new FileReader()
    imageReader = reader
    reader.onload = () => resolve(String(reader.result))
    reader.onerror = reader.onabort = reject
    reader.readAsDataURL(file)
  })
}

function appendImage(src: string) {
  const text = description.value.trimEnd()
  const image = imageMarkdown(src, imageAlt.value)
  description.value = text ? text + '\n\n' + image + '\n' : image + '\n'
  imageAddress.value = ''
  imageAlt.value = ''
  imageError.value = ''
  showPreview()
}

async function insertImage() {
  if (readingImage.value) return
  imageError.value = ''
  if (imageMode.value === 'link') {
    const src = imageUrl(imageAddress.value)
    if (src) appendImage(src)
    else imageError.value = '请输入有效的 HTTPS 图片地址'
    return
  }

  const file = imageFile.value
  if (
    !file ||
    !localImageTypes.includes(file.type) ||
    !file.size ||
    file.size > localImageMaxBytes
  ) {
    imageError.value = '请选择不超过 500 KB 的 PNG、JPEG 或 WebP 图片'
    return
  }
  readingImage.value = true
  try {
    const src = await readImage(file)
    if (!requests.signal.aborted) appendImage(src)
  } catch {
    if (!requests.signal.aborted) imageError.value = '图片读取失败，请重新选择'
  } finally {
    imageReader = undefined
    readingImage.value = false
  }
}

async function save() {
  if (saving.value || readingImage.value) return
  const taskName = title.value.trim()
  const taskDescription = description.value.trim()
  if (!taskName || !taskDescription) {
    formError.value = '请填写题目名称和题目描述'
    if (!taskDescription) preview.value = false
    return
  }

  formError.value = ''
  saving.value = true
  try {
    const body = {
      task_name: taskName,
      contest_id: contestId.value === '' ? null : contestId.value,
      description: taskDescription,
      tests: tests.value.map(({ input, output }) => ({ input, output })),
    }
    if (editingId) {
      const selectedDifficulty = difficulty.value
      const saved = await updateProblem(
        editingId,
        selectedDifficulty === 'legacy'
          ? body
          : { ...body, difficulty: selectedDifficulty },
        requests.signal,
      )
      if (selectedDifficulty !== 'legacy' && !requests.signal.aborted) {
        const savedDifficulty =
          saved?.difficulty === undefined
            ? (await getAdminProblem(editingId, requests.signal)).difficulty
            : saved.difficulty
        if (savedDifficulty !== selectedDifficulty) {
          formError.value = '服务端尚未保存选中的难度，请检查 API 版本后重试'
          return
        }
      }
    } else {
      await createProblem(
        {
          ...body,
          difficulty: difficulty.value === 'legacy' ? null : difficulty.value,
        },
        requests.signal,
      )
    }
    if (!requests.signal.aborted) await router.replace({ name: 'admin' })
  } catch (cause) {
    if (!requests.signal.aborted) formError.value = errorMessage(cause)
  } finally {
    saving.value = false
  }
}

onMounted(() => {
  if (sourceId) void loadSource()
})
onUnmounted(() => {
  requests.abort()
  imageReader?.abort()
})
</script>

<template>
  <main class="page-shell">
    <RouterLink class="back-link" :to="{ name: 'admin' }"
      >‹ 返回题目管理</RouterLink
    >
    <div class="page-heading">
      <h1>{{ editingId ? '修改题目' : '添加题目' }}</h1>
    </div>

    <p v-if="loadingSource" role="status">正在读取原题…</p>
    <template v-else-if="sourceError">
      <p class="error-text" role="alert">{{ sourceError }}</p>
      <button class="primary-button" type="button" @click="loadSource">
        重试
      </button>
    </template>
    <form v-else @submit.prevent="save">
      <fieldset
        class="workspace task-workspace"
        :disabled="saving || readingImage"
      >
        <section class="panel">
          <h2 class="panel-bar">题目信息</h2>
          <div class="panel-body task-fields">
            <div class="contest-controls">
              <label class="form-field">
                难度（可选）
                <select v-model="difficulty">
                  <option :value="null">未定级</option>
                  <option v-if="legacyDifficulty !== undefined" value="legacy">
                    旧难度待更新（{{ legacyDifficulty }}）
                  </option>
                  <option
                    v-for="level in difficultyLevels"
                    :key="level.value"
                    :value="level.value"
                  >
                    {{ level.label }}
                  </option>
                </select>
              </label>
              <label class="form-field"
                >比赛 ID（可选）<input
                  v-model.number="contestId"
                  type="number"
                  min="1"
                  step="1"
                  placeholder="公开题目"
              /></label>
            </div>
            <div class="form-field">
              <label for="task-title">题目名称</label>
              <input id="task-title" v-model="title" maxlength="128" required />
            </div>
            <div class="form-field">
              <div class="section-controls">
                <strong v-if="preview">题目描述</strong>
                <label v-else for="task-description">题目描述</label>
                <div class="inline-actions">
                  <button
                    class="text-button"
                    type="button"
                    :aria-pressed="!preview"
                    @click="preview = false"
                  >
                    编辑
                  </button>
                  <button
                    class="text-button"
                    type="button"
                    :aria-pressed="preview"
                    @click="showPreview"
                  >
                    预览
                  </button>
                  <button
                    class="image-button"
                    type="button"
                    :aria-expanded="imageFormOpen"
                    @click="toggleImageForm"
                  >
                    插入图片
                  </button>
                </div>
              </div>
              <template v-if="preview">
                <div class="preview-area">
                  <ProblemDescription
                    v-if="description.trim()"
                    :description="description"
                  />
                  <p v-else class="muted">暂无题目描述</p>
                </div>
              </template>
              <template v-else>
                <textarea
                  id="task-description"
                  v-model="description"
                  rows="9"
                  placeholder="支持 Markdown，可用三个反引号输入样例代码块"
                ></textarea>
                <div v-if="imageFormOpen" class="image-fields task-fields">
                  <div
                    class="inline-actions"
                    role="group"
                    aria-label="图片来源"
                  >
                    <button
                      class="text-button"
                      type="button"
                      :aria-pressed="imageMode === 'file'"
                      @click="changeImageMode('file')"
                    >
                      本地图片
                    </button>
                    <button
                      class="text-button"
                      type="button"
                      :aria-pressed="imageMode === 'link'"
                      @click="changeImageMode('link')"
                    >
                      图片链接
                    </button>
                  </div>
                  <div v-if="imageMode === 'file'" class="form-field">
                    <label for="task-image-file">选择图片</label>
                    <input
                      id="task-image-file"
                      type="file"
                      :accept="localImageTypes.join(',')"
                      aria-describedby="task-image-limit"
                      @change="selectImage"
                    />
                    <small id="task-image-limit" class="muted"
                      >PNG、JPEG 或 WebP，单张最多 500 KB。</small
                    >
                  </div>
                  <div v-else class="form-field">
                    <label for="task-image-address">HTTPS 图片地址</label>
                    <input
                      id="task-image-address"
                      v-model="imageAddress"
                      inputmode="url"
                      autocomplete="off"
                      @keydown.enter.prevent="insertImage"
                    />
                  </div>
                  <div class="form-field">
                    <label for="task-image-alt">图片说明</label>
                    <input
                      id="task-image-alt"
                      v-model="imageAlt"
                      @keydown.enter.prevent="insertImage"
                    />
                  </div>
                  <p v-if="imageError" class="error-text" role="alert">
                    {{ imageError }}
                  </p>
                  <button
                    class="primary-button add-control"
                    type="button"
                    @click="insertImage"
                  >
                    {{ readingImage ? '正在读取…' : '插入到题目描述' }}
                  </button>
                </div>
              </template>
            </div>
          </div>
        </section>

        <section class="panel">
          <h2 class="panel-bar">判题测试点</h2>
          <div class="panel-body task-fields">
            <p v-if="editingId" class="muted hint">
              修改会保留题号和历史提交记录，后续提交使用新的测试点。
            </p>
            <p class="muted hint">
              测试点供后台判题使用。公开样例可以写在题目描述里。
            </p>
            <fieldset
              v-for="(test, index) in tests"
              :key="test.id"
              class="test-case"
            >
              <legend>测试点 {{ index + 1 }}</legend>
              <div class="test-fields">
                <div class="form-field">
                  <label :for="`test-input-${test.id}`">输入</label>
                  <textarea
                    :id="`test-input-${test.id}`"
                    v-model="test.input"
                    rows="4"
                    aria-describedby="test-input-hint"
                    spellcheck="false"
                  ></textarea>
                  <small v-if="index === 0" id="test-input-hint" class="muted"
                    >填写程序读到的数据，例如 1 2。需要换行时直接按回车。</small
                  >
                </div>
                <div class="form-field">
                  <label :for="`test-output-${test.id}`">预期输出</label>
                  <textarea
                    :id="`test-output-${test.id}`"
                    v-model="test.output"
                    rows="4"
                    aria-describedby="test-output-hint"
                    spellcheck="false"
                  ></textarea>
                  <small v-if="index === 0" id="test-output-hint" class="muted"
                    >填写完整输出，例如
                    3。空格和换行参与判题，末尾需要换行时请按一次回车。</small
                  >
                </div>
              </div>
              <button
                v-if="tests.length > 1"
                class="text-button remove-test"
                type="button"
                @click="tests.splice(index, 1)"
              >
                删除测试点 {{ index + 1 }}
              </button>
            </fieldset>
            <button
              class="text-button add-control"
              type="button"
              @click="addTest"
            >
              ＋ 增加测试点
            </button>
          </div>
        </section>
      </fieldset>

      <div class="editor-actions task-actions">
        <p v-if="formError" class="error-text" role="alert">{{ formError }}</p>
        <RouterLink v-if="!saving" class="text-button" :to="{ name: 'admin' }"
          >取消</RouterLink
        >
        <button
          class="primary-button"
          type="submit"
          :disabled="saving || readingImage"
        >
          {{ saving ? '正在保存…' : '保存题目' }}
        </button>
      </div>
    </form>
  </main>
</template>

<style scoped>
.task-workspace,
.test-case {
  min-width: 0;
  margin: 0;
}
.task-workspace {
  padding: 0;
  border: 0;
}
.panel-bar,
.hint,
.image-fields p,
.task-actions p {
  margin: 0;
}
.task-fields {
  display: grid;
  gap: 16px;
}
.section-controls,
.inline-actions {
  display: flex;
  align-items: baseline;
  gap: 8px;
}
.section-controls {
  justify-content: space-between;
  flex-wrap: wrap;
}
.image-button {
  border: 1px solid var(--line);
  border-radius: 6px;
  padding: 3px 8px;
  background: #fff;
  color: inherit;
  font-size: 13px;
  white-space: nowrap;
}
.image-button:hover {
  background: var(--surface);
}
.inline-actions [aria-pressed='true'] {
  font-weight: 600;
  text-decoration: underline;
  text-underline-offset: 4px;
}
.task-fields input,
.task-fields textarea {
  width: 100%;
  padding: 9px 10px;
  border: 1px solid #ccc;
  border-radius: 6px;
  font: inherit;
}
.task-fields textarea {
  resize: vertical;
}
.preview-area,
.image-fields,
.test-case {
  border: 1px solid var(--line);
  border-radius: 8px;
  padding: 12px;
}
.preview-area {
  min-height: 180px;
}
.preview-area > * {
  margin: 0;
}
.test-fields {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  align-items: start;
  gap: 12px;
}
.test-fields textarea {
  font-family: ui-monospace, Consolas, monospace;
}
.hint,
.test-fields small {
  font-size: 13px;
  line-height: 1.5;
}
.add-control {
  justify-self: start;
}
.remove-test {
  margin-top: 8px;
}
.task-actions {
  margin-top: 16px;
}
.task-actions p {
  margin-inline-end: auto;
}
@media (max-width: 900px) {
  .task-workspace {
    grid-template-columns: 1fr;
  }
}
@media (max-width: 480px) {
  .test-fields {
    grid-template-columns: 1fr;
  }
}
</style>
