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
const restoring = ref(true)
const suspect = ref('mara'), question = ref(''), clueQuery = ref('')
const weapon = ref(''), pantry = ref('rice, tomato, onion, potato, carrot'), allergies = ref<string[]>([])
const topic = ref('science'), seconds = ref(0)
const briefing = ref<HTMLDialogElement>()
const showBriefing = ref(true)
const pantryItems = computed(() => pantry.value.split(',').map(item => item.trim()).filter(Boolean))
const pantryShelf = ['mushroom', 'cabbage', 'chickpea', 'ginger']
const arenaStations = computed(() => {
  if (key === 'mystery' && state.value?.status === 'playing' && !state.value.pending) {
    const doors = Object.entries(state.value.rooms)
      .filter(([id]) => id !== state.value.room)
      .map(([id, room], index) => ({ id: 'room/' + id, label: (room as { name: string }).name, x: (index - 1) * 4, z: -4 }))
    return [...doors, { id: 'search', label: 'Search room', x: 0, z: 0 },
      { id: 'interview', label: 'Question a suspect', x: 4, z: 1 }]
  }
  if (key === 'kitchen' && state.value?.status === 'ready') return [
    { id: 'pantry', label: 'Open pantry', x: -3, z: 0 },
    { id: 'allergies', label: 'Review allergens', x: 3, z: 0 },
    { id: 'cook', label: 'Review and send order', x: 0, z: -4 },
    ...pantryShelf.map((item, index) => ({
      id: 'ingredient/' + item, label: (pantryItems.value.includes(item) ? 'Remove ' : 'Pick up ') + item,
      x: [-6, -3, 3, 6][index]!, z: -4,
    })),
  ]
  if (key === 'quiz' && state.value?.status === 'playing') return state.value.options.map((option: string, index: number) => ({
    id: String(index), label: `Answer ${'ABCD'[index]} · ${option}`, x: (index - 1.5) * 3.2, z: 0,
  }))
  return []
})
const briefingNote = {
  mystery: 'Search the rooms, question suspects and consult your case files. Select a suspect and an object when you are ready to review your accusation.',
  kitchen: 'Pick up ingredients from the shelves or type your own leftovers in the pantry. Review allergens at the prep station, then send your order and follow it through judging.',
  quiz: 'Choose a topic before starting. Answer five timed questions by using the lettered stations or the answer buttons. Your score competes with three rivals.',
}

function openBriefing() {
  showBriefing.value = true
  briefing.value?.showModal()
}
function focusControl(id: string) {
  document.getElementById(id)?.focus()
}
function activateStation(id: string) {
  if (busy.value || showBriefing.value) return
  if (key === 'quiz') return action('answer', { round: state.value.number, pick: Number(id) })
  if (id.startsWith('room/')) return action('walk', { room: id.slice(5) })
  if (id === 'search') return action('search')
  if (id.startsWith('ingredient/')) {
    notice.value = ''
    const item = id.slice(11)
    const items = pantryItems.value
    if (items.includes(item)) pantry.value = items.filter(value => value !== item).join(', ')
    else if (items.length < 12) pantry.value = [...items, item].join(', ')
    else notice.value = 'The pantry holds 12 ingredients. Remove one before adding more.'
    return
  }
  focusControl(id)
}
const revealed = ref('')
let clock: ReturnType<typeof setInterval>
let pollTimer: ReturnType<typeof setTimeout>
let mounted = true

function pollKitchen(id: string, delay = 3000) {
  clearTimeout(pollTimer)
  pollTimer = setTimeout(async () => {
    if (!mounted || state.value?.id !== id) return
    try {
      const view = await api(path + '/' + id)
      if (!mounted || state.value?.id !== id) return
      notice.value = ''
      update(view)
    } catch (error) {
      if (!mounted || state.value?.id !== id) return
      notice.value = (error as Error).message
      if (player.value) pollKitchen(id, 10000)
    }
  }, delay)
}

function update(view: any) {
  state.value = view
  if (view.id) localStorage.setItem('arcade-' + player.value?.game_id + '-' + key, view.id)
  if (key === 'kitchen' && view.status === 'running') pollKitchen(view.id)
  if (['won', 'lost', 'finished', 'served'].includes(view.status)) loadBoard().catch(() => {})
}
async function loadBoard() { board.value = await api('leaderboard/' + key) }
async function start() {
  if (busy.value || restoring.value || showBriefing.value) return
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

onMounted(async () => {
  openBriefing()
  clock = setInterval(() => { seconds.value = Math.max(0, Math.ceil((Number(state.value?.deadline || 0)*1000-Date.now())/1000)) }, 200)
  const id = localStorage.getItem('arcade-' + player.value?.game_id + '-' + key)
  if (id) try { update(await api(path + '/' + id)) } catch {}
  restoring.value = false
  await loadBoard().catch(() => {})
})
onBeforeUnmount(() => { mounted = false; clearInterval(clock); clearTimeout(pollTimer) })
</script>

<template>
<main class="page game-page" :class="key">
  <NuxtLink to="/">← Back to games</NuxtLink>
  <header class="game-header"><div><p class="game-caption">{{ game.subtitle }}</p><h1>{{ game.title }}</h1></div>
    <div class="inline"><button @click="openBriefing">How to play</button><label v-if="key === 'quiz' && (!state || state.status !== 'playing')" class="mini">Topic<select v-model="topic"><option>science</option><option>history</option><option>technology</option></select></label>
    <button class="primary" :disabled="showBriefing || restoring || busy || state?.status === 'running'" @click="start">{{ state ? 'New game' : 'Start game' }}</button></div>
  </header>
  <p v-if="notice" class="error" role="alert">{{ notice }}</p>
  <p v-if="busy" aria-live="polite" class="muted">Waiting for the game service…</p>

  <dialog ref="briefing" class="briefing" aria-labelledby="briefing-title" @close="showBriefing = false">
    <form method="dialog">
      <p class="eyebrow">{{ game.title }}</p>
      <h2 id="briefing-title">How to play</h2>
      <p>{{ briefingNote[key] }}</p>
      <p class="muted">Focus the arena and move with WASD or the arrow keys. Approach a station and press E or select its prompt. On touch screens, hold the movement buttons. You can also use the controls below the arena.</p>
      <button class="primary" autofocus>Enter arena</button>
    </form>
  </dialog>
  <div class="game-layout">
    <div class="game-content">
      <div v-if="key === 'quiz' && state?.status === 'playing'" class="panel quiz-question">
        <h2>{{ state.question }}</h2>
      </div>
      <ClientOnly>
        <ArenaWorld :game="key" :zone="state?.room || key" :stations="arenaStations"
          :disabled="showBriefing || busy" @activate="activateStation">
          <strong>{{ key === 'mystery' ? state?.rooms?.[state.room]?.name || 'Blackthorn Hall' : game.subtitle }}</strong>
          <span v-if="key === 'mystery' && state">{{ state.questions_left }} questions left</span>
          <span v-else-if="key === 'quiz' && state?.status === 'playing'">Round {{ state.number }} / 5 · {{ seconds }}s</span>
          <span v-else-if="key === 'kitchen' && state?.stage">{{ state.stage }}</span>
        </ArenaWorld>
        <template #fallback><div class="arena-loading" role="status">Loading arena…</div></template>
      </ClientOnly>
      <template v-if="key === 'mystery'">
        <template v-if="state">
          <p>{{ state.rooms[state.room].detail }}</p>
          <div v-if="state.status === 'playing'" class="panel">
            <template v-if="state.pending"><h2>Confirm your accusation?</h2><div class="inline"><button class="primary" :disabled="busy" @click="action('confirm', { confirm: true })">Confirm</button><button :disabled="busy" @click="action('confirm', { confirm: false })">Withdraw</button></div></template>
            <template v-else>
              <div class="inline"><button v-for="(room, id) in state.rooms" :key="id" :disabled="busy || id === state.room" @click="action('walk', { room: id })">{{ room.name }}</button><button class="primary" :disabled="busy" @click="action('search')">Search room</button></div>
              <label>Suspect<select v-model="suspect"><option v-for="(name, id) in state.suspects" :key="id" :value="id">{{ name }}</option></select></label>
              <form class="inline stretch" @submit.prevent="action('ask', { suspect, question })"><input id="interview" v-model="question" aria-label="Question for suspect" placeholder="Ask a suspect…" maxlength="280" required><button :disabled="busy || !state.questions_left">Interrogate</button></form>
              <form class="inline stretch" @submit.prevent="action('consult', { query: clueQuery })"><input v-model="clueQuery" aria-label="Case files query" placeholder="Search the case files…" maxlength="120" required><button :disabled="busy">Consult files</button></form>
              <details><summary>Accuse</summary><p>Selected suspect: {{ state.suspects[suspect] }}</p><label>Object<select v-model="weapon"><option disabled value="">Choose the weapon</option><option v-for="item in state.weapons" :key="item">{{ item }}</option></select></label><button :disabled="busy || !weapon" @click="action('accuse', { suspect, weapon })">Review accusation</button></details>
            </template>
          </div>
          <details class="panel notebook" :open="state.status !== 'playing' || Boolean(revealed)"><summary>{{ state.status === 'won' ? 'Case solved' : state.status === 'lost' ? 'Case closed' : 'Case notebook' }}</summary><p>{{ state.intro }}</p><h3>Clues</h3><ul><li v-for="clue in state.clues" :key="clue">{{ clue }}</li></ul>
            <p v-if="busy && revealed" class="muted" role="status">{{ revealed }}</p><h3>History</h3><p v-for="(entry, index) in state.history" :key="index">{{ entry }}</p>
          </details>
        </template>
      </template>

      <template v-else-if="key === 'kitchen'">
        <form v-if="state?.status === 'ready'" class="panel" @submit.prevent="action('cook', { ingredients: pantryItems, allergies })">
          <label>Leftovers, separated by commas<input id="pantry" v-model="pantry" required maxlength="540"></label>
          <fieldset><legend>Exclude allergens</legend><div class="check-grid"><label v-for="(allergen, index) in ['peanut','dairy','egg','wheat','soy','tree nut','shellfish','fish','sesame']" :key="allergen"><input :id="index === 0 ? 'allergies' : undefined" v-model="allergies" type="checkbox" :value="allergen"> {{ allergen }}</label></div></fieldset>
          <button id="cook" class="primary" :disabled="busy">Send to the kitchen</button>
        </form>
        <div v-if="state && state.status !== 'ready'" class="panel" role="status"><h2>{{ state.status === 'running' ? state.stage : state.recipe?.title || state.status }}</h2><p>{{ state.message }}</p><template v-if="state.recipe"><ul><li v-for="item in state.recipe.ingredients" :key="item">{{ item }}</li></ul><ol><li v-for="step in state.recipe.steps" :key="step">{{ step }}</li></ol><p>{{ state.nutrition }}</p></template></div>
      </template>

      <template v-else>
        <section v-if="state" class="panel quiz-console">
          <div class="inline"><strong>Round {{ state.number }} / 5</strong><strong v-if="state.status === 'playing'" class="countdown">{{ seconds }}s</strong></div>
          <template v-if="state.status === 'playing'"><div class="options"><button v-for="(option, index) in state.options" :key="index" :disabled="busy" @click="action('answer', { round: state.number, pick: index })"><span>{{ 'ABCD'[index] }}</span> {{ option }}</button></div><p v-if="seconds === 0">Time expired. Select an option to advance without a point.</p></template>
          <h2 v-else>Final scores</h2><dl class="score-strip"><template v-for="(score, name) in state.scores" :key="name"><div><dt>{{ name }}</dt><dd>{{ score }}</dd></div></template></dl>
        </section>
      </template>
    </div>
    <aside class="panel leaderboard"><h2>Leaderboard</h2><p v-if="!board?.top?.length" class="muted">No ranked games yet.</p><ol><li v-for="row in board?.top || []" :key="row.game_id"><span>{{ row.username }}</span><strong>{{ row.points }}</strong></li></ol><p v-if="board?.mine">Your rank: {{ board.mine.rank }}</p><NuxtLink :to="'/games/' + key + '/leaderboard'">Full board →</NuxtLink></aside>
  </div>
</main>
</template>
