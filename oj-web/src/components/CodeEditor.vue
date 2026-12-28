<script setup lang="ts">
import { editor } from 'monaco-editor/esm/vs/editor/editor.api'
import type { Environment } from 'monaco-editor'
import 'monaco-editor/esm/vs/basic-languages/cpp/cpp.contribution'
import EditorWorker from 'monaco-editor/esm/vs/editor/editor.worker?worker'
import { onMounted, onUnmounted, ref, watch } from 'vue'

const code = defineModel<string>({ required: true })
const host = ref<HTMLElement>()
let instance: editor.IStandaloneCodeEditor | undefined

const monacoGlobal = globalThis as typeof globalThis & {
  MonacoEnvironment?: Environment
}
monacoGlobal.MonacoEnvironment = { getWorker: () => new EditorWorker() }

onMounted(() => {
  if (!host.value) return
  instance = editor.create(host.value, {
    value: code.value,
    language: 'cpp',
    ariaLabel: 'C++17 代码编辑器',
    automaticLayout: true,
    minimap: { enabled: false },
    fontSize: 14,
    tabSize: 4,
    editContext: false,
    scrollBeyondLastLine: false,
    padding: { top: 12 },
  })
  instance.onDidChangeModelContent(() => {
    if (instance) code.value = instance.getValue()
  })
})

watch(code, (value) => {
  if (instance && instance.getValue() !== value) instance.setValue(value)
})

onUnmounted(() => {
  const model = instance?.getModel()
  instance?.dispose()
  model?.dispose()
})
</script>

<template>
  <div ref="host" class="monaco-host" />
</template>
