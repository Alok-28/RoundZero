// Copies the Pyodide runtime (Python compiled to WebAssembly) into public/ so the coding round
// serves it from our own origin instead of a CDN. Runs before dev and build.
import { copyFileSync, existsSync, mkdirSync, readFileSync } from 'node:fs'
import { dirname, join } from 'node:path'
import { createRequire } from 'node:module'

const require = createRequire(import.meta.url)
const source = dirname(require.resolve('pyodide/package.json'))
const { version } = JSON.parse(readFileSync(join(source, 'package.json'), 'utf8'))
const target = join(import.meta.dirname, '..', 'public', 'pyodide', version)
const files = ['pyodide.mjs', 'pyodide.asm.js', 'pyodide.asm.wasm', 'python_stdlib.zip', 'pyodide-lock.json']

mkdirSync(target, { recursive: true })
for (const file of files) {
  const destination = join(target, file)
  if (!existsSync(destination)) copyFileSync(join(source, file), destination)
}
console.log(`Pyodide ${version} ready in public/pyodide/${version}`)
