import type { GameKey } from './useArcade'

export function useGameSound(game: GameKey) {
  const soundOn = ref(false)
  let context: AudioContext | undefined
  let volume: GainNode | undefined
  let rain: AudioBufferSourceNode | undefined
  let sequence: ReturnType<typeof setInterval> | undefined
  let requested = 0

  function stop() {
    clearInterval(sequence)
    rain?.stop()
    rain = undefined
    if (context && volume) {
      volume.gain.cancelScheduledValues(context.currentTime)
      volume.gain.setValueAtTime(0, context.currentTime)
    }
    soundOn.value = false
  }

  function note(frequency: number, start: number, duration: number, level: number, type: OscillatorType = 'sine') {
    if (!context || !volume) return
    const oscillator = context.createOscillator()
    const envelope = context.createGain()
    oscillator.type = type
    oscillator.frequency.value = frequency
    envelope.gain.setValueAtTime(0, start)
    envelope.gain.linearRampToValueAtTime(level, start + .025)
    envelope.gain.exponentialRampToValueAtTime(.001, start + duration)
    oscillator.connect(envelope).connect(volume)
    oscillator.start(start)
    oscillator.stop(start + duration)
  }

  function playRain(audio: AudioContext, output: GainNode) {
    const length = audio.sampleRate * 4
    const buffer = audio.createBuffer(1, length, audio.sampleRate)
    const samples = buffer.getChannelData(0)
    for (let i = 0; i < length; i++) samples[i] = (Math.random() * 2 - 1) * (.35 + Math.random() * .4)
    const filter = audio.createBiquadFilter()
    filter.type = 'lowpass'
    filter.frequency.value = 1100
    rain = audio.createBufferSource()
    rain.buffer = buffer
    rain.loop = true
    rain.connect(filter).connect(output)
    rain.start()
  }

  function playMusic(audio: AudioContext) {
    const studio = game === 'quiz'
    const melody = studio ? [261.63, 329.63, 392, 523.25, 440, 392, 329.63, 293.66] : [261.63, 329.63, 392, 493.88, 220, 261.63, 329.63, 392]
    const beatLength = studio ? .24 : .6
    let step = 0
    let next = audio.currentTime + .04
    const schedule = () => {
      if (next < audio.currentTime) next = audio.currentTime + .04
      while (next < audio.currentTime + .13) {
        note(melody[step % melody.length]!, next, studio ? .18 : 1.2, studio ? .14 : .10, studio ? 'triangle' : 'sine')
        if (studio && step % 2 === 0) note(step % 8 < 4 ? 130.81 : 110, next, .19, .18)
        next += beatLength
        step++
      }
    }
    schedule()
    sequence = setInterval(schedule, 65)
  }

  async function toggleSound() {
    const request = ++requested
    if (soundOn.value) { stop(); return }
    try {
      context ??= new AudioContext()
      if (!volume) {
        volume = context.createGain()
        volume.connect(context.destination)
      }
      await context.resume()
      if (request !== requested) return
      volume.gain.setValueAtTime(game === 'mystery' ? .16 : .34, context.currentTime)
      soundOn.value = true
      if (game === 'mystery') playRain(context, volume)
      else playMusic(context)
    } catch {
      stop()
    }
  }

  function cue() {
    if (soundOn.value && context) note(game === 'mystery' ? 380 : 660, context.currentTime, .12, .19, 'triangle')
  }

  onBeforeUnmount(() => { requested++; stop(); void context?.close() })
  return { soundOn, toggleSound, cue }
}
