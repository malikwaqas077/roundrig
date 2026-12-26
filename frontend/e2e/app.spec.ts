import AxeBuilder from '@axe-core/playwright'
import { expect, test, type Page } from '@playwright/test'

const open = async (page: Page, p: string) => { await page.goto(`./#/${p}`); await expect(page.getByRole('heading', { level: 1 })).toBeVisible() }
const slide = async (page: Page, name: string | RegExp, value: number) => { await page.getByRole('slider', { name }).fill(String(value)) }

test('learnt and human drivers face the same traffic, and the run repeats', async ({ page }) => {
  await open(page, 'junction')
  const result = page.getByTestId('result')
  await expect(result).toContainText('Crashes', { timeout: 40_000 })
  await page.getByRole('button', { name: 'Human model' }).click()
  await expect(page.getByRole('button', { name: 'Human model' })).toHaveAttribute('aria-pressed', 'true')
  await slide(page, 'Articulated trucks', 50)
  await page.getByLabel('Random seed').fill('4242')
  await page.getByRole('button', { name: 'Run', exact: true }).click()
  await expect(page.getByRole('button', { name: 'Run', exact: true })).toBeEnabled({ timeout: 40_000 })
  await page.getByRole('button', { name: 'Check it repeats' }).click()
  await expect(page.getByText('Two separate runs gave the same output')).toBeVisible({ timeout: 40_000 })
})

test('a changed scenario becomes a new version, and the old one can be opened', async ({ page }) => {
  await open(page, 'junction')
  await expect(page.getByTestId('result')).toContainText('Crashes', { timeout: 40_000 })
  await page.getByLabel('Scenario name').fill('Friday peak')
  await page.getByRole('button', { name: 'Save scenario' }).click()
  await expect(page.getByText('Saved as version 1.')).toBeVisible()
  await page.getByRole('button', { name: 'Save scenario' }).click()
  await expect(page.getByText('Nothing changed since version 1')).toBeVisible()
  await slide(page, 'Vehicles an hour on each arm', 500)
  await page.getByRole('button', { name: 'Save scenario' }).click()
  await expect(page.getByText('Saved as version 2.')).toBeVisible()
  await open(page, 'scenarios')
  await expect(page.getByTestId('scenarios')).toContainText('350')
  await page.getByRole('button', { name: 'Open version 1' }).click()
  await expect(page.getByRole('slider', { name: 'Vehicles an hour on each arm' })).toHaveValue('350')
})

test('Dock Gate 1 runs for a chosen hour', async ({ page }) => {
  await open(page, 'port')
  await expect(page.getByTestId('port-result')).toContainText('Truck delay', { timeout: 40_000 })
  await slide(page, 'Hour of the day', 15)
  await slide(page, 'Articulated trucks', 200)
  await page.getByRole('button', { name: 'Run', exact: true }).click()
  await expect(page.getByRole('heading', { name: /^15:00, \d+ vehicles/ })).toBeVisible({ timeout: 40_000 })
})

test('a longer trailer leaves less room', async ({ page }) => {
  await open(page, 'truck')
  const box = page.getByTestId('clearance')
  await expect(box).toContainText('Trailer clears the island')
  await slide(page, 'Turn', 270)
  await slide(page, 'Central island diameter', 21)
  await slide(page, 'Trailer, kingpin to axles', 10)
  await expect(box).toContainText(/Less than the 1 m margin|runs over the island/)
  await expect(page.getByTestId('field')).toContainText('1.3°')
})

test('credibility shows failures as well as successes', async ({ page }) => {
  await open(page, 'credibility')
  await expect(page.getByTestId('claims').getByRole('listitem')).toHaveCount(10)
  await expect(page.getByTestId('claims')).toContainText('Not credible yet')
  await open(page, 'learning')
  await expect(page.getByTestId('scores')).toContainText('Human model')
})

test('a server failure is explained', async ({ page }) => {
  await page.route('**/api/runs', (r) => (r.request().method() === 'POST' ? r.fulfill({ status: 503, contentType: 'application/json', body: '{"detail":"The simulator is busy. Please try again in a minute."}' }) : r.continue()))
  await open(page, 'junction')
  await expect(page.getByRole('alert')).toContainText('The simulator is busy')
})

for (const p of ['junction', 'port', 'truck', 'learning', 'scenarios', 'credibility'])
  test(`${p}: no accessibility faults, and fits a phone`, async ({ page }) => {
    await page.emulateMedia({ reducedMotion: 'reduce' })
    await open(page, p)
    if (p === 'junction' || p === 'port') await expect(page.getByTestId(p === 'port' ? 'port-result' : 'result')).toContainText(/\d/, { timeout: 40_000 })
    else await page.waitForLoadState('networkidle')
    expect((await new AxeBuilder({ page }).analyze()).violations.map((v) => `${v.id}: ${v.nodes[0].target}`)).toEqual([])
    await page.setViewportSize({ width: 390, height: 844 })
    await expect.poll(() => page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth)).toBeLessThanOrEqual(0) // charts resize a moment later
  })
