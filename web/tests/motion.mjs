import { chromium } from 'playwright'
import assert from 'node:assert/strict'
const browser = await chromium.launch({ channel: 'chrome' })
try {
  const page = await browser.newPage({ viewport: { width: 390, height: 844 } })
  const dots = page.locator('canvas').last()
  const pixels = () => dots.evaluate((c) => c.toDataURL())
  await page.goto(process.env.DEMO_URL || 'http://localhost:4198/')
  await page.waitForFunction(
    () =>
      document.querySelector('canvas')?.width !== 300 &&
      document.querySelector('.pin'),
  )
  const first = await pixels()
  await page.waitForTimeout(1350)
  const gathered = await pixels()
  assert.notEqual(first, gathered)
  await page.getByRole('button', { name: 'Previous sample question' }).click()
  await page.waitForTimeout(500)
  const moving = await pixels()
  await page.waitForTimeout(900)
  const dispersed = await pixels()
  assert.notEqual(dispersed, moving)
  await page.emulateMedia({ reducedMotion: 'reduce' })
  await page.getByRole('button', { name: 'Next sample question' }).click()
  await page.waitForTimeout(100)
  assert.ok(
    (await pixels()) === gathered,
    'reduced motion must show the settled count',
  )
  await dots.press('ArrowRight')
  assert.notEqual(await pixels(), gathered)
  console.log('Gather, disperse, reduced motion and arrow rotation passed')
} finally {
  await browser.close()
}
