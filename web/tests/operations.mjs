import { chromium } from 'playwright'
import assert from 'node:assert/strict'

const browser = await chromium.launch({ channel: 'chrome' })
const origin = process.env.DEMO_URL || 'http://localhost:4198/'
const errors = []
const screens = {
  'Data manager': ['loads', 'units', 'inputs'],
  'Privacy officer': ['decisions'],
  Admin: ['members', 'permissions'],
}

async function run(width) {
  const page = await browser.newPage({
    viewport: { width, height: 800 },
    reducedMotion: 'reduce',
  })
  page.on('pageerror', (err) => errors.push(err.message))
  page.setDefaultTimeout(8000)
  const at = (selector) => page.locator(selector)
  const button = (name) =>
    page.getByRole('button', { name, exact: typeof name === 'string' })
  const press = (locator) => locator.press('Enter')
  const visit = async (key) => {
    await press(at('nav a[href="#' + key + '"]'))
    await at('nav a[href="#' + key + '"][aria-current]').waitFor()
  }
  const enter = async (name) => {
    await press(button(new RegExp(name)))
    await at('.ops main').waitFor()
  }
  const signOut = () => press(page.getByLabel('Sign out'))
  const layout = async (name) => {
    await page.evaluate(() => document.fonts.ready)
    const over = await page.evaluate(() =>
      [
        ...document.querySelectorAll(
          'body, .ops, main, .op-box, dialog, .op-grid, .op-tools, .op-member, .op-line, .op-positions',
        ),
      ]
        .filter((e) => e.scrollWidth > e.clientWidth + 1)
        .map((e) => e.className || e.tagName),
    )
    assert.deepEqual(over, [], width + ' ' + name + ' overflow: ' + over)
    if (process.env.REVIEW_SHOTS && [360,1280].includes(width) && ['loads','decisions'].includes(name))
      await page.screenshot({path:process.env.REVIEW_SHOTS+'/'+name+width+'.png',fullPage:true})
  }
  await page.goto(origin + '#signin')
  await enter('Data manager')
  await layout('loads')
  const load = page.getByLabel('Load · Your local time')
  await load.selectOption('1')
  assert.doesNotMatch(await at('main').innerText(), /Protein units v1/)
  for (const file of [
    'patients',
    'conditions',
    'medications',
    'observations',
  ]) {
    await press(button(new RegExp('^' + file + '\\.csv')))
    assert.equal(await at('#file-title').innerText(), file + '.csv')
    await layout(file)
    if (width <= 700) await press(button('Back to files'))
  }
  await visit('inputs')
  assert.equal(await at('.op-case').count(), 5)
  await layout('inputs')
  await press(page.getByText('See file report').nth(1))
  await at('#file-title').waitFor()
  assert.equal(await at('#file-title').innerText(), 'medications.csv')
  assert.equal(await load.inputValue(), '1')
  await load.selectOption('0')
  await press(button(/^observations/))
  const rows = button(/Protein units v1/)
  await press(rows)
  await layout('rows')
  assert.equal(await at('.op-positions span').count(), 10)
  assert.doesNotMatch(
    await at('dialog').innerText(),
    /example.org|Sample Lane|Mira|demo-07|[0-9]{4}-[0-9]{2}-[0-9]{2}/,
  )
  await press(button('Next rows'))
  await press(button('Previous rows'))
  await page.getByLabel('Row page').fill('2555')
  await press(button('Go'))
  assert.equal(await at('.op-positions span').count(), 6)
  assert.ok(await button('Next rows').isDisabled())
  await page.keyboard.press('Escape')
  await at('dialog').waitFor({ state: 'detached' })
  assert.ok(await rows.evaluate((el) => el === document.activeElement))
  await press(page.getByText('Review unit evidence'))
  await at('.op-action').waitFor()
  await layout('units')
  assert.match(await at('figure').innerText(), /65\.28[\s\S]+0\.67/)
  await press(button('Approve correction'))
  await layout('confirmation')
  await press(button('Cancel'))
  await press(button('Approve correction'))
  await press(button('Confirm approval'))
  await page.getByText('Approved by Data manager').waitFor()
  assert(await at('.op-action [role=status]').evaluate(el => el === document.activeElement))
  await visit('loads')
  await page.getByText('View approved correction').waitFor()
  await visit('units')
  assert.equal(await button('Approve correction').count(), 0)
  await signOut()

  await enter('Privacy officer')
  await layout('decisions')
  await press(button('Refused'))
  assert.equal(await at('article').count(), 3)
  const log = await at('main').innerText()
  assert.match(log, /1 patient different from an earlier answer/)
  assert.match(log, /Earlier answer.*Riya Shah/)
  assert.doesNotMatch(
    await at('main').innerHTML(),
    /\b124\b|data-count|data-result|Mira Example/,
  )
  await page.getByLabel('Requester').selectOption('Riya Shah')
  await press(button('Clear filters'))
  await page.getByRole('searchbox').fill('named')
  assert.equal(await at('article').count(), 1)
  await page.getByRole('searchbox').fill('')
  await press(button('Answered'))
  assert.equal(await at('article').count(), 4)
  await signOut()

  await enter('Admin')
  await layout('members')
  await press(button('Invite member'))
  await layout('invite')
  const email = page.getByLabel('Email address')
  await email.fill('RIYA@example.org')
  await press(button('Invite'))
  await page.getByRole('alert').waitFor()
  await email.fill('teammate@example.org')
  await page
    .getByRole('combobox', { name: 'Role', exact: true })
    .selectOption('manager')
  await press(button('Invite'))
  await page.getByText('teammate@example.org', { exact: true }).waitFor()
  const manage = button('Manage riya@example.org')
  await press(manage)
  await layout('manage')
  await page
    .getByRole('combobox', { name: 'Role', exact: true })
    .selectOption('officer')
  await press(button('Save role'))
  const member = at('.op-member').filter({ has: manage })
  assert.match(await member.innerText(), /Privacy officer/)
  await press(manage)
  await press(button('Block access'))
  await press(button('Confirm block'))
  assert.match(await member.innerText(), /Blocked/)
  await press(manage)
  await press(button('Restore access'))
  await press(button('Confirm restore'))
  assert.match(await member.innerText(), /Active/)
  await page.getByRole('searchbox').fill('teammate')
  await visit('permissions')
  assert.equal(await at('.op-permissions').count(), 4)
  await layout('permissions')
  await visit('members')
  assert.equal(await page.getByRole('searchbox').inputValue(), 'teammate')
  assert.equal(await at('.op-member').count(), 1)
  await layout('filtered')
  if (width === 360) {
    for (const [role, pages] of Object.entries({
      ...screens,
      Home: ['landing'],
    })) {
      for (const key of pages) {
        for (const mode of ['empty', 'loading', 'error']) {
          await page.goto(
            origin +
              '?simulate=' +
              key +
              '-' +
              mode +
              (role === 'Home' ? '' : '#signin'),
          )
          if (role !== 'Home') {
            await enter(role)
            if (key !== pages[0]) await visit(key)
          }
          await at('.op-empty').waitFor()
          await layout(key + ' ' + mode)
          await press(at('.op-empty button'))
          await at(role === 'Home' ? '.sky' : '.op-heading').waitFor()
        }
      }
    }
  }
  await page.close()
  console.log(width, 'role workflows passed')
}

try {
  for (const width of [360, 700, 768, 1024, 1280, 1920]) await run(width)
  assert.deepEqual(errors, [])
} finally {
  await browser.close()
}
