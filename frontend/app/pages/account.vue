<script setup lang="ts">
definePageMeta({ middleware: 'account' })
const { player, api } = useArcade()
const action = ref('username'), value = ref(''), password = ref(''), notice = ref('')
async function apply() {
  if (action.value === 'delete' && !window.confirm('Delete your account and scores?')) return
  try {
    await api('account/' + action.value, { current_password: password.value, [action.value]: value.value })
    password.value = ''
    if (action.value === 'username') { player.value = await api('me'); notice.value = 'Username saved.' }
    else { player.value = null; await navigateTo('/login') }
  } catch (error) { notice.value = (error as Error).message }
}
async function logoutAll() {
  try { await api('auth/logout-all', {}); player.value = null; await navigateTo('/login') }
  catch (error) { notice.value = (error as Error).message }
}
</script>
<template><main class="page narrow"><h1>Account</h1><p>Game ID <code>{{ player?.game_id }}</code></p>
<form class="panel" @submit.prevent="apply"><label>Action<select v-model="action"><option value="username">Change username</option><option value="password">Change password</option><option value="delete">Delete account</option></select></label>
  <label v-if="action !== 'delete'">New {{ action }}<input v-model="value" :type="action === 'password' ? 'password' : 'text'" required></label>
  <label>Current password<input v-model="password" type="password" required></label><button class="primary">Confirm</button>
</form><p role="status">{{ notice }}</p><button class="quiet" @click="logoutAll">Sign out everywhere</button></main></template>
