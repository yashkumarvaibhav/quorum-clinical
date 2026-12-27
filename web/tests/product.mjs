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
    await admin
      .getByRole('banner')
      .getByRole('link', { name: 'Sign in' })
      .click()
    await signIn(admin, 'owner@example.test', readFileSync(0, 'utf8'))
    await admin.getByText(/Changes are simulated/).waitFor()
    const email = 'new@example.test'
    const invite = await admin.request.post(normal + 'admin/invite', {
      data: { email, role: 'researcher' },
    })
    assert.equal(invite.status(), 200)
    const password = randomBytes(20).toString('hex')
    await invited.goto(normal)
    await invited
      .getByRole('banner')
      .getByRole('link', { name: 'Sign in' })
      .click()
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
  for (const width of [1440, 360, 768, 390, 1920]) {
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
    const calls = []
    page.on('request', (req) => {
      if (req.method() === 'POST') calls.push(req.url())
    })
    await page.goto(url)
    await page.locator('.hero').waitFor()
    await check('home')
    await page.locator('#limit').press('ArrowRight')
    await page.locator('.limit.locked').waitFor()
    assert.equal(await page.locator('.limit .gold').count(), 0)
    await button(/Try 6.5/).click()
    await page.locator('.limit .total').waitFor()
    await button('Reset').click()
    await button('Change the second count').press('Enter')
    await page.getByText(/Counts disagree/).waitFor()
    await button('Restore the sample').press('Enter')
    await page.getByText('Count verified').waitFor()
    assert.deepEqual(calls, [])
    await page.locator('.marketing .button').click()
    await button(/Researcher/).click()
    if (width === 360 || width === 1440) {
      await button('Build a plan').press('Enter')
      const find = page.getByLabel('Find by name or code')
      for (const [term, expectedName] of [
        ['metformin', /All matching products/],
        ['type 2 diabetes', /^Type 2 diabetes/],
        ['hba1c', /^HbA1c/],
      ]) {
        await find.fill(term)
        const top = page.locator('.matches button').first()
        await top.waitFor()
        assert.match(await top.innerText(), expectedName)
        if (term === 'metformin')
          assert.match(
            await page.locator('.matches button').nth(1).innerText(),
            /Single product/,
          )
        await find.press('Enter')
        await page.locator('.matches').waitFor({ state: 'hidden' })
      }
      await page.getByLabel('Minimum age').fill('18')
      await page.getByLabel('Comparison').selectOption('>')
      await page.getByLabel('HbA1c threshold').fill('5.7')
      await page.getByLabel('HbA1c timing').selectOption('after')
    } else {
      await button(/How many adults with type 2 diabetes/).click()
      await button('Review plan').click()
    }
    await button('Run count').waitFor()
    await check('plan')
    await button('Run count').click()
    await page.locator('.total strong').waitFor()
    const total = Number(
      (await page.locator('.total strong').innerText()).replaceAll(',', ''),
    )
    if (expected) assert.equal(total, expected)
    const values = await page.locator('.checks strong').allInnerTexts()
    assert.deepEqual(values, [String(total), String(total)])
    assert.match(await page.locator('.limits').innerText(), /HbA1c.*held back/)
    assert.match(
      await page.locator('.definition').innerText(),
      /First prescription: metformin.*Age at first use: 18 or older.*Type 2 diabetes.*on a later calendar day/is,
    )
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
    await page.locator('.filter summary').click()
    await page.getByLabel('Include or exclude').selectOption('never')
    await page.locator('.applied').waitFor()
    assert.match(await page.locator('.applied').innerText(), /Never recorded/)
    await check('search')
    if (width === 360) {
      await page.getByLabel('Find by name or code').fill('asthma')
      await page.locator('.matches button').first().click()
      const asthma = page.getByRole('region', {
        name: 'Diagnosis Asthma',
        exact: true,
      })
      await asthma.locator('summary').click()
      await asthma.getByLabel(/At least/).fill('2')
      await asthma.getByText('Make this an alternative').click()
      await page
        .getByRole('heading', { name: 'At least one of these' })
        .waitFor()
      await check('alternative')
    }
    await leave()
    await button(/Privacy officer/).click()
    const latest = page
      .locator('.op-log article')
      .filter({ hasText: '5.8%' })
      .first()
    await latest.waitFor()
    assert.match(
      await latest.innerText(),
      /Demo researcher.*5.8%.*Too close.*Refused/is,
    )
    assert.match(
      await latest.locator('.comparison').innerText(),
      /Earlier question.*5.7%/s,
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
