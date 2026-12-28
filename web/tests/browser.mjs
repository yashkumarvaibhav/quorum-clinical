import { chromium } from 'playwright'
import assert from 'node:assert/strict'
import { mkdir } from 'node:fs/promises'
import { examples, ambiguous, refusal, standard } from '../src/demo.ts'
const origin = process.env.DEMO_URL || 'http://localhost:4198/'
const capture =
  process.argv.includes('--capture') || process.env.CAPTURE_SCREENS === '1'
const browser = await chromium.launch({ channel: 'chrome' })
const errors = []
async function check(width) {
  const height = width === 390 ? 844 : width === 1280 ? 800 : 1080
  const page = await browser.newPage({
    viewport: { width, height },
    reducedMotion: 'reduce',
  })
  page.setDefaultTimeout(12500)
  page.on('pageerror', (e) => errors.push(e.message))
  const dir = '../docs/design/screens'
  const selected = {
    360: {},
    390: { privacy: '.privacy', clarification: '.ask', proof: 'main.result' },
    1280: {
      landing: '.sky',
      disagreement: '.verify',
      row: '.strip',
      'data-manager': '.ops',
      'privacy-officer': '.ops',
      admin: '.ops',
      units: '.ops',
    },
    1920: { finding: '.finding' },
  }[width]
  if (capture) await mkdir(dir, { recursive: true })
  const shot = async (name) => {
    await page.evaluate(() => document.fonts.ready)
    assert.equal(
      await page.evaluate(() => document.documentElement.scrollWidth),
      width,
      name,
    )
    if (capture && selected[name]) {
      const clip = await page.locator(selected[name]).evaluate((el) => {
        const box = el.getBoundingClientRect()
        return {
          x: 0,
          y: Math.round(box.top + scrollY),
          width: innerWidth,
          height: Math.round(box.height),
        }
      })
      await page.screenshot({
        clip,
        fullPage: true,
        path: dir + '/' + name + '.jpg',
        quality: 84,
        animations: 'disabled',
      })
    }
  }
  const button = (name) => page.getByRole('button', { name, exact: true })
  const link = (name) => page.getByRole('link', { name, exact: true }).first()
  const wait = (selector) => page.locator(selector).first().waitFor()
  const see = (text) => page.getByText(text, { exact: true }).first().waitFor()
  const ask = async () => {
    await page.getByRole('button', { name: /Researcher/ }).click()
    await wait('textarea')
  }
  await page.goto(origin)
  await wait('.switcher')
  const canvas = page.locator('canvas[tabindex="0"]')
  await page.waitForFunction(
    () => document.querySelector('canvas').width !== 300,
  )
  await shot('landing')
  assert.equal(
    await page.locator('.switcher [aria-live]').innerText(),
    examples[0],
  )
  assert.ok(
    await page
      .locator('.finale h2')
      .evaluate((el) => parseFloat(getComputedStyle(el).fontSize) <= 72),
  )
  assert.match(
    await page.locator('.finding').innerText(),
    /data manager.*approve/s,
  )
  assert.ok(
    await page
      .locator('.paper dd')
      .nth(1)
      .evaluate((el) => {
        const range = new Range()
        range.selectNodeContents(el)
        return (
          Math.abs(
            range.getBoundingClientRect().left -
              el.previousElementSibling.getBoundingClientRect().left,
          ) < 1
        )
      }),
  )
  const plot = page.locator('canvas').first()
  const bytes = await plot.evaluate((c) => c.toDataURL())
  const box = await canvas.boundingBox()
  const x = box.x + box.width / 2,
    y = box.y + box.height / 2
  await page.mouse.move(x, y)
  await page.mouse.down()
  await page.mouse.move(x + 75, y - 30, { steps: 6 })
  await page.mouse.up()
  assert.ok(bytes !== (await plot.evaluate((c) => c.toDataURL())), 'rotation')
  await button('Next sample question').click()
  await see('How many adults started insulin?')
  await button('Ask').click()
  await shot('landing-drag-ask')
  await button('Next sample question').click()
  await see(refusal)
  await button('Count').click()
  const slider = page.locator('#limit')
  const checkPrivate = async () => {
    assert.doesNotMatch(await page.content(), /\b124\b/)
  }
  const requests = []
  page.on('request', (req) => {
    if (req.url().endsWith('/sample/count')) requests.push(req.postData())
  })
  const response = () =>
    page.waitForResponse((r) => r.url().endsWith('/sample/count'))
  await slider.evaluate((e) => e.scrollIntoView({ block: 'center' }))
  const bounds = await slider.boundingBox()
  const rangeX = (v) => bounds.x + 13 + ((bounds.width - 26) * (v - 50)) / 40
  await page.mouse.move(rangeX(57), bounds.y + 18)
  await page.mouse.down()
  await page.mouse.move(rangeX(72), bounds.y + 18, { steps: 5 })
  await page.mouse.move(rangeX(58), bounds.y + 18, { steps: 4 })
  assert.equal(requests.length, 0)
  assert.equal(await page.locator('.limit .total,.limit .gold').count(), 0)
  const first = response()
  await page.mouse.up()
  assert.deepEqual(await (await first).json(), { kind: 'withheld' })
  assert.equal(requests.length, 1)
  await wait('.locked')
  await checkPrivate()
  await shot('privacy')
  await button('Reset').click()
  await wait('.limit .total')
  assert.equal(await page.locator('.limit strong').innerText(), '128')
  await slider.focus()
  await page.keyboard.down('ArrowRight')
  assert.equal(requests.length, 2)
  await page.keyboard.up('ArrowRight')
  await wait('.locked')
  await checkPrivate()
  const locked = await page.locator('.dotgrid').innerHTML()
  await slider.press('End')
  await wait('.locked')
  assert.equal(await page.locator('.dotgrid').innerHTML(), locked)
  assert.equal(await page.locator('.gold,.limit .total,.pin i').count(), 0)
  for (const summary of await page.locator('.faq summary').all())
    await summary.click()
  await shot('landing-withheld-count-faq')
  await slider.press('ArrowLeft')
  await slider.press('ArrowLeft')
  await wait('.limit strong')
  assert.equal(await page.locator('.limit strong').innerText(), '10')
  await button('Reset').click()
  await button('Previous sample question').click()
  assert.equal(await slider.inputValue(), '57')
  await button('Change the second count').press('Enter')
  await wait('.equation .lucide-lock-keyhole')
  assert.doesNotMatch(await page.locator('.equation').innerText(), /\d/)
  await shot('disagreement')
  await button('Restore the sample').click()
  await wait('.equation .lucide-check')
  await page.locator('.track input').press('End')
  await see('Made-up ID')
  assert.doesNotMatch(await page.locator('.paper').innerText(), /Mira|demo-07/)
  await shot('row')
  await page.getByLabel('Copy command').click()
  await page
    .locator('.run [role="status"]')
    .filter({ hasText: /Copied|manually/ })
    .waitFor()
  await shot('finding')
  assert.match(await page.locator('.finding').innerText(), /12,773 sets of tests/)
  for (const role of [
    'Data manager',
    'Privacy officer',
    'Admin',
    'Researcher',
  ]) {
    await page
      .locator('.views')
      .getByRole('button', { name: new RegExp(role) })
      .press('Enter')
    assert.match(await page.locator('.desk').innerText(), new RegExp(role))
    await shot('preview-' + role)
  }
  await link('Sign in').click()
  await wait('.roles')
  await shot('signin')
  for (const role of ['Data manager', 'Privacy officer', 'Admin']) {
    await page.getByRole('button', { name: new RegExp(role) }).click()
    await see(role)
    await wait('.ops .op-heading')
    await shot(role.toLowerCase().replace(' ', '-'))
    if (role === 'Data manager') {
      await link('Unit review').click()
      await wait('.op-evidence')
      await shot('units')
    }
    await link('Sign out').click()
  }
  await ask()
  await shot('ask')
  await link('Earlier questions').click()
  await see('No earlier questions')
  await shot('history-empty')
  await button('New question').click()
  await button('Review plan').click()
  await shot('ask-required')
  const beforeNamed = requests.length
  await page.fill('textarea', 'Does Mira Example have diabetes?')
  await button('Review plan').press('Enter')
  await page.getByRole('alert').filter({ hasText: 'leave out names' }).waitFor()
  assert.equal(requests.length, beforeNamed)
  await page.fill('textarea', 'How many people took aspirin?')
  await button('Review plan').click()
  await wait('.issue')
  await shot('ask-unsupported')
  assert.match(await page.locator('.issue').innerText(), /understand the whole question/)
  await page.fill('textarea', ambiguous)
  await page.locator('textarea').press('Enter')
  await wait('.choices')
  await shot('clarification')
  await button('Above 6.5%').press('Enter')
  assert.equal(await page.getByLabel('HbA1c threshold').inputValue(), '6.5')
  assert.equal(
    await page.getByLabel('First prescription').inputValue(),
    'either',
  )
  await link('Edit question').click()
  await button('Build a plan').click()
  await wait('select')
  await shot('plan-manual')
  await page.getByLabel('Diagnosis', { exact: true }).selectOption('false')
  await page.getByLabel('First prescription').selectOption('either')
  await page.getByLabel('Lab result').selectOption('false')
  assert.ok(await button('Run count').isDisabled())
  await shot('plan-required')
  await link('Edit question').click()
  await button(examples[0]).click()
  await shot('ask-filled')
  await button('Review plan').click()
  await wait('select')
  await shot('plan')
  await page.route('**/sample/count', (route) => route.abort(), { times: 1 })
  await button('Run count').click()
  await button('Try again').click()
  await wait('.answer .total')
  assert.equal(await page.locator('.total strong').innerText(), '128')
  await shot('result')
  await page.locator('.answer summary').press('Enter')
  assert.match(await page.locator('.proof').innerText(), /160 lab results/)
  assert.match(await page.locator('pre').innerText(), /hba1c > 5.7/)
  await shot('proof')
  await button('Edit plan').click()
  await page.getByLabel('HbA1c threshold').fill('5.8')
  const refused = response()
  await button('Run count').click()
  assert.deepEqual(await (await refused).json(), { kind: 'withheld' })
  await wait('.answer .refusal')
  await checkPrivate()
  assert.equal(await page.locator('.proof,pre,.total,.definition').count(), 0)
  await link('Earlier questions').click()
  await wait('.entries')
  await checkPrivate()
  await page.locator('.entries button').first().click()
  await wait('.answer .refusal')
  await checkPrivate()
  await button('Edit plan').click()
  await page.getByLabel('Test timing').selectOption('same')
  await page.getByLabel('HbA1c threshold').fill('9')
  await shot('plan-edited')
  await button('Run count').click()
  await wait('.answer .refusal')
  assert.equal(await page.locator('.total,.definition').count(), 0)
  await shot('result-withheld')
  await link('Earlier questions').click()
  await wait('.entries')
  await shot('history')
  await page.locator('.entries button').last().click()
  await wait('.answer .total')
  await link('Sign out').click()
  await ask()
  await link('Earlier questions').click()
  await see('No earlier questions')
  await button('New question').click()
  await page.fill('textarea', examples[0].replace('5.7', '5.8'))
  await page.locator('textarea').press('Enter')
  await button('Run count').press('Enter')
  await wait('.answer .refusal')
  await checkPrivate()
  for (const screen of ['signin', 'ask', 'plan', 'result', 'history']) {
    for (const state of ['empty', 'loading', 'error']) {
      if (screen === 'history' && state === 'empty') continue
      const name = screen + '-' + state
      await page.goto(origin + '?simulate=' + name + '#signin')
      if (screen !== 'signin') {
        await page.getByRole('button', { name: /Researcher/ }).click()
        if (screen === 'history') await link('Earlier questions').click()
        if (screen === 'plan' || screen === 'result') {
          await button(examples[0]).click()
          await button('Review plan').click()
          if (screen === 'result') await button('Run count').click()
        }
      }
      await wait(
        'main.' +
          screen +
          ' .notice ' +
          (state === 'error' ? 'button' : state === 'loading' ? '.spin' : 'h1'),
      )
      await shot(name)
      if (state === 'error') {
        await button('Try again').click()
        await wait(
          {
            signin: '.roles',
            ask: 'textarea',
            plan: 'select',
            result: '.total',
            history: '.notice .text',
          }[screen],
        )
      }
    }
  }
  const bad = await page.request.post(origin + 'sample/count', {
    data: { ...standard, drug: 'unsupported' },
  })
  assert.equal(bad.status(), 400)
  await page.close()
  console.log(width, 'passed')
}
try {
  await Promise.all([360, 390, 1280, 1920].map(check))
  assert.deepEqual(errors, [])
} finally {
  await browser.close()
}
