<script setup lang="ts">
const { api, player } = useArcade()
const mode = ref('login')
const email = ref('')
const username = ref('')
const password = ref('')
const again = ref('')
const message = ref('')
const busy = ref(false)
const showPassword = ref(false)
onMounted(async () => {
  try { if ((await api('setup/status')).required) await navigateTo('/setup') } catch {}
})
const eligible = computed(() => password.value.length >= 10 && password.value.length <= 256
  && ![email.value.toLowerCase(), username.value.toLowerCase(), 'password123', '1234567890', 'qwertyuiop', 'letmein123'].includes(password.value.toLowerCase()))
function change(next: string) { mode.value = next; message.value = ''; password.value = ''; again.value = ''; showPassword.value = false }

async function submit() {
  busy.value = true
  message.value = ''
  try {
    if (mode.value === 'forgot') {
      const result = await api('auth/forgot', { email: email.value })
      message.value = result.enabled ? result.message : 'Password reset is off. Configure email to enable it.'
    } else {
      if (mode.value === 'register') await api('auth/register', { email: email.value, username: username.value, password: password.value, password_again: again.value })
      player.value = await api('auth/login', { email: email.value, password: password.value })
      await navigateTo('/')
    }
  } catch (error) { message.value = (error as Error).message }
  finally { busy.value = false }
}
</script>

<template>
  <main class="login-grid">
    <ArcadeMarquee />
    <section class="auth-card">
      <h1>{{ mode === 'register' ? 'Create account' : mode === 'forgot' ? 'Reset access' : 'Sign in' }}</h1>
      <p class="muted">{{ mode === 'register' ? 'Pick the name that will appear on the leaderboards.' : mode === 'forgot' ? 'Enter your email to request a one-time reset code.' : 'Sign in to play and save your scores.' }}</p>
      <form @submit.prevent="submit">
        <label>Email<input v-model="email" type="email" maxlength="254" autocomplete="email" required></label>
        <label v-if="mode === 'register'">Username<input v-model="username" pattern="[A-Za-z0-9_]{3,20}" title="3 to 20 letters, numbers or underscores" autocomplete="username" required></label>
        <p v-if="mode === 'register'" class="muted">{{ eligible ? '✓ Password meets the rules.' : 'Use 10–256 characters. Avoid common passwords, your username and email.' }}</p>
        <div v-if="mode !== 'forgot'" class="password-field">
          <label>Password<input v-model="password" :type="showPassword ? 'text' : 'password'" maxlength="256" required :autocomplete="mode === 'register' ? 'new-password' : 'current-password'"></label>
          <button type="button" class="quiet" @click="showPassword = !showPassword">{{ showPassword ? 'Hide' : 'Show' }}</button>
        </div>
        <label v-if="mode === 'register'">Repeat password<input v-model="again" type="password" maxlength="256" autocomplete="new-password" required></label>
        <button class="primary" :disabled="busy || (mode === 'register' && (!eligible || password !== again))">{{ busy ? 'Working…' : mode === 'register' ? 'Create and sign in' : mode === 'forgot' ? 'Request reset' : 'Enter the arcade' }}</button>
      </form>
      <p v-if="message" class="auth-status" role="status">{{ message }}</p>
      <NuxtLink v-if="mode === 'forgot'" to="/reset">I already have a reset code →</NuxtLink>
      <div class="inline">
        <button class="quiet" @click="change(mode === 'login' ? 'register' : 'login')">{{ mode === 'login' ? 'Create account' : 'Back to sign in' }}</button>
        <button v-if="mode === 'login'" class="quiet" @click="change('forgot')">Forgot password</button>
      </div>
    </section>
  </main>
</template>
