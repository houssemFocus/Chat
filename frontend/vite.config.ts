import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

// Generate build timestamp for cache busting
const buildTimestamp = new Date().toISOString();

// https://vitejs.dev/config/
export default defineConfig({
  plugins: [react()],
  esbuild: {
    drop: ['console', 'debugger'],
  },

  // Build configuration for proper cache busting
  build: {
    // Use content hash in filenames for cache busting
    rollupOptions: {
      output: {
        // Use content hash for all chunks
        entryFileNames: 'assets/[name]-[hash].js',
        chunkFileNames: 'assets/[name]-[hash].js',
        assetFileNames: 'assets/[name]-[hash].[ext]',
      },
    },
    // Generate source maps for debugging
    sourcemap: false,
    // Ensure CSS is properly extracted
    cssCodeSplit: false, // Single CSS file to ensure all styles are bundled together
    // Minify for production
    minify: 'esbuild',
  },

  // Define build-time constants
  define: {
    __BUILD_TIMESTAMP__: JSON.stringify(buildTimestamp),
  },

  // CSS configuration
  css: {
    // Ensure CSS modules work correctly
    modules: {
      localsConvention: 'camelCase',
    },
  },

  server: {
    host: '0.0.0.0',  // Expose to network
    port: 5160,
    strictPort: false,
    proxy: {
      '/api': {
        target: 'http://localhost:11002',
        changeOrigin: true,
        secure: false,
        ws: true,
        timeout: 300000, // 5 minute timeout for long PDF processing
        // CRITICAL: Configure for SSE streaming without buffering
        configure: (proxy) => {
          proxy.on('proxyRes', (proxyRes) => {
            // Ensure streaming responses are not buffered
            proxyRes.headers['X-Accel-Buffering'] = 'no';
            proxyRes.headers['Cache-Control'] = 'no-cache';
          });
          proxy.on('error', (err, req, res) => {
            console.error('Proxy error:', err);
            // Check if res is a ServerResponse (has writeHead) and not a Socket
            if (res && 'writeHead' in res && !res.headersSent) {
              res.writeHead(502, { 'Content-Type': 'application/json' });
              res.end(JSON.stringify({ error: 'Backend connection failed' }));
            }
          });
        },
      },
    },
  },
})

