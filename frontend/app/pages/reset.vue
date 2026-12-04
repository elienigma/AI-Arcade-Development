<script setup lang="ts">
const { api } = useArcade()
const token = ref(''), password = ref(''), notice = ref('')
async function submit() {
  try { await api('auth/reset', { token: token.value, password: password.value }); await navigateTo('/login') }
  catch (error) { notice.value = (error as Error).message }
}
</script>
<template><main class="page narrow"><h1>Reset password</h1><form class="panel" @submit.prevent="submit">
  <label>One-time code<input v-model="token" required></label>
  <label>New password<input v-model="password" type="password" minlength="10" maxlength="256" required></label>
  <button class="primary">Set new password</button><p role="status">{{ notice }}</p>
</form><NuxtLink to="/login">Back to sign in</NuxtLink></main></template>
