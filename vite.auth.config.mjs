import { defineConfig } from 'vite'

export default defineConfig({
  build: {
    outDir: 'out/auth',
    lib: { entry: 'src/browser-login.ts', name: 'GhostDeskLogin', formats: ['iife'], fileName: () => 'login.js' }
  }
})
