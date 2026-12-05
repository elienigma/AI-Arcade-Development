<script setup lang="ts">
import * as THREE from 'three'
import { onBeforeUnmount, onMounted, ref, shallowRef, watch } from 'vue'

type Station = { id: string; label: string; x: number; z: number }
const props = defineProps<{
  game: GameKey
  zone: string
  stations: Station[]
  disabled: boolean
}>()
const emit = defineEmits<{ activate: [id: string] }>()
const viewport = ref<HTMLElement>()
const signs = new Map<string, HTMLElement>()
const nearby = shallowRef<Station>()
const unavailable = ref(false)
const marker = ref({ left: '50%', top: '50%' })
const directions = [
  { key: 'arrowup', symbol: '↑', name: 'Move forward' },
  { key: 'arrowleft', symbol: '←', name: 'Move left' },
  { key: 'arrowdown', symbol: '↓', name: 'Move back' },
  { key: 'arrowright', symbol: '→', name: 'Move right' },
]
const keys = new Set<string>()
const movement = new Set(['w', 'a', 's', 'd', ...directions.map(item => item.key)])
const clearKeys = () => keys.clear()
const position = new THREE.Vector3(0, 0, 3.5)
const themes = {
  mystery: { accent: 0xffc279, floor: 0x513638, wall: 0x352a3d, dark: 0x1b1426 },
  kitchen: { accent: 0xffad64, floor: 0x304c4b, wall: 0x25423e, dark: 0x122724 },
  quiz: { accent: 0x91b6ff, floor: 0x283762, wall: 0x26365e, dark: 0x111733 },
}

function useStation() {
  if (!props.disabled && nearby.value) emit('activate', nearby.value.id)
}
function press(event: KeyboardEvent) {
  const key = event.key.toLowerCase()
  if (event.altKey || event.ctrlKey || event.metaKey) return
  if (movement.has(key)) {
    event.preventDefault()
    if (!props.disabled) keys.add(key)
  } else if (key === 'e' && !event.repeat) {
    event.preventDefault()
    useStation()
  }
}

let dispose = () => {}
onMounted(() => {
  const host = viewport.value!
  let renderer: THREE.WebGLRenderer
  try {
    renderer = new THREE.WebGLRenderer({ antialias: true, powerPreference: 'low-power' })
  } catch {
    unavailable.value = true
    return
  }
  renderer.setPixelRatio(Math.min(devicePixelRatio, 1.6))
  renderer.toneMapping = THREE.ACESFilmicToneMapping
  renderer.domElement.setAttribute('aria-hidden', 'true')
  host.append(renderer.domElement)
  const theme = themes[props.game]
  const scene = new THREE.Scene()
  scene.background = new THREE.Color(theme.dark)
  scene.fog = new THREE.FogExp2(theme.dark, 0.034)
  const camera = new THREE.PerspectiveCamera(47, 1, 0.1, 70)
  const world = new THREE.Group()
  const targets = new THREE.Group()
  const avatar = new THREE.Group()
  const figure = new THREE.Group()
  scene.add(world, targets, avatar, new THREE.HemisphereLight(0xffece1, 0x7582bf, 2))
  avatar.add(figure)
  const sun = new THREE.DirectionalLight(0xffdfb6, 2.4)
  sun.position.set(-6, 11, 5)
  scene.add(sun)
  const materials = new Map<string, THREE.MeshStandardMaterial>()
  const cube = new THREE.BoxGeometry()
  const disc = new THREE.CylinderGeometry(1, 1, 1, 24)
  const orb = new THREE.SphereGeometry(1, 18, 12)
  const gem = new THREE.OctahedronGeometry(1)
  const grid = new THREE.GridHelper(18, 18, theme.accent, theme.wall)
  grid.position.y = 0.013
  grid.material.transparent = true
  grid.material.opacity = 0.28
  scene.add(grid)

  function mesh(group: THREE.Group, color: number, size: number[], at: number[], geometry = cube, glow = false) {
    const style = color + '/' + glow
    if (!materials.has(style)) materials.set(style, new THREE.MeshStandardMaterial({
      color, roughness: 0.7, metalness: 0.15,
      emissive: glow ? color : 0, emissiveIntensity: 0.65,
    }))
    const object = new THREE.Mesh(geometry, materials.get(style)!)
    object.scale.set(size[0]!, size[1]!, size[2]!)
    object.position.set(at[0]!, at[1]!, at[2]!)
    group.add(object)
    return object
  }

  function buildRoom() {
    world.clear()
    const accent = theme.accent
    mesh(world, theme.floor, [18, 0.5, 18], [0, -0.27, 0])
    mesh(world, theme.wall, [18.4, 4, 0.5], [0, 2, -9])
    for (const side of [-1, 1]) {
      mesh(world, theme.wall, [0.45, 1.5, 18], [side * 9, 0.75, 0])
      mesh(world, accent, [0.06, 0.05, 17.6], [side * 8.72, 1.52, 0], cube, true)
    }
    for (let x = -8; x <= 8; x += 4) {
      mesh(world, theme.dark, [3.4, 3.05, 0.18], [x, 2, -8.68])
      mesh(world, accent, [2.65, 0.05, 0.1], [x, 3.38, -8.55], cube, true)
      if (props.game === 'mystery') {
        const library = props.zone === 'library'
        const garden = props.zone === 'conservatory'
        const service = props.zone === 'service_hall'
        mesh(world, garden ? 0x546f60 : service ? 0x6b5549 : 0x59506f, [1.95, 2.4, .12], [x, 2, -8.51])
        for (let index = -2; index <= 2; index++) {
          const offset = index * .3
          mesh(world, library ? 0x873e46 + (index + 2) * 0x050b07 : theme.dark,
            [library ? .17 : .04, library ? .9 + (index % 2) * .15 : 2.38, .14], [x + offset, library ? 1.4 : 2, -8.38])
        }
        mesh(world, accent, [.18, .35, .18], [x, .8, -7.8], disc, true)
      } else if (props.game === 'kitchen') {
        mesh(world, 0xa8aea1, [2.8, .2, 1.25], [x, 1.12, -7.8])
        mesh(world, 0x36615d, [2.6, 1, 1.1], [x, .52, -7.8])
        for (let index = -1; index <= 1; index++) {
          mesh(world, [0xdd6b3d, 0xe5c265, 0x81af6a][index + 1]!, [.21, .19, .23], [x + index * .48, 1.42, -7.8], orb)
        }
      } else {
        mesh(world, 0x4e68b4, [2.45, 1.5, .18], [x, 2, -8.48])
        for (let index = 0; index < 4; index++) {
          mesh(world, accent, [.25 + .3 * index, .05, .08], [x - .44, 1.64 + index * .23, -8.35], cube, true)
        }
      }
    }
    if (props.game === 'mystery') {
      mesh(world, 0x793743, [4, .03, 16], [0, .02, 0])
      for (const side of [-1, 1]) mesh(world, 0xd19862, [.11, .03, 16], [side * 1.8, .036, 0])
    }
  }

  function buildStations() {
    targets.clear()
    for (const station of props.stations) {
      const group = new THREE.Group()
      group.position.set(station.x, 0, station.z)
      mesh(group, theme.wall, [.94, .24, .94], [0, .12, 0], disc)
      mesh(group, theme.accent, [.83, .06, .83], [0, .25, 0], disc, true)
      mesh(group, theme.dark, [.68, .08, .68], [0, .3, 0], disc)
      if (station.id.startsWith('room/')) {
        mesh(group, theme.accent, [1.18, 1.88, .25], [0, 1.18, -.48])
        mesh(group, 0x5e393d, [.95, 1.69, .3], [0, 1.08, -.44])
        mesh(group, theme.accent, [.08, .08, .1], [.29, .96, -.24], orb, true)
      } else if (props.game === 'kitchen') {
        mesh(group, 0x45746e, [1.18, .73, .6], [0, .67, -.24])
        mesh(group, 0xc6d6cc, [1.25, .12, .72], [0, 1.1, -.24])
        if (station.id.startsWith('ingredient/')) {
          mesh(group, 0xb3ce71, [.27, .22, .25], [0, 1.31, -.24], orb)
        } else {
          mesh(group, theme.accent, [.29, .14, .28], [0, 1.24, -.24], disc, true)
        }
      } else {
        const beacon = mesh(group, theme.accent, [.32, .53, .32], [0, .92, 0], gem, true)
        beacon.rotation.y = Math.PI / 4
      }
      targets.add(group)
    }
    nearby.value = undefined
  }

  mesh(avatar, 0x111329, [.46, .025, .35], [0, .03, 0], disc)
  mesh(figure, theme.accent, [.48, .52, .37], [0, .55, 0])
  mesh(figure, 0xf7e6cb, [.24, .23, .21], [0, .99, 0], orb)
  mesh(figure, theme.dark, [.36, .13, .09], [0, 1, -.18], cube, true)
  const legs = [-1, 1].map(side => mesh(figure, theme.dark, [.17, .33, .23], [side * .13, .19, 0]))
  buildRoom()
  buildStations()
  const stopZone = watch(() => props.zone, () => {
    position.set(0, 0, 3.5)
    buildRoom()
  })
  const stopStations = watch(() => props.stations, buildStations)
  const stopDisabled = watch(() => props.disabled, clearKeys)

  function resize() {
    camera.aspect = Math.max(host.clientWidth, 1) / Math.max(host.clientHeight, 1)
    camera.updateProjectionMatrix()
    renderer.setSize(host.clientWidth, host.clientHeight)
  }
  const observer = new ResizeObserver(resize)
  observer.observe(host)
  resize()
  const direction = new THREE.Vector3()
  const label = new THREE.Vector3()
  let previous = performance.now()
  let step = 0
  renderer.setAnimationLoop((now) => {
    const dt = THREE.MathUtils.clamp((now - previous) / 1000, 0, .1)
    previous = now
    direction.set(
      Number(keys.has('d') || keys.has('arrowright')) - Number(keys.has('a') || keys.has('arrowleft')), 0,
      Number(keys.has('s') || keys.has('arrowdown')) - Number(keys.has('w') || keys.has('arrowup')),
    )
    if (direction.lengthSq()) {
      direction.normalize()
      position.addScaledVector(direction, 4.8 * dt)
      position.x = THREE.MathUtils.clamp(position.x, -8.25, 8.25)
      position.z = THREE.MathUtils.clamp(position.z, -6.8, 8.25)
      figure.rotation.y = Math.atan2(-direction.x, -direction.z)
      step += dt * 15
    } else step = 0
    legs.forEach((leg, index) => { leg.rotation.x = Math.sin(step) * (index ? -.55 : .55) })
    avatar.position.copy(position)
    const portrait = camera.aspect < 1.1
    camera.position.set(position.x * .7, portrait ? 11 : 9, position.z * .72 + (portrait ? 10 : 9))
    camera.lookAt(position.x * .7, 0, position.z * .72 - 1.5)
    camera.updateMatrixWorld()
    const closest = props.stations.find(station => Math.hypot(position.x - station.x, position.z - station.z) < 1.35)
    if (nearby.value !== closest) nearby.value = closest
    for (const station of props.stations) {
      const sign = signs.get(station.id)
      if (!sign) continue
      label.set(station.x, station.id.startsWith('room/') ? 2.4 : 1.65, station.z).project(camera)
      sign.hidden = station === closest || Math.abs(label.x) > .89 || Math.abs(label.y) > .84
      sign.style.left = ((label.x + 1) * 50).toFixed(1) + '%'
      sign.style.top = ((1 - label.y) * 50).toFixed(1) + '%'
    }
    if (closest) {
      label.set(closest.x, 1.75, closest.z).project(camera)
      const left = Math.max(14, Math.min(86, (label.x + 1) * 50)).toFixed(1) + '%'
      const top = Math.max(18, Math.min(76, (1 - label.y) * 50)).toFixed(1) + '%'
      if (marker.value.left !== left || marker.value.top !== top) marker.value = { left, top }
    }
    renderer.render(scene, camera)
  })
  const contextLost = (event: Event) => {
    event.preventDefault()
    clearKeys()
    unavailable.value = true
    renderer.setAnimationLoop(null)
  }
  renderer.domElement.addEventListener('webglcontextlost', contextLost)
  window.addEventListener('blur', clearKeys)
  dispose = () => {
    window.removeEventListener('blur', clearKeys)
    renderer.domElement.removeEventListener('webglcontextlost', contextLost)
    renderer.setAnimationLoop(null)
    observer.disconnect()
    stopZone()
    stopStations()
    stopDisabled()
    for (const material of materials.values()) material.dispose()
    for (const geometry of [cube, disc, orb, gem, grid.geometry]) geometry.dispose()
    grid.material.dispose()
    renderer.dispose()
    renderer.domElement.remove()
  }
})
onBeforeUnmount(() => dispose())
</script>

<template>
  <section class="arena-world" :class="{ 'arena-unavailable': unavailable }">
    <div ref="viewport" class="arena-canvas" :tabindex="unavailable ? -1 : 0"
      aria-label="3D playfield. Move with WASD or arrow keys. Press E near a station."
      @pointerdown="viewport?.focus({ preventScroll: true })" @keydown="press" @keyup="keys.delete($event.key.toLowerCase())" @blur="clearKeys" />
    <p v-if="unavailable" class="arena-fallback">3D is unavailable on this device. Use the game controls below to play.</p>
    <template v-else>
      <div class="arena-hud"><slot /></div>
      <span v-for="station in stations" :key="station.id" :ref="element => {
        if (element instanceof HTMLElement) signs.set(station.id, element)
        else signs.delete(station.id)
      }" class="arena-sign" aria-hidden="true" hidden>{{ game === 'quiz' ? 'ABCD'[Number(station.id)] : station.label }}</span>
      <button v-if="nearby && !disabled" class="arena-prompt" :style="marker" @click="useStation">
        <kbd>E</kbd> {{ nearby.label }}
      </button>
      <div class="arena-controls" role="group" aria-label="Arena movement" @focusout="clearKeys">
        <button v-for="direction in directions" :key="direction.key" type="button" :aria-label="direction.name" :disabled="disabled"
          @pointerdown.prevent="$event.currentTarget.setPointerCapture($event.pointerId); keys.add(direction.key)"
          @lostpointercapture="keys.delete(direction.key)" @pointerup="keys.delete(direction.key)" @pointercancel="keys.delete(direction.key)"
          @keydown.space.prevent="keys.add(direction.key)" @keyup.space.prevent="keys.delete(direction.key)">
          {{ direction.symbol }}
        </button>
      </div>
      <span class="arena-hint">WASD / arrows · E to interact</span>
    </template>
  </section>
</template>
