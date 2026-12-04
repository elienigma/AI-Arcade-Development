<script setup lang="ts">
definePageMeta({ middleware: 'account' })
const key = String(useRoute().params.game) as GameKey
const game = arcadeGames[key]
if (!game) throw createError({ statusCode: 404 })
const { api } = useArcade()
const result = ref<any>(), notice = ref('')
onMounted(async () => { try { result.value = await api('leaderboard/' + key) } catch (error) { notice.value = (error as Error).message } })
</script>
<template><main class="page narrow"><NuxtLink :to="'/games/' + key">← Back to game</NuxtLink><h1>{{ game.title }} leaderboard</h1><p role="status">{{ notice }}</p>
<div class="panel"><p v-if="!result?.top?.length">No ranked games yet.</p><ol class="rank-list"><li v-for="row in result?.top || []" :key="row.game_id"><strong>{{ row.username }}</strong><small>{{ row.game_id }}</small><span>{{ row.points }}</span></li></ol><p v-if="result?.mine">Your rank: {{ result.mine.rank }}</p></div>
</main></template>
