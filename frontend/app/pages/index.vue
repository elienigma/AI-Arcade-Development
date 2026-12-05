<script setup lang="ts">
definePageMeta({ middleware: 'account' })
const { player } = useArcade()
</script>

<template>
  <main class="page lobby">
    <h1>Choose your game<span>.</span></h1>
    <p class="muted">Welcome{{ player ? ', ' + player.username : '' }}.</p>
    <div class="game-grid">
      <article v-for="(game, key) in arcadeGames" :key="key" class="game-card" :class="key">
        <div class="card-art" aria-hidden="true"><i></i><span>{{ game.icon }}</span></div>
        <div class="card-body">
          <p class="eyebrow">{{ game.subtitle }}</p>
          <h2>{{ game.title }}</h2><p>{{ game.details }}</p>
          <div class="inline"><NuxtLink :to="'/games/' + key" class="primary" :aria-label="'Play ' + game.title">Play →</NuxtLink><NuxtLink :to="'/games/' + key + '/leaderboard'" :aria-label="game.title + ' leaderboard'">Leaderboard</NuxtLink></div>
        </div>
      </article>
    </div>
  </main>
</template>
