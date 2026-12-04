export default defineNuxtConfig({
  ssr: false,
  telemetry: false,
  css: ['~/assets/arcade.css'],
  app: { head: { title: 'AI Arcade', meta: [{ name: 'theme-color', content: '#f97423' }] } },
})
