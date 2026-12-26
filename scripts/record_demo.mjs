// Record the captioned walkthrough from the running app (Playwright stills joined with ffmpeg).
// Run from frontend/: PW_CHROME=/usr/bin/google-chrome node ../scripts/record_demo.mjs <base-url> <out.mp4>
import { execFileSync } from 'node:child_process'
import { mkdirSync, rmSync, writeFileSync } from 'node:fs'
import { createRequire } from 'node:module'
import { dirname, join, resolve } from 'node:path'
const { chromium } = createRequire(process.cwd() + '/')('@playwright/test')

const base = process.argv[2] ?? 'http://127.0.0.1:8518/roundrig/'
const out = resolve(process.argv[3] ?? 'RoundRig_Demo_Waqas_Ahmad.mp4')
const tmp = join(dirname(out), '_video_tmp')
rmSync(tmp, { recursive: true, force: true })
mkdirSync(tmp, { recursive: true })

const CAP = `([kind, title, sub]) => {
  let el = document.getElementById('cr-cap');
  if (!el) { el = document.createElement('div'); el.id = 'cr-cap'; document.body.appendChild(el); }
  if (kind === 'none') { el.style.display = 'none'; return; }
  if (kind === 'card') {
    el.style.cssText = 'display:flex;position:fixed;inset:0;z-index:99999;background:linear-gradient(135deg,#1d2732,#24435a 60%,#0b5f86);color:#fff;flex-direction:column;align-items:center;justify-content:center;text-align:center;padding:60px;font-family:Inter Variable,Inter,sans-serif';
    el.innerHTML = '<div style="font-family:Archivo Variable,sans-serif;font-size:56px;font-weight:700;margin-bottom:22px">' + title + '</div><div style="font-size:25px;line-height:1.5;max-width:1150px;opacity:.94">' + sub + '</div>';
  } else {
    el.style.cssText = 'display:block;position:fixed;left:50%;bottom:22px;transform:translateX(-50%);z-index:99999;width:1180px;background:rgba(29,39,50,.96);color:#fff;padding:16px 26px;border-radius:14px;font-family:Inter Variable,Inter,sans-serif;box-shadow:0 10px 30px rgba(0,0,0,.35)';
    el.innerHTML = '<div style="font-size:17px;font-weight:600;color:#ffb25c;margin-bottom:6px">' + title + '</div><div style="font-size:21px;line-height:1.45">' + sub + '</div>';
  }
}`

const browser = await chromium.launch({ executablePath: process.env.PW_CHROME, args: ['--lang=en-GB'], env: { ...process.env, LANGUAGE: 'en_GB', LANG: 'en_GB.UTF-8' } })
const page = await browser.newPage({ viewport: { width: 1440, height: 900 }, deviceScaleFactor: 1.5, locale: 'en-GB' })
const frames = []
async function snap(kind, title, sub, hold) {
  await page.evaluate(`(${CAP})(${JSON.stringify([kind, title, sub])})`)
  await page.waitForTimeout(500)
  const p = join(tmp, `f${String(frames.length).padStart(3, '0')}.png`)
  await page.screenshot({ path: p })
  await page.evaluate(`(${CAP})(["none"])`)
  frames.push([p, hold])
}
const scrollTo = async (y) => { await page.evaluate((v) => window.scrollTo(0, v), y); await page.waitForTimeout(700) }

const see = async (loc, y = 90) => { await loc.evaluate((e, o) => window.scrollTo(0, e.getBoundingClientRect().top + window.scrollY - o), y); await page.waitForTimeout(700) }

const go = async (hash) => { await page.goto(base + hash); await page.waitForTimeout(900); await page.evaluate(() => window.scrollTo(0, 0)) }
const run = async () => { const b = page.getByRole('button', { name: 'Run', exact: true }); await b.click(); await page.waitForTimeout(400); await b.waitFor({ timeout: 60000 }); await page.waitForTimeout(900) }
const slide = (name, v) => page.getByRole('slider', { name }).fill(String(v))
/** Film the moving picture for `sec` seconds: one still for every `step` seconds of real time. */
async function film(title, sub, sec, from) {
  await page.getByRole('slider', { name: 'Time in the run' }).fill(String(from))
  const play = page.getByRole('button', { name: 'Pause' })
  if (await play.count()) await play.click()
  await page.evaluate(`(${CAP})(${JSON.stringify(['bar', title, sub])})`)
  const at = page.getByRole('slider', { name: 'Time in the run' })
  for (let i = 0; i < sec * 5; i++) {
    await at.fill(String(from + Math.round(i * 0.8) / 2)); await page.waitForTimeout(90)
    const p = join(tmp, `f${String(frames.length).padStart(3, '0')}.png`)
    await page.screenshot({ path: p }); frames.push([p, 0.2])
  }
  await page.evaluate(`(${CAP})(["none"])`)
}
const ev = await (await page.request.get(base + 'api/evidence')).json()
const L = ev.learning, per = (s) => { const r = 1000 * s.crashes / s.entries; return r.toFixed(r < 1 ? 2 : 1) }
const by = (v) => ev.claims.filter((c) => c.verdict === v).length

await page.goto(base + '#/junction')
await page.getByTestId('result').getByRole('rowheader', { name: 'Crashes' }).waitFor({ timeout: 60000 })
await snap('card', 'RoundRig', 'Articulated trucks among human drivers at roundabouts, and where the simulation can be believed<br><br><span style="font-size:21px">A self-initiated demo by <b>Waqas Ahmad</b> for the University of Glasgow and ORI.AI KTP, ref 215115<br>Real driving recordings, road map and traffic counts. Research only, not for controlling real vehicles.</span>', 7)
await film('Every vehicle decides for itself', 'Blue cars and orange trucks share one learnt driver. Each one chooses when to go and when to give way.', 13, 10)
await see(page.getByTestId('result'), 150)
await snap('bar', 'Same traffic, two kinds of driver', 'The human model was fitted to 62 hours of drone recordings from seven real roundabouts. Both face the same arrivals.', 9)
await go('#/learning'); await page.getByTestId('scores').waitFor()
await snap('bar', `The learnt driver alone: ${per(L.learnt)} crashes per 1,000 entries`, `A fixed safety rule, separate from the network, brings that to ${per(L.guarded)}. Twelve test layouts, ${L.guarded.entries.toLocaleString('en-GB')} entries each.`, 12)
await see(page.getByTestId('courtesy'), 160)
await snap('bar', 'How much should it care about others?', 'Courtesy is a setting. The same network can be told to weigh the drivers behind it more or less.', 8)
await go('#/truck'); await page.getByTestId('clearance').waitFor()
await slide('Turn', 270); await page.waitForTimeout(900)
await snap('bar', 'The trailer cuts the corner', 'Tractor in blue, trailer in orange. Change the roundabout or the trailer and see the room that is left.', 9)
await see(page.getByTestId('field'), 190)
await snap('bar', 'Tested on a real truck', 'Trailer angle is within 1.3° on average in 15 field tests from TU Eindhoven that were held back. In reverse, trust ends after about two metres.', 11)
await go('#/port'); await page.getByTestId('port-result').waitFor({ timeout: 60000 })
await slide('Hour of the day', 15); await slide('Articulated trucks', 150); await run()
await film('Dock Gate 1, where the A14 meets the Port of Felixstowe', 'Real road layout and Department for Transport counts, driven in SUMO. The trailers use the tested model.', 14, 20)
await go('#/junction'); await page.getByTestId('result').getByRole('rowheader', { name: 'Crashes' }).waitFor({ timeout: 60000 })
await page.getByLabel('Scenario name').fill('Friday peak'); await page.getByRole('button', { name: 'Save scenario' }).click(); await page.getByText('Saved as version').waitFor()
await slide('Vehicles an hour on each arm', 450); await page.getByRole('button', { name: 'Save scenario' }).click(); await page.getByText('Saved as version 2').waitFor()
await page.getByRole('button', { name: 'Check it repeats' }).click(); await page.getByText('Two separate runs').waitFor({ timeout: 60000 })
await see(page.getByLabel('Scenario name'), 300)
await snap('bar', 'Scenarios have versions, and runs repeat exactly', 'Two separate runs give the same position for every vehicle at every moment.', 8)
await go('#/credibility'); await page.getByTestId('claims').waitFor()
await snap('bar', 'Where can this be believed?', `${by('yes')} claims hold, ${by('partly')} hold in part, ${by('no')} do not yet. The limits are in the code, so a worse result changes the verdict.`, 10)
await see(page.getByText('Delays and queues at Dock Gate 1'), 260)
await snap('bar', 'What it cannot do yet', 'Delays at Dock Gate 1 are not validated. That needs recordings from the site, which is what this project would collect.', 9)
await snap('card', 'github.com/malikwaqas077/roundrig', 'Python, PyTorch, SUMO, FastAPI, React, TypeScript<br>pytest, Playwright, Docker, CI<br><br><span style="font-size:21px">Live: waqas-thinkcentre-m91p.tail92ae0.ts.net/roundrig<br><br>Waqas Ahmad</span>', 6)
await browser.close()

const list = frames.map(([p, d]) => `file '${p}'\nduration ${d}`).join('\n') + `\nfile '${frames.at(-1)[0]}'\n`
writeFileSync(join(tmp, 'list.txt'), list)
execFileSync('ffmpeg', ['-y', '-loglevel', 'error', '-f', 'concat', '-safe', '0', '-i', join(tmp, 'list.txt'),
  '-vf', 'scale=1920:1200:flags=lanczos,format=yuv420p', '-r', '25', '-c:v', 'libx264', '-crf', '20', '-movflags', '+faststart', out])
rmSync(tmp, { recursive: true, force: true })
console.log('wrote', out, frames.reduce((a, [, d]) => a + d, 0), 's')
