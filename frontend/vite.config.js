import react from '@vitejs/plugin-react';
import { defineConfig } from 'vite';

export default defineConfig({
  plugins: [react()],
  // The API's CORS settings expect these ports, so fail rather than pick another.
  server: { port: 5173, strictPort: true },
  preview: { port: 4173, strictPort: true },
});
