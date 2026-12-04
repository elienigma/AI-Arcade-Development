<script setup lang="ts">
const { api } = useArcade()
const key = ref(''), model = ref('gpt-4o-mini'), email = ref(''), appPassword = ref('')
const ticket = ref(''), notice = ref(''), busy = ref(false)
watch([key, model], () => { ticket.value = '' })
async function test() {
  busy.value = true
  try {
    const used = { key: key.value, model: model.value }
    const result = await api('setup/test', used)
    if (key.value === used.key && model.value === used.model) ticket.value = result.ticket
    notice.value = 'Key verified.'
  } catch (error) { notice.value = (error as Error).message }
  finally { busy.value = false }
}
async function save(skip: boolean) {
  busy.value = true
  try {
    await api('setup/save', { ticket: ticket.value, email: skip ? '' : email.value,
      app_password: skip ? '' : appPassword.value })
    key.value = ''; appPassword.value = ''
    await navigateTo('/login')
  } catch (error) { ticket.value = ''; notice.value = (error as Error).message }
  finally { busy.value = false }
}
</script>
<template><main class="page narrow"><h1>Set up AI Arcade</h1><form class="panel" @submit.prevent="save(false)">
  <label>OpenAI API key<input v-model="key" type="password" maxlength="512" autocomplete="off"></label>
  <a href="https://platform.openai.com/api-keys" target="_blank" rel="noopener noreferrer">Where do I get a key?</a>
  <details><summary>Advanced model settings</summary><label>Model<input v-model="model" required></label></details>
  <button type="button" :disabled="busy || !key" @click="test">Test key</button>
  <details><summary>Optional Gmail password recovery</summary><p>Use a Gmail app password. If you skip email, a forgotten Arcade password cannot be recovered.</p>
    <label>Gmail sender address<input v-model="email" type="email"></label>
    <label>Gmail app password<input v-model="appPassword" type="password" autocomplete="off"></label>
  </details><p role="status">{{ notice }}</p>
  <div class="inline"><button class="primary" :disabled="busy || !ticket">Save and play</button><button type="button" :disabled="busy || !ticket" @click="save(true)">Skip email</button></div>
</form></main></template>
