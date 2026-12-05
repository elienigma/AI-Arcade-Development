export const ROOM_EDGE = 8.5
export const DOOR_HALF_WIDTH = 1.48

export const mansionRooms = {
  foyer: { x: 0, z: 0, doors: { library: [1, 0], conservatory: [0, -1] } },
  library: { x: 17, z: 0, doors: { foyer: [-1, 0], service_hall: [0, -1] } },
  conservatory: { x: 0, z: -17, doors: { foyer: [0, 1], service_hall: [1, 0] } },
  service_hall: { x: 17, z: -17, doors: { conservatory: [-1, 0], library: [0, 1] } },
} as const

export type MansionRoom = keyof typeof mansionRooms

export function isMansionRoom(zone: string): zone is MansionRoom {
  return Object.hasOwn(mansionRooms, zone)
}

export function mansionDoors(zone: string) {
  return isMansionRoom(zone)
    ? Object.entries(mansionRooms[zone].doors).map(([id, [x, z]]) => ({ id, x, z }))
    : []
}

export const mansionSuspects: Record<string, { room: MansionRoom; x: number; z: number }> = {
  mara: { room: 'conservatory', x: 4.9, z: -3.2 },
  rowan: { room: 'library', x: 4.8, z: -3.7 },
  iris: { room: 'foyer', x: -4.8, z: -3.8 },
  owen: { room: 'service_hall', x: -4.7, z: -3.4 },
  ada: { room: 'library', x: -4.8, z: 2.8 },
}
