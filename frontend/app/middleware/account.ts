export default defineNuxtRouteMiddleware(async () => {
  const { player, loadPlayer } = useArcade()
  if (!player.value && !await loadPlayer()) return navigateTo('/login')
})
