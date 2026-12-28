// Render the actual component at build time. The same entry bundle handles
// navigation and the interactive illustrations on all three installations.
import { readFile, writeFile } from 'node:fs/promises'
import { createElement } from 'react'
import { renderToStaticMarkup } from 'react-dom/server'
import { createServer } from 'vite'

const dest = '../quorum/static/'
const page = await readFile(dest + 'index.html', 'utf8')
const [link, path] = page.match(/<link rel="stylesheet" crossorigin href="([^"]+)">/)
const css = await readFile(dest + path.slice(1), 'utf8')
// Deliver the first viewport with its styles in one response. Defer the font.
const template = page.replace(link, () => '<style data-source="' + path + '">' + css + '</style>')
  .replace(/\s*<link\s+rel="preload"\s+as="font"[^>]+>/,'')
const server = await createServer({
  mode:'connected',
  appType:'custom',
  server:{middlewareMode:true,hmr:false,watch:null},
  optimizeDeps:{noDiscovery:true,include:[]},
})
try {
  const {default: Landing} = await server.ssrLoadModule('/src/Landing.tsx')
  for (const type of ['index', 'demo', 'invented']) {
    const demo = type !== 'index'
    const body = renderToStaticMarkup(createElement(Landing,{
      demo, shell:demo, generated: type === 'invented', enter:demo ? () => {} : undefined,
    }))
    const html = template.replace('<div id="root"></div>', () =>
      '<div id="root">' + body + '</div>')
    // Only a non-demo sign-in page needs the offline public example.
    const illustration = demo ? '' : await readFile('src/landing.json','utf8')
    const ready = demo ? html : html.replace('</head>', () =>
      '<script id="illustration" type="application/json">' + illustration.replaceAll('<','\\u003c') + '</script></head>')
    await writeFile(dest + type + '.html',ready)
  }
} finally {
  await server.close()
}
