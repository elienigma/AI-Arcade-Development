<script setup lang="ts">
const { api } = useArcade()
const token = ref(''), password = ref(''), notice = ref('')
const busy = ref(false)
async function submit() {
  if (busy.value) return
  busy.value = true
  notice.value = ''
  try { await api('auth/reset', { token: token.value, password: password.value }); await navigateTo('/login') }
  catch (error) { notice.value = (error as Error).message }
  finally { busy.value = false }
}
</script>
<template>
  <main class="login-grid">
    <ArcadeMarquee />
    <section class="auth-card">
      <h1>Reset password</h1>
      <p class="muted">Enter the one-time code from your reset email and choose a new password.</p>
      <form @submit.prevent="submit">
        <label>One-time code<input v-model="token" autocomplete="one-time-code" required></label>
        <label>New password<input v-model="password" type="password" autocomplete="new-password" minlength="10" maxlength="256" required></label>
        <button class="primary" :disabled="busy">{{ busy ? 'Updating…' : 'Set new password' }}</button>
        <p v-if="notice" class="auth-status" role="status">{{ notice }}</p>
      </form>
      <NuxtLink to="/login">← Back to sign in</NuxtLink>
    </section>
  </main>
</template>
