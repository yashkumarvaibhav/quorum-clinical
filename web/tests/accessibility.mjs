// Lighthouse snapshots keep the same in-memory session across the researcher flow.
import puppeteer from 'puppeteer-core'
import { snapshot } from 'lighthouse'
import assert from 'node:assert/strict'
const browser = await puppeteer.launch({
  executablePath: process.env.CHROME_PATH || '/usr/bin/google-chrome',
})
try {
  const page = await browser.newPage()
  await page.setViewport({
    width: 390,
    height: 844,
    isMobile: true,
    hasTouch: true,
  })
  await page.emulateMediaFeatures([
    { name: 'prefers-reduced-motion', value: 'reduce' },
  ])
  await page.goto(
    (process.env.DEMO_URL || 'http://localhost:4198/') + '#signin',
  )
  async function check(name, selector) {
    await page.waitForSelector(selector)
    const { lhr } = await snapshot(page, {
      flags: { onlyCategories: ['accessibility'], logLevel: 'error' },
    })
    const category = lhr.categories.accessibility
    console.log(
      name,
      Math.round(category.score * 100),
      category.auditRefs
        .filter(({ id }) => lhr.audits[id].score === 0)
        .map(({ id }) => id),
    )
    assert.ok(category.score >= 0.95)
  }
  const click = async (selector) => {
    await page.waitForSelector(selector)
    await page.click(selector)
  }
  await click('.roles button')
  await check('Ask', 'textarea')
  await click('.examples button')
  await click('.composer .button')
  await check('Plan', 'select')
  await click('.panel .button')
  await check('Count', '.answer .total')
  await click('.answer .button')
  await click('input[aria-label="HbA1c threshold"]')
  await page.keyboard.down('Control')
  await page.keyboard.press('a')
  await page.keyboard.up('Control')
  await page.keyboard.type('9')
  await click('.panel .button')
  await check('Refusal', '.answer .refusal')
  await click('nav a[href="#history"]')
  await check('History', '.entries')
  for (const [index, screens] of [
    [2, ['loads', 'units', 'inputs']],
    [3, ['decisions']],
    [4, ['members', 'permissions']],
  ]) {
    await click('.identity a')
    await click('.roles button:nth-of-type(' + index + ')')
    for (const screen of screens) {
      const selector = 'nav a[href="#' + screen + '"]'
      await click(selector)
      await check(screen, selector + '[aria-current]')
    }
  }
} finally {
  await browser.close()
}
