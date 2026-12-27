import { readFileSync } from 'node:fs'
import { randomBytes } from 'node:crypto'
import { chromium } from 'playwright'
import assert from 'node:assert/strict'

// Run against an isolated, loaded demo server. No real accounts or data.
const browser = await chromium.launch({ channel: 'chrome' })
const url = process.env.PRODUCT_URL || 'http://127.0.0.1:4197/'
const expected = Number(process.env.EXPECT_RELEASE)
try {
  if (process.env.NORMAL_URL) {
    const normal = process.env.NORMAL_URL
    const admin = await browser.newPage()
    const invited = await browser.newPage({
      viewport: { width: 360, height: 800 },
    })
    async function signIn(page, email, password) {
      await page.getByLabel('Email').fill(email)
      await page.getByLabel('Password', { exact: true }).fill(password)
      await page.getByRole('button', { name: 'Sign in', exact: true }).click()
    }
    await admin.goto(normal)
    await signIn(admin, 'owner@example.test', readFileSync(0, 'utf8'))
    await admin.getByText(/Changes are simulated/).waitFor()
    const email = 'new@example.test'
    const invite = await admin.request.post(normal + 'admin/invite', {
      data: { email, role: 'researcher' },
    })
    assert.equal(invite.status(), 200)
    const password = randomBytes(20).toString('hex')
    await invited.goto(normal)
    await invited.getByText('Use an invitation').click()
    assert.equal(await invited.getByText(/Choose a demo role/).count(), 0)
    await invited
      .getByLabel('Invitation code')
      .fill((await invite.json()).invitation)
    await invited.getByLabel(/New password/).fill(password)
    await invited.getByText('Activate account').click()
    await invited.getByText(/Account activated/).waitFor()
    await signIn(invited, email, password)
    await invited.getByLabel('Research question').waitFor()
    assert.equal(
      (await invited.request.get(normal + 'decisions')).status(),
      403,
    )
    assert.equal(
      (
        await admin.request.post(normal + 'admin/block', {
          data: { email, blocked: true },
        })
      ).status(),
      200,
    )
    await invited.reload()
    await invited.getByLabel('Email').waitFor()
    await admin.close()
    await invited.close()
    console.log('Normal sign-in, activation, role denial and revocation passed')
  }
  for (const width of [1280, 360]) {
    const page = await browser.newPage({
      viewport: { width, height: 900 },
      reducedMotion: 'reduce',
    })
    page.setDefaultTimeout(7000)
    const errors = []
    page.on('pageerror', (e) => errors.push(e.message))
    const button = (name) => page.getByRole('button', { name })
    const check = async (label) => {
      assert(
        await page.evaluate(
          () => document.documentElement.scrollWidth <= innerWidth,
        ),
        label,
      )
      if (process.env.PRODUCT_SCREENS)
        await page.screenshot({
          path: process.env.PRODUCT_SCREENS + '/' + label + width + '.png',
          fullPage: true,
        })
    }
    const leave = async () => {
      await page.getByLabel('Sign out').click()
      await button(/Researcher/).waitFor()
    }
    await page.goto(url)
    await button(/Researcher/).click()
    await button(/How many adults with type 2 diabetes/).click()
    await button('Review plan').click()
    await button('Run count').waitFor()
    await check('plan')
    await button('Run count').click()
    await page.locator('.total strong').waitFor()
    const total = Number(
      (await page.locator('.total strong').innerText()).replaceAll(',', ''),
    )
    if (expected) assert.equal(total, expected)
    await check('released')
    await button('Edit plan').click()
    await page.getByLabel('HbA1c threshold').fill('5.8')
    await button('Run count').click()
    await page.getByText('Count withheld', { exact: true }).waitFor()
    assert.equal(await page.locator('.total').count(), 0)
    await page.getByText('Earlier questions', { exact: true }).click()
    await page.reload()
    await page.locator('.entries button').first().waitFor()
    assert.match(
      await page.locator('.entries button').first().innerText(),
      /5.8%.*Count withheld/s,
    )
    await page.getByRole('link', { name: 'Ask' }).click()
    await button('Build a plan').click()
    await page.getByLabel('Find by name or code').fill('insulin')
    await page.locator('.matches button').first().click()
    await page.getByLabel('Include or exclude').selectOption('never')
    await check('search')
    await leave()
    await button(/Privacy officer/).click()
    const latest = page.locator('.op-log article').first()
    await latest.waitFor()
    assert.match(
      await latest.innerText(),
      /Demo researcher.*5.8%.*Too close.*Refused/is,
    )
    await check('officer')
    await leave()
    for (const role of [/Data manager/, /Admin/]) {
      await button(role).click()
      await page.getByText(/Sample data · Changes are simulated/).waitFor()
      await leave()
    }
    assert.deepEqual(errors, [])
    console.log(
      width,
      'verified',
      total,
      'and refusal, history, officer, search and sample roles',
    )
    await page.close()
  }
} finally {
  await browser.close()
}
