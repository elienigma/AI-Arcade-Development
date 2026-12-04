<script setup lang="ts">
const { player, api } = useArcade()
const theme = useState('theme', () => 'dark')
onMounted(() => { theme.value = localStorage.getItem('arcade-theme') === 'light' ? 'light' : 'dark' })
watch(theme, value => { if (import.meta.client) localStorage.setItem('arcade-theme', value) })
const signOutError = ref('')
async function signOut() {
  try {
    await api('auth/logout', {})
    player.value = null
    await navigateTo('/login')
  } catch (error) { signOutError.value = (error as Error).message }
}
</script>

<template>
  <div class="app-shell" :data-theme="theme">
    <header class="topbar">
      <NuxtLink to="/" class="brand"><span class="brand-mark">A</span> AI Arcade</NuxtLink>
      <div class="header-actions">
        <button class="quiet" @click="theme = theme === 'dark' ? 'light' : 'dark'">{{ theme === 'dark' ? 'Light mode' : 'Dark mode' }}</button>
        <NuxtLink v-if="player" to="/account">{{ player.username }}</NuxtLink>
        <button v-if="player" class="quiet" @click="signOut">Sign out</button>
      </div>
    </header>
    <p v-if="signOutError" class="error" role="alert">{{ signOutError }}</p>
    <NuxtPage />
  </div>
</template>
