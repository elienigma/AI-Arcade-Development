<script setup lang="ts">
import type { GameKey } from '~/composables/useArcade'
import { isMansionRoom, mansionDoors, mansionSuspects, ROOM_EDGE } from '~/utils/arenaLayout'

type Interaction = 'interview' | 'pantry' | 'inspector' | 'chef' | 'cook' | 'judge' | 'host' | 'rival' | 'findings'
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
const showBriefing = ref(false)
const gameShell = ref<HTMLElement>()
const expanded = ref(false)
const fullscreen = ref(false)
const interaction = ref<HTMLDialogElement>()
const panel = ref<Interaction | ''>('')
const { soundOn, toggleSound, cue } = useGameSound(key)
const pantryItems = computed(() => pantry.value.split(',').map(item => item.trim()).filter(Boolean))
const pantryShelf = ['rice', 'tomato', 'onion', 'potato', 'carrot', 'mushroom', 'cabbage', 'chickpea', 'ginger']
const shelfProps = ['mushroom', 'tomato', 'carrot', 'cabbage']
const rivals = computed(() => Object.keys(state.value?.scores || {}).filter(name => name !== 'player'))
const activeRival = ref('')
const foundClues = ref<string[]>([])
const roomExits = computed(() => mansionDoors(state.value?.room || ''))
const localSuspects = computed(() => {
  const entries = Object.entries(state.value?.suspects || {}) as [string, string][]
  if (!isMansionRoom(state.value?.room || '')) return entries
  return entries.filter(([id]) => mansionSuspects[id]?.room === state.value.room)
})
const kitchenStage = computed(() => {
  if (state.value?.status === 'served') return 'served'
  if (state.value?.status !== 'running') return 'prep'
  const stage = String(state.value.stage || '').toLowerCase()
  if (stage.includes('judg')) return 'judging'
  if (stage.includes('pass')) return 'cooking'
  return 'inspection'
})
const panelTitle = computed(() => panel.value ? ({
  interview: state.value?.suspects?.[suspect.value] || 'Interview a suspect',
  pantry: 'Pantry',
  chef: 'Head chef', cook: 'Cooking station', judge: 'Tasting counter',
  inspector: 'Pantry inspector', host: 'Studio host', rival: activeRival.value,
  findings: 'Search findings',
}[panel.value]) : 'Game interaction')
const arenaStations = computed(() => {
  if (key === 'mystery' && state.value?.status === 'playing' && !state.value.pending) {
    const doors = roomExits.value.map(door => ({
      id: 'room/' + door.id, label: state.value.rooms[door.id]?.name || door.id,
      x: door.x * (ROOM_EDGE - .24), z: door.z * (ROOM_EDGE - .24),
    }))
    const suspects = localSuspects.value.map(([id, name], index) => {
      const spot = mansionSuspects[id]
      return { id: 'suspect/' + id, label: name, x: spot?.x ?? (index - 2) * 2.65, z: spot?.z ?? -1.75 }
    })
    return [...doors, ...suspects, { id: 'search', label: 'Search room', x: 0, z: 2 }]
  }
  if (key === 'kitchen') {
    const staff = [
      { id: 'inspector', label: 'Pantry inspector', x: -4.2, z: .4 },
      { id: 'chef', label: 'Head chef', x: 2.85, z: -3.05 },
      { id: 'cook', label: 'Cooking station', x: 0, z: -4.25 },
      { id: 'judge', label: 'Tasting counter', x: 4.4, z: 3.65 },
    ]
    if (state.value?.status !== 'ready') return staff
    return [...staff,
    { id: 'pantry', label: 'Open pantry', x: -4, z: 2.35 },
    ...shelfProps.map((item, index) => ({
      id: 'ingredient/' + item, label: (pantryItems.value.includes(item) ? 'Remove ' : 'Pick up ') + item,
      x: [-4.7, -2.6, 2.6, 4.7][index]!, z: -6.3,
    })),
    ]
  }
  if (key === 'quiz') {
    const cast = rivals.value.slice(0, 4).map((name, index) => ({
      id: 'rival/' + name, label: name, x: [-6, -3, 3, 6][index]!, z: -4,
    }))
    const answers = state.value?.status === 'playing' ? state.value.options.map((option: string, index: number) => ({
      id: String(index), label: `Answer ${'ABCD'[index]} · ${option}`, x: (index - 1.5) * 3.2, z: 0,
    })) : []
    return [{ id: 'host', label: 'Studio host', x: 0, z: -4 }, ...cast, ...answers]
  }
  return []
})
const briefingNote = {
  mystery: 'Walk through the side doorways to explore Blackthorn Hall. Suspects have their own rooms. Search for clues, talk to suspects, and consult the case files before making your accusation.',
  kitchen: 'Fill your tray and review any allergens, then take it to the cooking station. Follow the chef’s progress and check the tasting counter for the judges’ verdict.',
  quiz: 'Choose a topic before starting. Answer five timed questions by using the lettered stations or the answer buttons. Your score competes with three rivals.',
}

function openBriefing() {
  showBriefing.value = true
  briefing.value?.showModal()
}
async function openInteraction(name: Interaction) {
  panel.value = name
  await nextTick()
  if (!interaction.value?.open) interaction.value?.showModal()
}
function closeInteraction() { interaction.value?.close() }
function updateFullscreen() { fullscreen.value = document.fullscreenElement === gameShell.value }
async function toggleFullscreen() {
  if (expanded.value) { expanded.value = false; return }
  if (fullscreen.value) { await document.exitFullscreen(); return }
  try {
    if (!gameShell.value?.requestFullscreen) { expanded.value = true; return }
    await gameShell.value.requestFullscreen()
  } catch { expanded.value = true }
}
function toggleIngredient(item: string) {
  notice.value = ''
  const items = pantryItems.value
  if (items.includes(item)) pantry.value = items.filter(value => value !== item).join(', ')
  else if (items.length < 15) pantry.value = [...items, item].join(', ')
  else { notice.value = 'The pantry holds 15 ingredients. Remove one before adding more.'; return }
  cue()
}
function submitOrder() {
  closeInteraction()
  return action('cook', { ingredients: pantryItems.value, allergies: allergies.value })
}
function activateStation(id: string) {
  if (busy.value || showBriefing.value || panel.value) return
  if (id === 'host') return openInteraction('host')
  if (id.startsWith('rival/')) { activeRival.value = id.slice(6); return openInteraction('rival') }
  if (key === 'quiz') {
    if (state.value?.status === 'playing') return action('answer', { round: state.value.number, pick: Number(id) })
    return
  }
  if (id.startsWith('room/')) return action('walk', { room: id.slice(5) })
  if (id === 'search') return action('search')
  if (id.startsWith('ingredient/')) return toggleIngredient(id.slice(11))
  if (id.startsWith('suspect/')) {
    suspect.value = id.slice(8)
    revealed.value = ''
    return openInteraction('interview')
  }
  if (id === 'pantry' || id === 'chef' || id === 'inspector' || id === 'cook' || id === 'judge') return openInteraction(id)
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
  cue()
  busy.value = true; notice.value = ''; revealed.value = ''
  try {
    if (key === 'mystery' && name === 'ask') await interrogate(body)
    else {
      const previousClues = name === 'search' ? state.value.clues || [] : []
      const view = await api(path + '/' + state.value.id + '/' + name, body)
      update(view)
      if (name === 'search') {
        foundClues.value = (view.clues || []).filter((clue: string) => !previousClues.includes(clue))
        await openInteraction('findings')
      }
    }
  } catch (error) { notice.value = (error as Error).message }
  finally { busy.value = false }
}

onMounted(async () => {
  document.addEventListener('fullscreenchange', updateFullscreen)
  clock = setInterval(() => { seconds.value = Math.max(0, Math.ceil((Number(state.value?.deadline || 0)*1000-Date.now())/1000)) }, 200)
  const id = localStorage.getItem('arcade-' + player.value?.game_id + '-' + key)
  if (id) try { update(await api(path + '/' + id)) } catch {}
  restoring.value = false
  await loadBoard().catch(() => {})
})
onBeforeUnmount(() => {
  mounted = false
  clearInterval(clock)
  clearTimeout(pollTimer)
  document.removeEventListener('fullscreenchange', updateFullscreen)
})
</script>

<template>
<main ref="gameShell" class="page game-page" :class="[key, { 'game-expanded': expanded }]"
  @keydown.esc="expanded && !panel && !showBriefing && (expanded = false)">
  <NuxtLink to="/">← Back to games</NuxtLink>
  <header class="game-header"><div><p class="game-caption">{{ game.subtitle }}</p><h1>{{ game.title }}</h1></div>
    <div class="inline game-tools">
    <button :aria-pressed="soundOn" @click="toggleSound">Sound {{ soundOn ? 'on' : 'off' }}</button>
    <button :aria-pressed="fullscreen || expanded" @click="toggleFullscreen">{{ fullscreen || expanded ? 'Exit fullscreen' : 'Fullscreen' }}</button>
    <button @click="openBriefing">How to play</button><label v-if="key === 'quiz' && (!state || state.status !== 'playing')" class="mini">Topic<select v-model="topic"><option>science</option><option>history</option><option>technology</option></select></label>
    <button class="primary" :disabled="showBriefing || restoring || busy || state?.status === 'running'" @click="start">{{ state ? 'New game' : 'Start game' }}</button></div>
  </header>
  <p v-if="notice" class="error" role="alert">{{ notice }}</p>
  <p v-if="busy" aria-live="polite" class="muted">Waiting for the game service…</p>

  <dialog ref="briefing" class="briefing" aria-labelledby="briefing-title" @close="showBriefing = false">
    <form method="dialog">
      <p class="eyebrow">{{ game.title }}</p>
      <h2 id="briefing-title">How to play</h2>
      <p>{{ briefingNote[key] }}</p>
      <p class="muted">Move with WASD or the arrow keys. Press E near a station, or click its label. In first person, drag to look around. On a keyboard, Q and R turn left and right.</p>
      <button class="primary" autofocus>Enter arena</button>
    </form>
  </dialog>
  <dialog ref="interaction" class="briefing game-interaction" aria-labelledby="interaction-title" @close="panel = ''">
    <div class="interaction-heading"><h2 id="interaction-title">{{ panelTitle }}</h2>
      <button aria-label="Close interaction" @click="closeInteraction">Close</button></div>
    <p v-if="notice" class="error" role="alert">{{ notice }}</p>
    <template v-if="panel === 'interview'">
      <p class="muted">{{ state?.questions_left }} questions remaining</p>
      <form class="inline stretch" @submit.prevent="action('ask', { suspect, question })">
        <input v-model="question" aria-label="Question for suspect" placeholder="What did you see?" maxlength="280" required>
        <button class="primary" :disabled="busy || !state?.questions_left">Ask</button>
      </form>
      <p v-if="revealed || busy" class="npc-reply" :aria-busy="busy" aria-live="polite">{{ revealed || 'Listening…' }}</p>
    </template>
    <template v-else-if="panel === 'pantry'">
      <div class="ingredient-picker" aria-label="Choose ingredients">
        <button v-for="item in pantryShelf" :key="item" :aria-pressed="pantryItems.includes(item)" @click="toggleIngredient(item)">{{ item }}</button>
      </div>
      <label>Your leftovers<input v-model="pantry" placeholder="Add your own, separated by commas" maxlength="540"></label>
      <p class="muted">{{ pantryItems.length }} / 15 ingredients</p>
      <button class="primary" @click="closeInteraction">Done picking</button>
    </template>
    <template v-else-if="panel === 'findings'">
      <ul v-if="foundClues.length"><li v-for="clue in foundClues" :key="clue">{{ clue }}</li></ul>
      <p v-else>There are no new clues from this search. Check the case notebook for everything you've found.</p>
    </template>
    <p v-else-if="panel === 'judge'" class="npc-reply">
      {{ state?.status === 'running' ? state.stage : state?.message || 'Bring a finished dish to the tasting counter.' }}
    </p>
    <p v-else-if="['inspector', 'chef', 'cook'].includes(panel) && state?.status !== 'ready'" class="npc-reply">
      {{ state?.status === 'running' ? state.stage : state?.message || 'Start a kitchen game to prepare your order.' }}
    </p>
    <template v-else-if="panel === 'inspector'">
      <p class="npc-reply">Tell me which allergens to exclude before the kitchen starts.</p>
      <fieldset><legend>Exclude allergens</legend><div class="check-grid"><label v-for="allergen in ['peanut','dairy','egg','wheat','soy','tree nut','shellfish','fish','sesame']" :key="allergen"><input v-model="allergies" type="checkbox" :value="allergen"> {{ allergen }}</label></div></fieldset>
      <button class="primary" @click="closeInteraction">Done</button>
    </template>
    <p v-else-if="panel === 'chef'" class="npc-reply">Bring your tray to the cooking station. I’ll prepare the dish there and send it to the tasting counter.</p>
    <template v-else-if="panel === 'cook'">
      <p><strong>Ingredients</strong> {{ pantryItems.join(', ') || 'None selected' }}</p>
      <p><strong>Exclusions</strong> {{ allergies.join(', ') || 'None selected' }}</p>
      <button class="primary" :disabled="busy || !pantryItems.length || pantryItems.length > 15" @click="submitOrder">Start cooking</button>
    </template>
    <p v-else-if="panel === 'host'" class="npc-reply">Welcome to the Lockbox Protocol. Pick a topic, then answer five timed questions. Keep an eye on the rival scores.</p>
    <p v-else-if="panel === 'rival'" class="npc-reply">{{ activeRival }} has {{ state?.scores?.[activeRival] ?? 0 }} points.</p>
  </dialog>
  <div class="game-layout">
    <div class="game-content">
      <div v-if="key === 'quiz' && state?.status === 'playing'" class="panel quiz-question">
        <h2>{{ state.question }}</h2>
        <div class="options"><button v-for="(option, index) in state.options" :key="index" :disabled="busy"
          @click="action('answer', { round: state.number, pick: index })"><span>{{ 'ABCD'[index] }}</span> {{ option }}</button></div>
        <p v-if="seconds === 0">Time expired. Select an option to advance without a point.</p>
      </div>
      <ClientOnly>
        <ArenaWorld :game="key" :zone="state?.room || (key === 'mystery' ? 'foyer' : key)" :stations="arenaStations"
          :game-id="state?.id" :stage="key === 'kitchen' ? kitchenStage : undefined" :round="key === 'quiz' ? state?.number : undefined"
          :disabled="showBriefing || Boolean(panel) || busy" @activate="activateStation">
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
              <div class="inline"><button v-for="door in roomExits" :key="door.id" :disabled="busy" @click="activateStation('room/' + door.id)">{{ state.rooms[door.id]?.name }}</button><button class="primary" :disabled="busy" @click="action('search')">Search room</button></div>
              <div class="inline"><button v-for="[id, name] in localSuspects" :key="id" :disabled="busy"
                @click="activateStation('suspect/' + id)">Talk to {{ name }}</button></div>
              <form class="inline stretch" @submit.prevent="action('consult', { query: clueQuery })"><input v-model="clueQuery" aria-label="Case files query" placeholder="Search the case files…" maxlength="120" required><button :disabled="busy">Consult files</button></form>
              <details><summary>Accuse</summary><label>Suspect<select v-model="suspect"><option v-for="(name, id) in state.suspects" :key="id" :value="id">{{ name }}</option></select></label><label>Object<select v-model="weapon"><option disabled value="">Choose the weapon</option><option v-for="item in state.weapons" :key="item">{{ item }}</option></select></label><button :disabled="busy || !weapon" @click="action('accuse', { suspect, weapon })">Review accusation</button></details>
            </template>
          </div>
          <details class="panel notebook" :open="state.status !== 'playing' || Boolean(revealed)"><summary>{{ state.status === 'won' ? 'Case solved' : state.status === 'lost' ? 'Case closed' : 'Case notebook' }}</summary><p>{{ state.intro }}</p><h3>Clues</h3><ul><li v-for="clue in state.clues" :key="clue">{{ clue }}</li></ul>
            <p v-if="busy && revealed" class="muted" role="status">{{ revealed }}</p><h3>History</h3><p v-for="(entry, index) in state.history" :key="index">{{ entry }}</p>
          </details>
        </template>
      </template>

      <template v-else-if="key === 'kitchen'">
        <section v-if="state?.status === 'ready'" class="panel pantry-tray" aria-label="Your pantry tray">
          <div class="inline"><strong>Your tray</strong><span class="muted">{{ pantryItems.length }} / 15</span></div>
          <div class="ingredient-picker"><button v-for="(item, index) in pantryItems" :key="index"
            :aria-label="'Remove ' + item" @click="toggleIngredient(item)">{{ item }} <span aria-hidden="true">×</span></button></div>
          <div class="inline"><button @click="openInteraction('pantry')">Choose ingredients</button>
            <button @click="openInteraction('inspector')">Allergens</button>
            <button class="primary" @click="openInteraction('cook')">Cooking station</button></div>
        </section>
        <div v-if="state && state.status !== 'ready'" class="panel" role="status"><h2>{{ state.status === 'running' ? state.stage : state.recipe?.title || state.status }}</h2><p>{{ state.message }}</p><template v-if="state.recipe"><ul><li v-for="item in state.recipe.ingredients" :key="item">{{ item }}</li></ul><ol><li v-for="step in state.recipe.steps" :key="step">{{ step }}</li></ol><p>{{ state.nutrition }}</p></template></div>
      </template>

      <template v-else>
        <section v-if="state" class="panel quiz-console">
          <div class="inline"><strong>Round {{ state.number }} / 5</strong><strong v-if="state.status === 'playing'" class="countdown">{{ seconds }}s</strong></div>
          <h2 v-if="state.status !== 'playing'">Final scores</h2><dl class="score-strip"><template v-for="(score, name) in state.scores" :key="name"><div><dt>{{ name === 'player' ? 'You' : name }}</dt><dd>{{ score }}</dd></div></template></dl>
        </section>
      </template>
    </div>
    <aside class="panel leaderboard"><h2>Leaderboard</h2><p v-if="!board?.top?.length" class="muted">No ranked games yet.</p><ol><li v-for="row in board?.top || []" :key="row.game_id"><span>{{ row.username }}</span><strong>{{ row.points }}</strong></li></ol><p v-if="board?.mine">Your rank: {{ board.mine.rank }}</p><NuxtLink :to="'/games/' + key + '/leaderboard'">Full board →</NuxtLink></aside>
  </div>
</main>
</template>
