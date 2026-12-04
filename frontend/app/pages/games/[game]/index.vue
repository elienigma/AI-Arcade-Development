<script setup lang="ts">
definePageMeta({ middleware: 'account', key: route => String(route.params.game) })
const key = String(useRoute().params.game) as GameKey
const game = arcadeGames[key]
if (!game) throw createError({ statusCode: 404, statusMessage: 'Game not found' })
const { api, player } = useArcade()
const path = 'games/' + key + '/games'
const state = ref<any>()
const board = ref<any>()
const notice = ref('')
const busy = ref(false)
const suspect = ref('mara'), question = ref(''), clueQuery = ref('')
const weapon = ref(''), pantry = ref('rice, tomato, onion, potato, carrot'), allergies = ref<string[]>([])
const topic = ref('science'), seconds = ref(0)
const cameraX = ref(0), cameraY = ref(0)
const revealed = ref('')
let clock: ReturnType<typeof setInterval>
let pollTimer: ReturnType<typeof setTimeout>
let mounted = true

function update(view: any) {
  state.value = view
  if (view.id) localStorage.setItem('arcade-' + player.value?.game_id + '-' + key, view.id)
  if (key === 'kitchen' && view.status === 'running') {
    clearTimeout(pollTimer)
    pollTimer = setTimeout(async () => {
      if (!mounted) return
      try { update(await api(path + '/' + view.id)) } catch (error) { notice.value = (error as Error).message }
    }, 850)
  }
  if (['won', 'lost', 'finished', 'served'].includes(view.status)) loadBoard().catch(() => {})
}
async function loadBoard() { board.value = await api('leaderboard/' + key) }
async function start() {
  if (busy.value) return
  busy.value = true; notice.value = ''; revealed.value = ''
  try { update(await api(path, key === 'quiz' ? { topic: topic.value } : {})) }
  catch (error) { notice.value = (error as Error).message }
  finally { busy.value = false }
}
async function interrogate(body: object) {
  const response = await fetch('/api/' + path + '/' + state.value.id + '/ask', {
    method: 'POST', headers: { 'Content-Type': 'application/json', 'Accept': 'application/x-ndjson' },
    body: JSON.stringify(body),
  })
  if (response.status === 401) {
    await api('auth/refresh', {}, false)
    throw new Error('Session renewed. Send your question again.')
  }
  if (!response.ok || !response.body) {
    const wait = response.headers.get('Retry-After')
    throw new Error(wait ? `Try again in ${wait} seconds.` : 'The interrogation could not start.')
  }
  const reader = response.body.pipeThrough(new TextDecoderStream()).getReader()
  let buffer = ''
  let finished = false
  try {
    while (true) {
      const { value, done } = await reader.read()
      if (done) break
      buffer += value
      const lines = buffer.split('\n')
      buffer = lines.pop() || ''
      for (const line of lines) {
        const packet = JSON.parse(line)
        if (packet.error) throw new Error(packet.error)
        if (packet.delta) revealed.value += packet.delta
        if (packet.state) { update(packet.state); finished = true }
      }
    }
  } finally { reader.releaseLock() }
  if (!finished) throw new Error('The interrogation was interrupted. Refresh to check your case.')
  question.value = ''
}
async function action(name: string, body: object = {}) {
  if (!state.value || busy.value) return
  busy.value = true; notice.value = ''; revealed.value = ''
  try {
    if (key === 'mystery' && name === 'ask') await interrogate(body)
    else update(await api(path + '/' + state.value.id + '/' + name, body))
  } catch (error) { notice.value = (error as Error).message }
  finally { busy.value = false }
}

function look(event: PointerEvent) {
  const bounds = (event.currentTarget as HTMLElement).getBoundingClientRect()
  cameraX.value = (event.clientX - bounds.left) / bounds.width - .5
  cameraY.value = (event.clientY - bounds.top) / bounds.height - .5
}
function keyLook(event: KeyboardEvent) {
  if (event.key === 'ArrowLeft') cameraX.value = Math.max(-.6, cameraX.value - .12)
  if (event.key === 'ArrowRight') cameraX.value = Math.min(.6, cameraX.value + .12)
  if (event.key === 'ArrowUp') cameraY.value = Math.max(-.6, cameraY.value - .12)
  if (event.key === 'ArrowDown') cameraY.value = Math.min(.6, cameraY.value + .12)
}
onMounted(async () => {
  clock = setInterval(() => { seconds.value = Math.max(0, Math.ceil((Number(state.value?.deadline || 0)*1000-Date.now())/1000)) }, 200)
  const id = localStorage.getItem('arcade-' + player.value?.game_id + '-' + key)
  if (id) try { update(await api(path + '/' + id)) } catch {}
  await loadBoard().catch(() => {})
})
onBeforeUnmount(() => { mounted = false; clearInterval(clock); clearTimeout(pollTimer) })
</script>

<template>
<main class="page game-page" :class="key">
  <NuxtLink to="/">← Back to games</NuxtLink>
  <header class="game-header"><div><p class="game-caption">{{ game.subtitle }}</p><h1>{{ game.title }}</h1></div>
    <div class="inline"><label v-if="key === 'quiz' && !state" class="mini">Topic<select v-model="topic"><option>science</option><option>history</option><option>technology</option></select></label>
    <button class="primary" :disabled="busy || state?.status === 'running'" @click="start">{{ state ? 'New game' : 'Start game' }}</button></div>
  </header>
  <p v-if="notice" class="error" role="alert">{{ notice }}</p>
  <p v-if="busy" aria-live="polite" class="muted">Waiting for the game service…</p>

  <div class="game-layout">
    <div class="game-content">
      <template v-if="key === 'mystery'">
        <section class="mansion-view" :class="state?.room || 'foyer'" tabindex="0" aria-label="First-person mansion view. Move the pointer or use arrow keys to look around"
          @pointermove="look" @keydown.prevent.up="keyLook" @keydown.prevent.down="keyLook" @keydown.prevent.left="keyLook" @keydown.prevent.right="keyLook">
          <div class="room-scene" :style="{ '--cam-x': cameraX, '--cam-y': cameraY }">
            <div class="ceiling"/><div class="wall left-wall"/><div class="wall right-wall"/><div class="floor"/>
            <div class="back-wall"><div class="arch"><div class="glass"/></div><div class="lamp"/><div class="desk"/></div>
          </div>
          <div class="view-hud"><span>{{ state?.rooms?.[state?.room]?.name || 'Blackthorn Hall' }}</span><span v-if="state">{{ state.questions_left }} interrogations left</span></div>
          <span class="crosshair" aria-hidden="true">+</span>
        </section>
        <template v-if="state">
          <p>{{ state.rooms[state.room].detail }}</p>
          <div v-if="state.status === 'playing'" class="panel">
            <template v-if="state.pending"><h2>Confirm your accusation?</h2><div class="inline"><button class="primary" :disabled="busy" @click="action('confirm', { confirm: true })">Confirm</button><button :disabled="busy" @click="action('confirm', { confirm: false })">Withdraw</button></div></template>
            <template v-else>
              <div class="inline"><button v-for="(room, id) in state.rooms" :key="id" :disabled="busy || id === state.room" @click="action('walk', { room: id })">{{ room.name }}</button><button class="primary" :disabled="busy" @click="action('search')">Search room</button></div>
              <label>Suspect<select v-model="suspect"><option v-for="(name, id) in state.suspects" :key="id" :value="id">{{ name }}</option></select></label>
              <form class="inline stretch" @submit.prevent="action('ask', { suspect, question })"><input v-model="question" aria-label="Question for suspect" placeholder="Ask a suspect…" maxlength="280" required><button :disabled="busy || !state.questions_left">Interrogate</button></form>
              <form class="inline stretch" @submit.prevent="action('consult', { query: clueQuery })"><input v-model="clueQuery" aria-label="Case files query" placeholder="Search the case files…" maxlength="120" required><button :disabled="busy">Consult files</button></form>
              <details><summary>Accuse</summary><p>Selected suspect: {{ state.suspects[suspect] }}</p><label>Object<select v-model="weapon"><option disabled value="">Choose the weapon</option><option v-for="item in state.weapons" :key="item">{{ item }}</option></select></label><button :disabled="busy || !weapon" @click="action('accuse', { suspect, weapon })">Review accusation</button></details>
            </template>
          </div>
          <div class="panel"><h2>{{ state.status === 'won' ? 'Case solved' : state.status === 'lost' ? 'Case closed' : 'Case notebook' }}</h2><p>{{ state.intro }}</p><h3>Clues</h3><ul><li v-for="clue in state.clues" :key="clue">{{ clue }}</li></ul>
            <p v-if="busy && revealed" class="muted" role="status">{{ revealed }}</p><h3>History</h3><p v-for="(entry, index) in state.history" :key="index">{{ entry }}</p>
          </div>
        </template>
      </template>

      <template v-else-if="key === 'kitchen'">
        <div class="stage kitchen-stage"><span aria-hidden="true">♨</span><h2>The Night Pantry</h2><p>Pantry → chef → nutrition review → judging</p></div>
        <form v-if="state?.status === 'ready'" class="panel" @submit.prevent="action('cook', { ingredients: pantry.split(',').map(x => x.trim()).filter(Boolean), allergies })">
          <label>Leftovers, separated by commas<input v-model="pantry" required maxlength="540"></label>
          <fieldset><legend>Exclude allergens</legend><div class="check-grid"><label v-for="allergen in ['peanut','dairy','egg','wheat','soy','tree nut','shellfish','fish','sesame']" :key="allergen"><input v-model="allergies" type="checkbox" :value="allergen"> {{ allergen }}</label></div></fieldset>
          <button class="primary" :disabled="busy">Send to the kitchen</button>
        </form>
        <div v-if="state && state.status !== 'ready'" class="panel" role="status"><h2>{{ state.status === 'running' ? state.stage : state.recipe?.title || state.status }}</h2><p>{{ state.message }}</p><template v-if="state.recipe"><ul><li v-for="item in state.recipe.ingredients" :key="item">{{ item }}</li></ul><ol><li v-for="step in state.recipe.steps" :key="step">{{ step }}</li></ol><p>{{ state.nutrition }}</p></template></div>
      </template>

      <template v-else>
        <div class="stage quiz-stage"><span aria-hidden="true">◈</span><h2>The Lockbox Protocol</h2><p>Five rounds. Three rivals. Beat the clock.</p></div>
        <section v-if="state" class="panel quiz-console">
          <div class="inline"><strong>Round {{ state.number }} / 5</strong><strong v-if="state.status === 'playing'" class="countdown">{{ seconds }}s</strong></div>
          <template v-if="state.status === 'playing'"><h2>{{ state.question }}</h2><div class="options"><button v-for="(option, index) in state.options" :key="index" :disabled="busy" @click="action('answer', { round: state.number, pick: index })"><span>{{ 'ABCD'[index] }}</span> {{ option }}</button></div><p v-if="seconds === 0">Time expired. Select an option to advance without a point.</p></template>
          <h2 v-else>Final scores</h2><dl class="score-strip"><template v-for="(score, name) in state.scores" :key="name"><div><dt>{{ name }}</dt><dd>{{ score }}</dd></div></template></dl>
        </section>
      </template>
    </div>
    <aside class="panel leaderboard"><h2>Leaderboard</h2><p v-if="!board?.top?.length" class="muted">No ranked games yet.</p><ol><li v-for="row in board?.top || []" :key="row.game_id"><span>{{ row.username }}</span><strong>{{ row.points }}</strong></li></ol><p v-if="board?.mine">Your rank: {{ board.mine.rank }}</p><NuxtLink :to="'/games/' + key + '/leaderboard'">Full board →</NuxtLink></aside>
  </div>
</main>
</template>
