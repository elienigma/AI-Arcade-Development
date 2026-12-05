import * as THREE from 'three'
import { DOOR_HALF_WIDTH, ROOM_EDGE, mansionDoors, mansionRooms } from './arenaLayout'
import type { MansionRoom } from './arenaLayout'

type Triplet = [number, number, number]
type MakeMesh = (parent: THREE.Group, color: number, size: Triplet, position: Triplet,
  geometry?: THREE.BufferGeometry, glow?: boolean) => THREE.Mesh
export type ArenaObstacle = { x: number; z: number; width: number; depth: number }

export function createScenery(mesh: MakeMesh, disc: THREE.BufferGeometry, orb: THREE.BufferGeometry) {
  const oak = 0x452923
  const darkOak = 0x281a19
  const brass = 0xc89951
  const glass = 0x425b65
  const leaves = [0x315841, 0x53734b, 0x6e8153, 0x284d3a]
  const books = [0x753e3a, 0x54684c, 0x34485f, 0x977343, 0x594158, 0x9c815d]
  const obstacles: Record<string, ArenaObstacle[]> = {}
  const cutawayWalls: THREE.Group[] = []
  const ceilings: THREE.Group[] = []
  const box = (group: THREE.Group, color: number, width: number, height: number, depth: number,
    x: number, y: number, z: number) => mesh(group, color, [width, height, depth], [x, y, z])

  function block(room: string, x: number, z: number, width: number, depth: number) {
    const blocks = obstacles[room] ??= []
    blocks.push({ x, z, width, depth })
  }

  function carpet(group: THREE.Group, x: number, z: number, width: number, depth: number, color: number) {
    box(group, color, width, .025, depth, x, .035, z)
    for (const side of [-1, 1]) {
      box(group, brass, .045, .012, depth - .4, x + side * (width / 2 - .2), .054, z)
      box(group, brass, width - .4, .012, .045, x, .054, z + side * (depth / 2 - .2))
    }
  }

  function lamp(group: THREE.Group, x: number, y: number, z: number) {
    mesh(group, brass, [.18, .055, .18], [x, y, z], disc)
    mesh(group, brass, [.033, .43, .033], [x, y + .23, z], disc)
    mesh(group, 0xffca78, [.24, .23, .24], [x, y + .53, z], disc, true)
  }

  function plant(group: THREE.Group, x: number, y: number, z: number, scale = 1) {
    mesh(group, 0x935d47, [.29 * scale, .36 * scale, .29 * scale], [x, y + .18 * scale, z], disc)
    for (let i = 0; i < leaves.length; i++) {
      const angle = i * Math.PI / 2 + .45
      const leaf = mesh(group, leaves[i]!, [.09 * scale, .45 * scale, .19 * scale],
        [x + Math.cos(angle) * .18 * scale, y + .65 * scale, z + Math.sin(angle) * .18 * scale], orb)
      leaf.rotation.set(.32, angle, .36)
    }
  }

  function table(group: THREE.Group, x: number, z: number, width: number, depth: number, height = .93) {
    box(group, oak, width, .15, depth, x, height, z)
    for (const side of [-1, 1]) for (const end of [-1, 1]) {
      box(group, darkOak, .14, height, .14, x + side * (width / 2 - .18), height / 2, z + end * (depth / 2 - .18))
    }
  }

  function settee(group: THREE.Group, x: number, z: number, width: number, color: number) {
    box(group, darkOak, width, .21, .99, x, .24, z)
    box(group, color, width, .29, .94, x, .48, z)
    box(group, color, width, .76, .24, x, .82, z - .41)
    for (const side of [-1, 1]) {
      box(group, color, .19, .43, .98, x + side * (width / 2 - .09), .67, z)
      box(group, 0x9a7160, .43, .33, .19, x + side * .53, .76, z - .23).rotation.z = side * .21
    }
  }

  function cabinet(group: THREE.Group, x: number, z: number, width: number, bookcase: boolean) {
    box(group, darkOak, width, 2.95, .48, x, 1.48, z - .21)
    for (const side of [-1, 1]) box(group, oak, .14, 3, .62, x + side * width / 2, 1.5, z)
    for (let shelf = 0; shelf < 4; shelf++) {
      const y = .44 + shelf * .67
      box(group, oak, width + .2, .09, .67, x, y, z)
      if (bookcase) for (let i = 0; i < 7; i++) {
        const height = .24 + ((i + shelf) % 4) * .064
        box(group, books[(i + shelf * 2) % books.length]!, .19, height, .31,
          x + (i - 3) * width / 8, y + height / 2 + .06, z + .11)
      }
    }
    box(group, brass, width, .045, .68, x, 2.97, z)
  }

  function window(group: THREE.Group, x: number, z: number, width: number, height: number, y = 2) {
    box(group, darkOak, width + .2, height + .15, .14, x, y, z)
    mesh(group, glass, [width, height, .16], [x, y, z + .02], undefined, true)
    for (const side of [-1, 1]) {
      box(group, brass, .055, height, .2, x + side * width / 6, y, z + .055)
      box(group, brass, width, .05, .2, x, y + side * height / 6, z + .055)
    }
    const glassAccent = box(group, 0x68888a, width * .19, width * .19, .025, x, y, z + .11)
    glassAccent.rotation.z = Math.PI / 4
  }

  function wall(group: THREE.Group, x: number, z: number, split: boolean, color: number) {
    const wallGroup = new THREE.Group()
    wallGroup.position.set(x * (ROOM_EDGE - .09), 0, z * (ROOM_EDGE - .09))
    if (x) wallGroup.rotation.y = Math.PI / 2
    group.add(wallGroup)
    const solid = new THREE.Group()
    wallGroup.add(solid)
    if (z === 1) cutawayWalls.push(solid)
    const section = (start: number, end: number) => {
      const width = end - start
      const center = (start + end) / 2
      box(solid, color, width, 3.55, .22, center, 1.78, 0)
      box(solid, darkOak, width, .82, .28, center, .42, 0)
      box(solid, oak, width, .09, .31, center, .87, 0)
      box(solid, brass, width, .037, .29, center, 3.33, 0)
      for (let panel = start + .58; panel < end - .36; panel += 1.16) {
        box(solid, oak, .075, .63, .3, panel, .42, 0)
      }
    }
    if (!split) { section(-ROOM_EDGE, ROOM_EDGE); return }
    section(-ROOM_EDGE, -DOOR_HALF_WIDTH)
    section(DOOR_HALF_WIDTH, ROOM_EDGE)
    box(wallGroup, oak, DOOR_HALF_WIDTH * 2 + .25, .25, .39, 0, 2.83, 0)
    for (const side of [-1, 1]) {
      box(wallGroup, darkOak, .23, 2.84, .38, side * (DOOR_HALF_WIDTH + .06), 1.42, 0)
      box(wallGroup, brass, .045, 2.69, .39, side * (DOOR_HALF_WIDTH + .11), 1.44, 0)
    }
    box(wallGroup, brass, DOOR_HALF_WIDTH * 2, .03, .44, 0, .033, 0)
  }

  function mansion(parent: THREE.Group, id: MansionRoom) {
    const group = new THREE.Group()
    const floor = id === 'conservatory' ? 0x4b5a48 : id === 'service_hall' ? 0x5b5146 : 0x57392e
    const wallColor = { foyer: 0x573945, library: 0x384a44, conservatory: 0x3b5550, service_hall: 0x534641 }[id]
    group.position.set(mansionRooms[id].x, 0, mansionRooms[id].z)
    parent.add(group)
    box(group, floor, 17, .28, 17, 0, -.145, 0)
    for (let i = -8; i <= 8; i++) box(group, id === 'conservatory' ? 0x62705e : 0x674438, .022, .012, 16.8, i, .008, 0)
    for (const [x, z] of [[1, 0], [-1, 0], [0, 1], [0, -1]] as const) {
      wall(group, x, z, mansionDoors(id).some(door => door.x === x && door.z === z), wallColor)
    }
    const ceiling = new THREE.Group()
    group.add(ceiling)
    ceiling.visible = false
    ceilings.push(ceiling)
    box(ceiling, id === 'conservatory' ? 0x607e7a : 0x6c5550, 17, .15, 17, 0, 3.57, 0)
    for (const x of [-7.3, -4.75, 4.75, 7.3]) box(ceiling, darkOak, .14, .18, 16.9, x, 3.43, 0)
    for (const z of [-7.3, -3.9, 3.9, 7.3]) box(ceiling, darkOak, 16.9, .18, .14, 0, 3.43, z)
    if (id === 'foyer' || id === 'library') {
      mesh(ceiling, brass, [.045, .62, .045], [0, 3.15, 0], disc)
      mesh(ceiling, brass, [.63, .055, .63], [0, 2.86, 0], disc)
      for (const [x, z] of [[-.39, 0], [.39, 0], [0, -.39], [0, .39]]) {
        mesh(ceiling, 0xffcf8c, [.1, .17, .1], [x!, 3, z!], disc, true)
      }
    }
    const northDoor = mansionDoors(id).some(door => door.z === -1)
    for (const x of [-5.6, 5.6]) window(group, x, -8.33, id === 'conservatory' ? 4 : 2.3, 2.4)
    if (id === 'foyer') {
      carpet(group, 0, 0, 4, 12.7, 0x773b44)
      settee(group, -5.35, 3.45, 3.35, 0x67414f)
      block(id, -5.35, 3.45, 3.4, 1)
      table(group, 5.25, 4, 2.8, 1.05)
      lamp(group, 6.1, 1.02, 4)
      plant(group, -6.7, 0, -6.5, 1.65)
      plant(group, 6.65, 0, -6.4, 1.65)
      block(id, 5.25, 4, 2.8, 1.15)
      box(group, oak, .78, 2.45, .45, -7.8, 1.24, -.25)
      mesh(group, brass, [.31, .31, .035], [-7.8, 1.97, .02], orb)
      box(group, darkOak, .026, .17, .025, -7.8, 2.02, .057).rotation.z = -.65
      box(group, darkOak, .022, .12, .025, -7.8, 1.955, .057).rotation.z = .88
      const fireplace = new THREE.Group()
      fireplace.position.set(-8, 0, -2.85)
      fireplace.rotation.y = Math.PI / 2
      group.add(fireplace)
      box(fireplace, darkOak, 2.42, 1.48, .47, 0, .74, 0)
      box(fireplace, 0x151320, 1.31, .85, .49, 0, .49, .03)
      for (const side of [-1, 1]) box(fireplace, 0x775043, .24, 1.27, .63, side * .9, .67, 0)
      box(fireplace, brass, 2.39, .061, .6, 0, 1.43, 0)
      box(fireplace, oak, 2.68, .14, .72, 0, 1.55, 0)
      mesh(fireplace, 0xc66f47, [.33, .1, .12], [0, .24, .3], orb, true)
      block(id, -8, -2.85, .75, 2.68)
    } else if (id === 'library') {
      carpet(group, 0, -.2, 5.2, 8.8, 0x703b39)
      for (const x of [-6.25, -3.8, 3.8, 6.25]) cabinet(group, x, -7.55, 2.1, true)
      block(id, -5, -7.55, 5.2, .8)
      block(id, 5, -7.55, 5.2, .8)
      table(group, 4.75, 4.1, 3.15, 1.55)
      block(id, 4.75, 4.1, 3.2, 1.6)
      lamp(group, 5.7, 1.02, 3.9)
      box(group, 0xd7c3a1, .43, .055, .55, 4.42, 1.04, 4.2).rotation.y = .22
      settee(group, -5.45, -2.9, 2.5, 0x674335)
      block(id, -5.45, -2.9, 2.5, 1.05)
    } else if (id === 'conservatory') {
      for (const x of [-5.8, 5.8]) {
        table(group, x, 4.4, 3.25, 1.35, .65)
        block(id, x, 4.4, 3.25, 1.35)
        for (let i = -1; i <= 1; i++) plant(group, x + i, .74, 4.4, .95 + (i + 1) * .18)
        plant(group, x - .5, 0, -6.1, 1.95)
      }
      const northZ = northDoor ? -5.8 : -7.4
      for (const x of [-3.7, 3.7]) plant(group, x, 0, northZ, 1.7)
      table(group, -4.9, -2.65, 1.8, 1.4, .71)
      block(id, -4.9, -2.65, 1.8, 1.4)
      mesh(group, 0x9d8872, [.27, .19, .23], [-4.9, .93, -2.65], disc)
    } else {
      carpet(group, 0, .45, 2.5, 12.7, 0x72604e)
      for (const x of [-5.8, -3.4, 3.4, 5.8]) cabinet(group, x, -7.5, 1.85, false)
      for (const x of [-5.6, 5.5]) {
        box(group, oak, 1.36, .9, 1.12, x, .46, 4.9)
        box(group, brass, 1.37, .045, 1.13, x, .92, 4.9)
        block(id, x, 4.9, 1.4, 1.2)
      }
      table(group, 5.3, -3.7, 2, 1.1)
      lamp(group, 5.7, 1.02, -3.7)
      block(id, 5.3, -3.7, 2, 1.1)
    }
  }

  function kitchen(group: THREE.Group) {
    const steel = 0xa6b4b3
    const slate = 0x284344
    box(group, 0x637574, 17, .3, 17, 0, -.16, 0)
    box(group, 0x284144, 17, 3.6, .25, 0, 1.8, -8.47)
    const enclosure = new THREE.Group()
    enclosure.visible = false
    group.add(enclosure)
    cutawayWalls.push(enclosure)
    box(enclosure, 0x516561, 17, 3.84, .17, 0, 1.92, 8.46)
    for (const side of [-1, 1]) {
      box(enclosure, 0x516561, .18, 3.84, 17, side * 8.46, 1.92, 0)
      box(enclosure, steel, .205, .06, 16.9, side * 8.46, 3.51, 0)
    }
    for (let x = -7; x <= 7; x += 2) {
      box(group, 0xadbbb3, 1.9, 1.09, .17, x, 2.39, -8.25)
      box(group, steel, 1.88, .078, .1, x, 1.84, -8.12)
    }
    for (const side of [-1, 1]) {
      box(group, slate, 2.24, .94, 5.9, side * 6.7, .49, -5.1)
      box(group, steel, 2.36, .13, 6.03, side * 6.7, 1.02, -5.1)
      block('kitchen', side * 6.7, -5.1, 2.28, 5.9)
      for (const z of [-6.85, -5.54, -4.23, -2.92]) {
        box(group, steel, 2.25, .045, .035, side * 6.7, .83, z)
      }
    }
    box(group, steel, 1.95, 2.78, 1.24, -6.6, 1.39, 4.85)
    box(group, slate, .045, 2.65, 1.27, -6.6, 1.41, 4.85)
    box(group, darkOak, .075, .82, .06, -6.35, 1.46, 5.52)
    block('kitchen', -6.6, 4.85, 2, 1.3)
    box(group, 0x96a49d, 3.2, .14, 1.4, 0, 3.3, -4.25)
    box(group, 0xe2e4c2, 2.6, .07, .16, 0, 3.2, -3.84)
    box(group, slate, 3, .86, 1.18, -4.3, .44, 4.3)
    box(group, steel, 3.12, .12, 1.31, -4.3, .94, 4.3)
    block('kitchen', -4.3, 4.3, 3, 1.2)
    plant(group, -5.25, 1, 4.29, .65)
    for (let tile = -6; tile <= 6; tile += 2) {
      box(group, 0x526866, .021, .012, 16.9, tile, .007, 0)
      box(group, 0x526866, 16.9, .012, .021, 0, .009, tile)
    }
    const ceiling = new THREE.Group()
    ceiling.visible = false
    group.add(ceiling)
    ceilings.push(ceiling)
    box(ceiling, 0x667a77, 17, .15, 17, 0, 3.9, 0)
    for (const x of [-4.45, 0, 4.45]) {
      mesh(ceiling, steel, [.035, .61, .035], [x, 3.58, 2.35], disc)
      mesh(ceiling, slate, [.27, .18, .27], [x, 3.24, 2.35], disc)
      mesh(ceiling, 0xe2eed3, [.22, .042, .22], [x, 3.14, 2.35], disc, true)
    }
  }

  function studio(group: THREE.Group) {
    box(group, 0x26365c, 17, .3, 17, 0, -.16, 0)
    box(group, 0x18223e, 17, 4.25, .35, 0, 2.1, -8.45)
    mesh(group, 0x18253f, [6.85, .17, 4], [0, .09, -4.1], disc)
    mesh(group, 0x4a6caa, [6.95, .055, 4.06], [0, .033, -4.1], disc, true)
    for (const x of [-7.05, 7.05]) {
      box(group, 0x24213f, 1.35, 3.9, .52, x, 1.95, -7.8)
      for (const side of [-1, 1]) mesh(group, 0x789bff, [.085, 3.85, .11], [x + side * .44, 1.95, -7.44], undefined, true)
    }
    for (const side of [-1, 1]) {
      mesh(group, 0x416bc4, [.08, .035, 13.8], [side * 7.6, .025, .1], undefined, true)
      for (let z = -2.7; z < 7.4; z += 2.15) {
        box(group, 0x231f3e, 1.45, .26, 1.4, side * 7.25, .32, z)
        box(group, 0x473e68, 1.45, .75, .22, side * 7.25, .66, z + .56)
        block('quiz', side * 7.25, z, 1.47, 1.4)
      }
    }
    box(group, 0x343958, 9.8, 2.6, .28, 0, 2.52, -8.16)
    mesh(group, 0x314776, [9.48, 2.29, .32], [0, 2.52, -8.12], undefined, true)
  }

  return { mansion, kitchen, studio, obstacles, cutawayWalls, ceilings }
}

export function batchScenery(group: THREE.Group) {
  const batches = new Map<string, THREE.Mesh[]>()
  group.updateMatrix()
  for (const child of [...group.children]) {
    if (!(child instanceof THREE.Mesh)) {
      if (child instanceof THREE.Group) batchScenery(child)
      continue
    }
    if (Array.isArray(child.material)) continue
    const key = `${child.geometry.uuid}/${child.material.uuid}`
    const batch = batches.get(key) || []
    batch.push(child)
    batches.set(key, batch)
  }
  for (const batch of batches.values()) {
    if (batch.length < 2) continue
    const instances = new THREE.InstancedMesh(batch[0]!.geometry, batch[0]!.material, batch.length)
    for (const [index, item] of batch.entries()) {
      item.updateMatrix()
      instances.setMatrixAt(index, item.matrix)
      group.remove(item)
    }
    instances.computeBoundingSphere()
    group.add(instances)
  }
}
