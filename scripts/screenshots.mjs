// Take one screenshot of each page. Run from frontend/: node ../scripts/screenshots.mjs <base-url> <folder> [width]
import { mkdirSync } from 'node:fs'
import { createRequire } from 'node:module'
const { chromium } = createRequire(process.cwd() + '/')('@playwright/test')
const [base, dir, width = '1440'] = process.argv.slice(2)
mkdirSync(dir, { recursive: true })
const b = await chromium.launch({ executablePath: process.env.PW_CHROME })
const p = await b.newPage({ viewport: { width: +width, height: 900 } })
p.on('console', (m) => m.type() === 'error' && console.log('console:', m.text()))
p.on('pageerror', (e) => console.log('error:', e.message))
for (const n of ['junction', 'port', 'truck', 'learning', 'scenarios', 'credibility']) {
  await p.goto(`${base}#/${n}`)
  await p.getByRole('heading', { level: 1 }).waitFor()
  if (n === 'junction') await p.getByTestId('result').waitFor({ timeout: 60000 })
  if (n === 'port') await p.getByTestId('port-result').waitFor({ timeout: 60000 })
  await p.waitForTimeout(n === 'junction' || n === 'port' ? 7000 : 1200)
  await p.screenshot({ path: `${dir}/${n}.png`, fullPage: true })
}
await b.close()
