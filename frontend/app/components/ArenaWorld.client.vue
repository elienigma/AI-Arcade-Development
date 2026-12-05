<script setup lang="ts">
import * as THREE from 'three'
import { onBeforeUnmount, ref, shallowRef, watch } from 'vue'
import type { ComponentPublicInstance } from 'vue'
import type { GameKey } from '~/composables/useArcade'
import { DOOR_HALF_WIDTH, ROOM_EDGE, isMansionRoom, mansionDoors, mansionRooms } from '~/utils/arenaLayout'
import { batchScenery, createScenery } from '~/utils/arenaScenery'

type Station = { id: string; label: string; x: number; z: number }
function shortLabel(station: Station) {
  if (/^[0-3]$/.test(station.id)) return 'ABCD'[Number(station.id)]
  if (!station.id.startsWith('ingredient/')) return station.label
  const item = station.id.slice(11)
  return (station.label.startsWith('Remove ') ? '✓ ' : '') + item.charAt(0).toUpperCase() + item.slice(1)
}
const props = defineProps<{
  game: GameKey
  zone: string
  stations: Station[]
  disabled: boolean
  stage?: string
  round?: number
  gameId?: string
}>()
const emit = defineEmits<{ activate: [id: string] }>()
const viewport = ref<HTMLElement>()
const signs = new Map<string, HTMLElement>()
function setSign(id: string, element: Element | ComponentPublicInstance | null) {
  if (element instanceof HTMLElement) signs.set(id, element)
  else signs.delete(id)
}
const nearby = shallowRef<Station>()
const unavailable = ref(false)
const firstPerson = ref(false)
const directions = [
  { key: 'arrowup', symbol: '↑', name: 'Move forward' },
  { key: 'arrowleft', symbol: '←', name: 'Move left' },
  { key: 'arrowdown', symbol: '↓', name: 'Move back' },
  { key: 'arrowright', symbol: '→', name: 'Move right' },
]
const keys = new Set<string>()
const movement = new Set(['w', 'a', 's', 'd', ...directions.map(item => item.key)])
const clearKeys = () => keys.clear()
let clickWorld = (_event: MouseEvent) => {}
let yaw = 0
let pitch = 0
let drag: { x: number; y: number; moved: boolean } | undefined
let ignoreClick = false
const position = new THREE.Vector3(0, 0, 3.5)
const themes = {
  mystery: { accent: 0xffc279, floor: 0x513638, wall: 0x352a3d, dark: 0x1b1426 },
  kitchen: { accent: 0xffad64, floor: 0x304c4b, wall: 0x25423e, dark: 0x122724 },
  quiz: { accent: 0x91b6ff, floor: 0x283762, wall: 0x26365e, dark: 0x111733 },
}

function useStation() {
  if (!props.disabled && nearby.value) emit('activate', nearby.value.id)
}
function toggleCamera() {
  firstPerson.value = !firstPerson.value
  clearKeys()
  viewport.value?.focus({ preventScroll: true })
}
function startLook(event: PointerEvent) {
  viewport.value?.focus({ preventScroll: true })
  ignoreClick = false
  if (!firstPerson.value || props.disabled || event.button !== 0) return
  drag = { x: event.clientX, y: event.clientY, moved: false }
  viewport.value?.setPointerCapture(event.pointerId)
}
function moveLook(event: PointerEvent) {
  if (!drag || props.disabled || !firstPerson.value) return
  const dx = event.clientX - drag.x
  const dy = event.clientY - drag.y
  drag.moved ||= Math.abs(dx) + Math.abs(dy) > 2
  yaw -= dx * .006
  pitch = THREE.MathUtils.clamp(pitch - dy * .005, -.95, .95)
  drag.x = event.clientX
  drag.y = event.clientY
}
function endLook() {
  ignoreClick = Boolean(drag?.moved)
  drag = undefined
}
function selectWorld(event: MouseEvent) {
  if (!ignoreClick) clickWorld(event)
  ignoreClick = false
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
  } else if (firstPerson.value && ['q', 'r'].includes(key) && !props.disabled) {
    event.preventDefault()
    keys.add(key)
  }
}

let dispose = () => {}
watch(viewport, host => {
  if (!host) return
  let renderer: THREE.WebGLRenderer
  try {
    renderer = new THREE.WebGLRenderer({ antialias: true, powerPreference: 'low-power' })
  } catch {
    unavailable.value = true
    return
  }
  renderer.setPixelRatio(Math.min(devicePixelRatio, 1.45))
  renderer.toneMapping = THREE.ACESFilmicToneMapping
  renderer.domElement.setAttribute('aria-hidden', 'true')
  host.append(renderer.domElement)
  const theme = themes[props.game]
  const scene = new THREE.Scene()
  scene.background = new THREE.Color(theme.dark)
  scene.fog = new THREE.FogExp2(theme.dark, props.game === 'mystery' ? .019 : .023)
  const camera = new THREE.PerspectiveCamera(50, 1, 0.08, 65)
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
  const reducedMotion = matchMedia('(prefers-reduced-motion: reduce)')
  const rainGeometry = new THREE.BufferGeometry()
  const rainMaterial = new THREE.LineBasicMaterial({ color: 0xaabbe0, transparent: true, opacity: .5 })
  const drops = props.game === 'mystery' ? Array.from({ length: 36 }, (_, index) => ({
    x: (index < 18 ? -5.6 : 5.6) + Math.random() * 1.75 - .875,
    phase: Math.random(),
    speed: .6 + Math.random() * .5,
  })) : []
  const rainPositions = new THREE.BufferAttribute(new Float32Array(drops.length * 6), 3)
  rainGeometry.setAttribute('position', rainPositions)
  const rainLines = new THREE.LineSegments(rainGeometry, rainMaterial)
  rainLines.frustumCulled = false
  if (drops.length) scene.add(rainLines)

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

  const scenery = createScenery(mesh, disc, orb)
  if (props.game === 'mystery') {
    for (const room of Object.keys(mansionRooms)) if (isMansionRoom(room)) scenery.mansion(world, room)
  } else if (props.game === 'kitchen') scenery.kitchen(world)
  else scenery.studio(world)
  batchScenery(world)

  const roomOffset = new THREE.Vector3()
  const offsetFor = (zone: string) => {
    const layout = isMansionRoom(zone) ? mansionRooms[zone] : undefined
    roomOffset.set(layout?.x ?? 0, 0, layout?.z ?? 0)
    targets.position.copy(roomOffset)
    rainLines.position.copy(roomOffset)
  }
  offsetFor(props.zone)

  const screenCanvas = document.createElement('canvas')
  screenCanvas.width = 768
  screenCanvas.height = 184
  const screenContext = screenCanvas.getContext('2d')
  const screenTexture = new THREE.CanvasTexture(screenCanvas)
  screenTexture.colorSpace = THREE.SRGBColorSpace
  const screenGeometry = new THREE.PlaneGeometry(9.1, 2.04)
  const screenMaterial = new THREE.MeshBasicMaterial({ map: screenTexture })
  const screen = new THREE.Mesh(screenGeometry, screenMaterial)
  screen.position.set(0, 2.52, -7.93)
  if (props.game === 'quiz' && screenContext) world.add(screen)
  function updateScreen() {
    if (!screenContext || props.game !== 'quiz') return
    const ctx = screenContext
    const glow = ctx.createLinearGradient(0, 0, 768, 184)
    glow.addColorStop(0, '#172951')
    glow.addColorStop(.52, '#3c337a')
    glow.addColorStop(1, '#192849')
    ctx.fillStyle = glow
    ctx.fillRect(0, 0, 768, 184)
    ctx.strokeStyle = '#849ce3'
    ctx.lineWidth = 3
    ctx.strokeRect(12, 12, 744, 160)
    ctx.textAlign = 'center'
    ctx.fillStyle = '#fbf1ff'
    ctx.font = 'bold 65px Georgia'
    ctx.fillText('Quiz Showdown', 384, 88)
    ctx.fillStyle = '#becaff'
    ctx.font = 'bold 24px system-ui'
    ctx.fillText(props.round ? `ROUND ${props.round} OF 5` : 'THE LOCKBOX PROTOCOL', 384, 135)
    screenTexture.needsUpdate = true
  }
  updateScreen()

  function buildPerson(group: THREE.Group, coat: number, skin: number, chef: boolean) {
    const arms: THREE.Group[] = []
    const legs: THREE.Group[] = []
    const hair = chef ? 0xf5ead2 : 0x281b25
    mesh(group, coat, [.31, .39, .18], [0, 1.12, 0], orb)
    mesh(group, skin, [.17, .22, .15], [0, 1.64, .035], orb)
    mesh(group, hair, [.18, chef ? .18 : .095, .155], [0, chef ? 1.91 : 1.8, .015], orb)
    for (const side of [-1, 1]) {
      const leg = new THREE.Group()
      leg.position.set(side * .135, .85, 0)
      group.add(leg)
      mesh(leg, 0x252332, [.18, .65, .20], [0, -.36, 0])
      mesh(leg, 0x171622, [.22, .15, .31], [0, -.75, .07], orb)
      legs.push(leg)
      const arm = new THREE.Group()
      arm.position.set(side * .29, 1.37, 0)
      arm.rotation.z = side * .14
      group.add(arm)
      mesh(arm, coat, [.145, .46, .152], [0, -.22, 0])
      mesh(arm, skin, [.059, .075, .056], [0, -.51, .024], orb)
      arms.push(arm)
      mesh(group, 0x211e28, [.018, .019, .01], [side * .065, 1.68, .178], orb)
    }
    mesh(group, chef ? 0xe9e5d6 : 0xbeb5ad, chef ? [.31, .44, .025] : [.09, .23, .024], [0, 1.17, .18])
    return { arms, legs }
  }

  function buildProduce(group: THREE.Group, ingredient: string) {
    if (ingredient === 'carrot') {
      const carrot = mesh(group, 0xe97626, [.14, .56, .14], [0, 1.3, -.25], gem)
      carrot.rotation.z = .86
      mesh(group, 0x689641, [.08, .2, .08], [.24, 1.48, -.25], orb)
    } else if (ingredient === 'mushroom') {
      mesh(group, 0xd6c29c, [.075, .2, .075], [0, 1.27, -.24], disc)
      mesh(group, 0x98654e, [.24, .13, .23], [0, 1.42, -.24], orb)
    } else {
      const tomato = ingredient === 'tomato'
      mesh(group, tomato ? 0xc64335 : 0x659657, [.25, .2, .23], [0, 1.33, -.24], orb)
      mesh(group, tomato ? 0x467444 : 0x93b973, [.11, .055, .14], [0, 1.5, -.24], orb)
    }
  }

  function buildStations() {
    targets.clear()
    cookware = undefined
    dish = undefined
    for (const [index, station] of props.stations.entries()) {
      const group = new THREE.Group()
      group.userData.stationId = station.id
      group.position.set(station.x, 0, station.z)
      if (station.id.startsWith('room/')) {
        mesh(group, 0xd59c51, [2.55, .045, .36], [0, .058, 0])
        if (station.x) group.rotation.y = Math.PI / 2
      } else if (station.id.startsWith('suspect/') || station.id.startsWith('rival/') ||
        ['chef', 'host', 'inspector', 'judge'].includes(station.id)) {
        const coat = station.id === 'chef' ? 0xe8dfd3 : [0x884d60, 0x3f6770, 0x755b93, 0x397358, 0x6d4c43][index % 5]!
        const character = new THREE.Group()
        if (station.id === 'judge') character.position.z = -.9
        mesh(group, 0x27202e, [.42, .025, .31], [0, .03, character.position.z], disc)
        group.add(character)
        group.userData.character = character
        buildPerson(character, coat, [0xb97b62, 0xd59d7c, 0x966650][index % 3]!, station.id === 'chef')
        if (station.id.startsWith('rival/')) {
          mesh(group, 0x293959, [.9, .91, .58], [0, .45, .64])
          mesh(group, theme.accent, [.71, .066, .035], [0, .76, .939], cube, true)
        }
        if (station.id === 'judge') {
          mesh(group, 0x314746, [2.2, .9, .93], [0, .45, 0])
          mesh(group, 0xbcc7b6, [2.27, .11, .99], [0, .95, 0])
          dish = mesh(group, 0xe7c781, [.32, .15, .3], [0, 1.05, 0], orb)
        }
      } else if (props.game === 'kitchen') {
        const stove = station.id === 'cook'
        mesh(group, 0x315557, [stove ? 2.78 : 1.45, .95, stove ? 1.31 : .92], [0, .485, -.24])
        mesh(group, 0xc6d6cc, [stove ? 2.86 : 1.54, .12, stove ? 1.38 : .98], [0, 1.02, -.24])
        if (stove) {
          mesh(group, 0x222834, [2.36, .065, .93], [0, 1.12, -.26])
          for (const side of [-1, 1]) {
            mesh(group, 0x68727a, [.29, .026, .29], [side * .53, 1.16, -.28], disc)
          }
          cookware = mesh(group, 0xc36e40, [.31, .17, .31], [.52, 1.27, -.26], disc)
          mesh(group, 0xa29d8b, [.34, .05, .035], [.98, 1.3, -.26])
          steam.position.set(station.x + .52, 1.42, station.z - .26)
        } else if (station.id.startsWith('ingredient/')) {
          buildProduce(group, station.id.slice(11))
        } else {
          mesh(group, 0xd1a674, [.49, .08, .34], [0, 1.14, -.24], disc)
        }
      } else if (station.id === 'search') {
        mesh(group, 0x664637, [1.07, .69, .63], [0, .64, -.13])
        mesh(group, 0xddc8a4, [.48, .042, .34], [0, 1.01, -.12])
        mesh(group, theme.accent, [.13, .047, .19], [.18, 1.06, -.10], disc)
      } else {
        mesh(group, 0x202a49, [1.55, .79, 1.03], [0, .4, 0])
        mesh(group, theme.accent, [1.39, .1, .91], [0, .85, 0], cube, true)
        mesh(group, 0xc2ccfa, [.19, .07, .19], [0, .94, .12], disc)
      }
      targets.add(group)
    }
    nearby.value = undefined
  }

  mesh(avatar, 0x111329, [.42, .025, .33], [0, .03, 0], disc)
  const playerRig = buildPerson(figure, theme.accent, 0xb58a70, false)
  let cookware: THREE.Mesh | undefined
  let dish: THREE.Mesh | undefined
  const steam = new THREE.Group()
  const puffs = [0, 1, 2].map(() => mesh(steam, 0xe0e6dc, [.055, .09, .06], [0, 0, 0], orb))
  if (props.game === 'kitchen') scene.add(steam)
  buildStations()
  const velocity = new THREE.Vector3()
  let doorway = ''
  const stopZone = watch(() => props.zone, (next, previousZone) => {
    const exit = mansionDoors(previousZone).find(door => door.id === next)
    if (exit) {
      position.set(exit.x ? -exit.x * (ROOM_EDGE - .6) : doorway ? position.x : 0, 0,
        exit.z ? -exit.z * (ROOM_EDGE - .6) : doorway ? position.z : 0)
      if (!doorway) yaw = Math.atan2(-exit.x, -exit.z)
    } else position.set(0, 0, 3.5)
    doorway = ''
    velocity.set(0, 0, 0)
    offsetFor(next)
  })
  const stopGame = watch(() => props.gameId, () => {
    position.set(0, 0, 3.5)
    velocity.set(0, 0, 0)
    yaw = 0
    pitch = 0
  })
  const stopRound = watch(() => props.round, updateScreen)
  const stopStations = watch(() => props.stations, buildStations)
  const stopDisabled = watch(() => props.disabled, disabled => {
    clearKeys()
    drag = undefined
    if (!disabled) doorway = ''
  })

  function resize() {
    camera.aspect = Math.max(host.clientWidth, 1) / Math.max(host.clientHeight, 1)
    camera.updateProjectionMatrix()
    renderer.setSize(host.clientWidth, host.clientHeight)
  }
  const observer = new ResizeObserver(resize)
  observer.observe(host)
  resize()
  const direction = new THREE.Vector3()
  const worldPosition = new THREE.Vector3()
  const viewDirection = new THREE.Vector3()
  const lookTarget = new THREE.Vector3()
  const cameraTarget = new THREE.Vector3()
  const label = new THREE.Vector3()
  const pointer = new THREE.Vector2()
  const raycaster = new THREE.Raycaster()
  clickWorld = event => {
    if (props.disabled) return
    const bounds = host.getBoundingClientRect()
    pointer.set((event.clientX - bounds.left) / bounds.width * 2 - 1,
      1 - (event.clientY - bounds.top) / bounds.height * 2)
    raycaster.setFromCamera(pointer, camera)
    let object = raycaster.intersectObjects(targets.children, true)[0]?.object
    while (object && !object.userData.stationId) object = object.parent ?? undefined
    if (object) emit('activate', object.userData.stationId)
  }
  const up = new THREE.Vector3(0, 1, 0)
  let previous = performance.now()
  let step = 0
  let blend = 0
  let plate = 1

  function moveAxis(axis: 'x' | 'z', amount: number) {
    if (!amount || doorway) return
    const other = axis === 'x' ? 'z' : 'x'
    const limit = ROOM_EDGE - .27
    const next = position[axis] + amount
    if (Math.abs(next) > limit) {
      const portal = mansionDoors(props.zone).find(door => door[axis] === Math.sign(next))
      if (portal && Math.abs(position[other]) < DOOR_HALF_WIDTH - .29 &&
        props.stations.some(station => station.id === 'room/' + portal.id)) {
        doorway = portal.id
        position[axis] = Math.sign(next) * limit
        emit('activate', 'room/' + portal.id)
        return
      }
    }
    const bounded = THREE.MathUtils.clamp(next, -limit, limit)
    const x = axis === 'x' ? bounded : position.x
    const z = axis === 'z' ? bounded : position.z
    const blocked = scenery.obstacles[props.zone]?.some(obstacle =>
      Math.abs(obstacle.x - x) < obstacle.width / 2 + .24 &&
      Math.abs(obstacle.z - z) < obstacle.depth / 2 + .24)
    if (!blocked) position[axis] = bounded
  }

  renderer.setAnimationLoop(now => {
    const dt = THREE.MathUtils.clamp((now - previous) / 1000, 0, .07)
    previous = now
    const calm = reducedMotion.matches
    const time = now / 1000
    if (drops.length && !calm) {
      drops.forEach(({ x, phase, speed }, index) => {
        const y = 3.04 - ((phase + time * speed) % 1) * 2.05
        rainPositions.setXYZ(index * 2, x, y, -8.19)
        rainPositions.setXYZ(index * 2 + 1, x - .035, y - .095, -8.19)
      })
      rainPositions.needsUpdate = true
    }
    for (const [index, target] of targets.children.entries()) {
      const person = target.userData.character as THREE.Group | undefined
      if (person) person.rotation.y = calm ? 0 : Math.sin(time * .63 + index) * .12
    }
    steam.visible = props.stage === 'cooking' && !calm
    if (steam.visible) puffs.forEach((puff, index) => {
      const lift = (time * .57 + index / puffs.length) % 1
      puff.position.set(Math.sin(lift * 6 + index) * .08, .75 * lift, 0)
      puff.scale.setScalar(.06 + lift * .07)
    })
    if (cookware) cookware.rotation.z = steam.visible ? Math.sin(time * 4.1) * .08 : 0
    if (dish) {
      if (props.stage === 'cooking' || props.stage === 'inspection') plate = 0
      else plate = Math.min(1, plate + dt * 1.25)
      dish.visible = props.stage === 'judging' || props.stage === 'served'
      dish.position.set(-3.88 * (1 - plate), 1.06 + Math.sin(plate * Math.PI) * .32, -7.9 * (1 - plate))
    }

    direction.set(
      Number(keys.has('d') || keys.has('arrowright')) - Number(keys.has('a') || keys.has('arrowleft')), 0,
      Number(keys.has('s') || keys.has('arrowdown')) - Number(keys.has('w') || keys.has('arrowup')),
    )
    if (firstPerson.value && !props.disabled) {
      yaw += (Number(keys.has('q')) - Number(keys.has('r'))) * dt * 2
      direction.applyAxisAngle(up, yaw)
    }
    if (props.disabled) {
      direction.set(0, 0, 0)
      velocity.set(0, 0, 0)
    }
    direction.normalize().multiplyScalar(4.9)
    velocity.lerp(direction, 1 - Math.exp(-dt * 15))
    const x = position.x
    const z = position.z
    moveAxis('x', velocity.x * dt)
    moveAxis('z', velocity.z * dt)
    const stride = Math.min(1, Math.hypot(position.x - x, position.z - z) / Math.max(.001, dt * 4.9))
    if (stride > .025) {
      const heading = Math.atan2(velocity.x, velocity.z)
      if (!firstPerson.value) yaw = Math.atan2(-velocity.x, -velocity.z)
      const change = Math.atan2(Math.sin(heading - figure.rotation.y), Math.cos(heading - figure.rotation.y))
      figure.rotation.y += change * (1 - Math.exp(-dt * 14))
      step += dt * (7 + 6 * stride)
    }
    const swing = calm ? 0 : Math.sin(step) * .56 * stride
    for (const side of [0, 1]) {
      const phase = side ? -swing : swing
      playerRig.legs[side]!.rotation.x = phase
      playerRig.arms[side]!.rotation.x = -phase * .76
    }
    figure.position.y = calm ? 0 : Math.abs(Math.sin(step)) * stride * .039
    avatar.position.copy(worldPosition.copy(position).add(roomOffset))

    const eyeHeight = 1.69 + figure.position.y * .44
    const portrait = camera.aspect < 1.05
    if (firstPerson.value) {
      cameraTarget.copy(worldPosition).addScaledVector(up, eyeHeight)
      viewDirection.set(-Math.sin(yaw) * Math.cos(pitch), Math.sin(pitch), -Math.cos(yaw) * Math.cos(pitch))
      lookTarget.copy(cameraTarget).addScaledVector(viewDirection, 8)
      camera.position.copy(cameraTarget)
      camera.lookAt(lookTarget)
    } else {
      cameraTarget.copy(worldPosition)
      cameraTarget.y = portrait ? 12.1 : 10.3
      cameraTarget.z += portrait ? 9.7 : 9.35
      camera.position.lerp(cameraTarget, dt ? 1 - Math.exp(-dt * 13) : 1)
      lookTarget.copy(worldPosition)
      lookTarget.z -= portrait ? 1.1 : 2
      if (camera.position.y < 3) camera.position.copy(cameraTarget)
      camera.lookAt(lookTarget)
    }
    avatar.visible = !firstPerson.value
    for (const wall of scenery.cutawayWalls) wall.visible = firstPerson.value
    for (const ceiling of scenery.ceilings) ceiling.visible = firstPerson.value
    const targetBlend = firstPerson.value ? 1 : 0
    blend = calm ? targetBlend : THREE.MathUtils.damp(blend, targetBlend, 15, dt)
    camera.fov = THREE.MathUtils.lerp(50, 66, blend)
    camera.updateProjectionMatrix()
    camera.updateMatrixWorld()

    let closest: Station | undefined
    let range = 1.7
    for (const station of props.stations) {
      const dx = station.x - position.x
      const dz = station.z - position.z
      const distance = Math.hypot(dx, dz)
      const forward = dx * -Math.sin(yaw) - dz * Math.cos(yaw)
      if (distance < range && (!firstPerson.value || forward > -.25)) {
        closest = station
        range = distance
      }
    }
    if (nearby.value !== closest) nearby.value = closest
    for (const station of props.stations) {
      const sign = signs.get(station.id)
      if (!sign) continue
      const height = station.id.startsWith('room/') ? 2.62 : station.id === 'cook' ? 1.65 : /^[0-3]$/.test(station.id) ? 1.4 : 2.2
      label.set(station.x + roomOffset.x, height, station.z + roomOffset.z).project(camera)
      sign.hidden = station === closest || Math.abs(label.x) > .9 || Math.abs(label.y) > .88 || Math.abs(label.z) >= 1
      if (sign.hidden) continue
      sign.style.left = ((label.x + 1) * 50).toFixed(1) + '%'
      sign.style.top = ((1 - label.y) * 50).toFixed(1) + '%'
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
    stopGame()
    stopRound()
    stopStations()
    stopDisabled()
    for (const material of materials.values()) material.dispose()
    for (const geometry of [cube, disc, orb, gem, rainGeometry, screenGeometry]) geometry.dispose()
    rainMaterial.dispose()
    screenMaterial.dispose()
    screenTexture.dispose()
    renderer.dispose()
    renderer.domElement.remove()
  }
}, { flush: 'post', once: true })
onBeforeUnmount(() => dispose())
</script>

<template>
  <section class="arena-world" :class="{ 'arena-unavailable': unavailable, 'arena-first-person': firstPerson }">
    <div ref="viewport" class="arena-canvas" :tabindex="unavailable ? -1 : 0"
      aria-label="3D playfield. Move with WASD or arrow keys. Press E near a station."
      @pointerdown="startLook" @pointermove="moveLook" @pointerup="endLook" @lostpointercapture="drag && endLook"
      @click="selectWorld" @keydown="press" @keyup="keys.delete($event.key.toLowerCase())" @blur="clearKeys" />
    <p v-if="unavailable" class="arena-fallback">3D is unavailable on this device. Use the game controls below to play.</p>
    <template v-else>
      <div class="arena-hud"><slot /></div>
      <button type="button" class="arena-camera" :aria-pressed="firstPerson" :disabled="disabled"
        @click="toggleCamera">{{ firstPerson ? 'Overhead view' : 'First-person view' }}</button>
      <span v-if="firstPerson" class="arena-crosshair" aria-hidden="true"></span>
      <button v-for="station in stations" :key="station.id" :ref="element => setSign(station.id, element)"
        class="arena-sign" type="button" :disabled="disabled" :aria-label="station.label" hidden @click="emit('activate', station.id)">
        {{ shortLabel(station) }}
      </button>
      <button v-if="nearby && !disabled" class="arena-prompt" @click="useStation">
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
      <span class="arena-hint">{{ firstPerson ? 'Drag to look · WASD to move' : 'Click a station · WASD to move' }}</span>
    </template>
  </section>
</template>
