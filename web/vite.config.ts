import { defineConfig, type Connect } from 'vite'
import react from '@vitejs/plugin-react'
import landing from './src/landing.json' with { type: 'json' }
import { createSample, validPlan } from './server/sample.ts'
import { standard } from './src/demo.ts'

const sample = createSample()
// One synchronous decision per request, shared by all tabs and roles on this server.
const count: Connect.NextHandleFunction = async (req, res) => {
  res.setHeader('Cache-Control', 'no-store')
  res.setHeader('Content-Type', 'application/json')
  try {
    if (
      req.method !== 'POST' ||
      req.headers['content-type'] !== 'application/json'
    )
      throw new Error()
    let body = ''
    for await (const chunk of req) {
      body += chunk
      if (body.length > 512) throw new Error()
    }
    const plan = JSON.parse(body)
    if (plan === 'change-recount') {
      res.end(JSON.stringify(sample.ask(standard, true)))
      return
    }
    if (!validPlan(plan)) throw new Error()
    res.end(JSON.stringify(sample.ask(plan)))
  } catch {
    res.statusCode = 400
    res.end('{}')
  }
}

export default defineConfig(({ mode }) => ({
  define: {
    __PUBLISHED__: JSON.stringify(mode === 'connected' ? landing.published : sample.published),
    __LANDING__:
      mode === 'connected' ? JSON.stringify(landing) : 'null',
  },
  server: {
    fs: {
      deny: [
        '.env',
        '.env.*',
        '*.{crt,pem}',
        '**/.git/**',
        '**/server/**',
        '**/tests/**',
        '**/vite.config.ts',
      ],
    },
  },
  plugins: [
    react(),
    {
      name: 'connected-entry',
      transformIndexHtml: {
        order: 'pre',
        handler(html) {
          return mode === 'connected'
            ? html.replace('/src/main.tsx', '/src/product.tsx')
            : html
        },
      },
    },
    {
      name: 'local-sample',
      configureServer(server) {
        server.middlewares.use('/sample/count', count)
      },
      configurePreviewServer(server) {
        server.middlewares.use('/sample/count', count)
      },
    },
  ],
}))
