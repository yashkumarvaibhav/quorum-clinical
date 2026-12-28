import { readFileSync } from 'node:fs'
import { randomBytes } from 'node:crypto'
import { chromium } from 'playwright'
import assert from 'node:assert/strict'

// Run against an isolated, loaded demo server. No real accounts or data.
const browser = await chromium.launch({ channel: 'chrome', env: {...process.env,TMPDIR:process.env.CHROME_TEMP || process.env.TMPDIR} })
const url = process.env.PRODUCT_URL || 'http://127.0.0.1:4197/'
const expected = Number(process.env.EXPECT_RELEASE)
try {
  if (process.env.LIMIT_FIXTURE) {
    for (const [timezoneId, expected] of [['Asia/Kolkata', /5:30:00 AM/], ['America/Los_Angeles', /4:00:00 PM/]]) {
      const limited = await browser.newPage({timezoneId, locale:'en-US', viewport:{width:360,height:800}})
      await limited.route(url + 'limited', route => route.fulfill(JSON.parse(process.env.LIMIT_FIXTURE)))
      await limited.goto(url)
      await limited.goto(url + 'limited')
      assert.match(await limited.locator('time').innerText(), expected)
      assert(await limited.evaluate(() => document.documentElement.scrollWidth <= innerWidth))
      if (process.env.REVIEW_SHOTS)
        await limited.screenshot({path: process.env.REVIEW_SHOTS + '/limit-' + timezoneId.split('/')[1] + '.png'})
      await limited.getByText('Previous page').click()
      await limited.waitForURL(url)
      await limited.goto(url + 'limited')
      await limited.getByText('Back to Quorum').click()
      await limited.waitForURL(url)
      await limited.close()
    }
  }
  if (process.env.NORMAL_URL) {
    const normal = process.env.NORMAL_URL
    const admin = await browser.newPage()
    const invited = await browser.newPage({
      viewport: { width: 360, height: 800 },
      hasTouch: true,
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
    admin.setDefaultTimeout(10000)
    invited.setDefaultTimeout(10000)
    await admin.getByText('owner@example.test', { exact: true }).waitFor()
    const email = 'new@example.test'
    const adminButton = (name) =>
      admin.getByRole('button', { name, exact: true })
    await adminButton('Invite member').click()
    await admin.getByLabel('Email address').fill(email)
    await adminButton('Invite').click()
    const code = await admin.getByLabel('Invitation code').inputValue()
    await adminButton('Done').click()
    const password = randomBytes(20).toString('hex')
    await invited.goto(normal)
    await invited
      .getByRole('banner')
      .getByRole('link', { name: 'Sign in' })
      .click()
    await invited.getByText('Use an invitation').click()
    assert.equal(await invited.getByText(/Choose a demo role/).count(), 0)
    await invited.getByLabel('Invitation code').fill(code)
    await invited.getByLabel(/New password/).fill(password)
    await invited.getByText('Activate account').click()
    await invited.getByText(/Account activated/).waitFor()
    await signIn(invited, email, password)
    await invited.getByLabel('Research question').waitFor()
    assert.equal(
      (await invited.request.get(normal + 'decisions')).status(),
      403,
    )
    async function inspectReview(name) {
      for (const width of [360, 1440]) {
        await invited.setViewportSize({width, height:width === 360 ? 800 : 960})
        await invited.evaluate(() => document.fonts.ready)
        assert.equal(await invited.evaluate(() => document.documentElement.scrollWidth <= innerWidth),true)
        const heading = await invited.locator('main h1').boundingBox()
        const question = invited.locator('#source-question')
        if (await question.count()) {
          const box = await question.boundingBox()
          assert.ok(heading.y - box.y - box.height >= 16)
        }
        assert.equal(await invited.locator('main.plan .ribbon, main.draft .ribbon').count(),0)
        if (process.env.REVIEW_SHOTS) {
          await invited.screenshot({path:process.env.REVIEW_SHOTS + '/' + name + '-' + width + '.png', fullPage:true, animations:'disabled'})
        }
      }
      await invited.setViewportSize({width:360,height:800})
    }
    const ask = invited.getByLabel('Research question')
    const reviewPlan = invited.getByRole('button', { name: 'Review plan' })
    const runCount = invited.getByRole('button', { name: 'Run count' })
    const history = async () =>
      (await (await invited.request.get(normal + 'history')).json()).items
    const counts = []
    invited.on('request', (request) => {
      if (new URL(request.url()).pathname === '/questions') counts.push(request)
    })
    const destination=invited.locator('.ai-route')
    await destination.getByText('Outside · OpenAI').waitFor()
    assert.ok((await destination.boundingBox()).height < 38)
    await destination.locator('summary').click()
    await destination.getByText(/copy of what it sends to AI expires within 7 days/).waitFor()
    await destination.getByText(/Only checked words/).waitFor()
    await inspectReview('destination')
    await destination.locator('summary').click()
    await inspectReview('empty')
    await ask.fill('women with arthritis and lung cancer')
    await reviewPlan.click()
    await invited.getByRole('button', {name:'women with knee osteoarthritis and lung cancer'}).tap()
    await invited.getByRole('button', {name:'women with knee osteoarthritis and small cell lung cancer', exact:true}).waitFor()
    assert.equal(await ask.inputValue(), 'women with knee osteoarthritis and lung cancer')
    assert.equal(await runCount.count(),0)
    await ask.fill('patients with dengue')
    await reviewPlan.click()
    await invited.getByText(/No matching entry for that wording/).waitFor()
    assert.equal(await runCount.count(),0)
    await ask.fill('women with BP above 155 twice')
    await reviewPlan.click()
    await invited.getByText(/Which blood pressure reading/).waitFor()
    await inspectReview('definitions')
    assert.equal(await runCount.count(),0)
    await invited.getByRole('button',{name:'women with systolic blood pressure above 155 twice'}).tap()
    await runCount.waitFor()
    await invited.getByText(/same day can count separately/).waitFor()
    await invited.getByRole('link',{name:'New question'}).click()
    await ask.fill('asthma except women')
    await reviewPlan.click()
    await invited.getByText(/Which recorded sex should I include/).waitFor()
    assert.equal(await runCount.count(),0)
    await invited.getByRole('link',{name:'Revise the question'}).click()
    await ask.fill('Count folks with gout')
    await reviewPlan.click()
    await invited.locator('.word-choice strong').waitFor()
    assert.equal(await invited.locator('.word-choice strong').innerText(),'Count people with gout')
    await invited.getByRole('button',{name:'Use corrected wording'}).tap()
    await runCount.waitFor()
    await invited.getByRole('link',{name:'New question'}).click()
    await ask.fill('Count people named Example')
    await reviewPlan.click()
    await invited.getByText(/looks personal/).waitFor()
    await inspectReview('private')
    await ask.fill('Count women with hyperquoric')
    await reviewPlan.click()
    await invited.getByText(/Unrecognized wording · hyperquoric/).waitFor()
    await inspectReview('unknown-no-match')
    let release
    const gate = new Promise(resolve => { release = resolve })
    await invited.route('**/drafts', async route => {
      await gate
      await route.continue()
    }, {times:1})
    await ask.fill('Count patients named Example')
    await reviewPlan.click()
    await invited.getByText('Thinking…').waitFor()
    assert.equal(await ask.inputValue(), 'Count patients named Example')
    assert.equal(await ask.getAttribute('readonly'), '')
    await inspectReview('loading')
    release()
    await invited.getByText(/looks personal/).waitFor()
    await ask.fill('Count people with goutt')
    await reviewPlan.tap()
    await invited.getByText(/Unrecognized wording · goutt/).waitFor()
    await inspectReview('unknown')
    await invited.getByRole('button',{name:'Use corrected wording'}).tap()
    await runCount.waitFor()
    await invited.getByRole('link',{name:'New question'}).click()
    let finishStep
    const delay = new Promise(resolve => { finishStep = resolve })
    await invited.route('**/drafts/*/step', async route => {
      await delay
      await route.continue()
    }, {times:1})
    await ask.fill('Count women with asthma')
    const composer = await ask.elementHandle()
    const step = invited.waitForRequest('**/drafts/*/step')
    await reviewPlan.tap()
    await step
    await invited.locator('main.ask .composer .thinking').waitFor()
    assert(await composer.evaluate(el => el.isConnected && el.readOnly))
    assert.equal(await ask.inputValue(), 'Count women with asthma')
    assert.equal(await invited.locator('.thinking svg').evaluate(el => getComputedStyle(el).animationName), 'spin')
    await invited.emulateMedia({reducedMotion:'reduce'})
    assert.equal(await invited.locator('.thinking svg').evaluate(el => getComputedStyle(el).animationName), 'none')
    await ask.press('Enter')
    assert.equal(await runCount.count(),0)
    finishStep()
    const approve=invited.getByRole('button',{name:'Confirm these filters'})
    await approve.waitFor()
    assert.equal(await runCount.count(),0)
    await invited.reload()
    await approve.waitFor()
    await inspectReview('conflict')
    await approve.tap()
    await invited.getByRole('heading',{name:/Confirmed · Review/}).waitFor()
    await runCount.waitFor()
    await inspectReview('confirmed')
    assert.equal(counts.length,0)
    await invited.getByRole('link',{name:'New question'}).click()
    await ask.fill('Count women with HbA1c on file')
    await reviewPlan.click()
    await invited.getByLabel(/Which test results/).waitFor()
    await inspectReview('ask-back')
    await invited.getByLabel(/Which test results/).fill('Latest only qzorvik')
    await invited.getByRole('button',{name:'Continue'}).click()
    await invited.getByText(/qzorvik/).first().waitFor()
    await inspectReview('unknown-reply')
    await invited.getByLabel(/Please rephrase|Did you mean/).fill('Latest only')
    await invited.getByRole('button',{name:'Continue'}).click()
    await runCount.waitFor()
    await inspectReview('answered')
    await invited.getByRole('link',{name:'New question'}).click()
    await ask.fill('How many diabetics have a high HbA1c?')
    await reviewPlan.click()
    await invited.getByLabel(/Which test/).waitFor()
    await invited.reload()
    await invited
      .getByLabel(/Which test/)
      .fill('Type 2 diabetes and above 6 percent')
    await invited.getByRole('button', { name: 'Continue' }).click()
    await invited.getByText(/Matched Type 2 diabetes/i).waitFor()
    await runCount.waitFor()
    await invited.reload()
    await runCount.waitFor()
    const wording = (name) => invited.getByRole('button', {name: 'Show wording for ' + name})
    const marks = invited.locator('#source-question mark')
    await wording('HbA1c').press('Enter')
    assert.deepEqual(await marks.allTextContents(), ['HbA1c', 'above 6 percent'])
    await wording('Type 2 diabetes').tap()
    assert.deepEqual(await marks.allTextContents(), ['diabetics'])
    const cutoff = invited.getByLabel('HbA1c threshold')
    assert.equal(await cutoff.inputValue(), '6')
    await cutoff.press('Enter')
    assert.deepEqual(await history(), [])
    assert.equal(counts.length, 0)
    await runCount.click()
    await invited
      .getByRole('heading', { name: /Your count|Count withheld/ })
      .waitFor()
    assert.equal(counts.length, 1)
    assert.equal((await history()).length, 1)
    await invited.getByRole('link', { name: 'New question' }).click()
    await ask.fill('How many patients took insulin?')
    await reviewPlan.click()
    await invited.getByLabel('Find by name or code').waitFor()
    await inspectReview('unavailable')
    await invited
      .getByText('How many patients took insulin?', { exact: true })
      .waitFor()
    assert.equal(counts.length, 1)
    await invited.getByRole('link', {name: 'New question'}).click()
    await ask.fill('How many people are currently taking metformin?')
    await reviewPlan.tap()
    await invited.getByRole('heading',{name:'Please confirm'}).waitFor()
    await inspectReview('confirm')
    await invited.getByRole('button',{name:'Any recorded prescription'}).tap()
    await runCount.waitFor()
    await invited.getByRole('link',{name:'New question'}).click()
    await ask.fill('How many people weighed over 80 kg?')
    await reviewPlan.click()
    await invited.getByRole('complementary', {name: 'Review hints'}).waitFor()
    await invited.reload()
    await invited.getByText(/recorded body weight/).waitFor()
    await wording('Body Weight').tap()
    assert.deepEqual(await marks.allTextContents(), ['weighed over 80 kg'])
    assert.equal(counts.length, 1)
    await invited.getByRole('link', {name: 'New question'}).click()
    await ask.fill('How many have asthma and other conditions?')
    await reviewPlan.click()
    await invited.getByText(/Incomplete plan/).waitFor()
    await invited.getByText(/Specify which diagnosis/).waitFor()
    assert.equal(await runCount.count(),0)
    await inspectReview('incomplete')
    await invited.reload()
    await wording('Asthma').press('Enter')
    assert.deepEqual(await marks.allTextContents(), ['asthma'])
    assert.equal(counts.length, 1)
    assert.equal(await invited.evaluate(() => document.documentElement.scrollWidth <= innerWidth), true)
    await invited.getByRole('link',{name:'New question'}).click()
    await ask.fill('How many diabetics have a high HbA1c?')
    await reviewPlan.tap()
    await invited.getByRole('button',{name:'Any recorded result'}).waitFor()
    await inspectReview('clarify')
    await invited.getByRole('button',{name:'Any recorded result'}).tap()
    await runCount.waitFor()
    assert.equal(await invited.getByLabel('Comparison').inputValue(),'')
    await invited.getByRole('link',{name:'New question'}).click()
    await ask.fill('How many patients were taller than 6 feet?')
    await reviewPlan.click()
    await runCount.waitFor()
    assert.equal(await invited.getByLabel('Body Height threshold').inputValue(),'182.88')
    await inspectReview('converted')
    await invited.getByLabel('Body Height threshold').fill('190')
    assert.equal(await runCount.count(),0)
    await inspectReview('edited')
    await invited.getByText('Review as manual plan').click()
    await runCount.waitFor()
    await invited.getByRole('link',{name:'New question'}).click()
    await ask.fill('How many people are taking metformin?')
    await reviewPlan.click()
    await invited.getByText(/Any recorded prescription counts/).waitFor()
    await inspectReview('prescription')
    await invited.getByRole('link',{name:'New question'}).click()
    await ask.fill('Count patients with BMI between 20 and 25')
    await reviewPlan.click()
    await runCount.waitFor()
    assert.equal(await invited.getByLabel('Comparison', { exact: true }).inputValue(), 'between')
    assert.equal(await invited.getByLabel(/upper threshold/).inputValue(), '25')
    await inspectReview('range')
    await invited.getByRole('link',{name:'New question'}).click()
    await ask.fill('Count patients with exactly two insulin prescriptions')
    await reviewPlan.click()
    await invited.getByText(/Not possible/).waitFor()
    await inspectReview('unsupported')
    assert.equal(counts.length,1)
    console.log(
      'Clarification, reload, review, explicit Run and offline fallback passed',
    )
    const reviewer = await browser.newPage({ timezoneId: 'Asia/Kolkata', locale: 'en-IN' })
    reviewer.setDefaultTimeout(10000)
    await reviewer.context().addCookies([{name:'quorum_session',value:process.env.REVIEW_COOKIE.split('=')[1],url:normal}])
    await reviewer.goto(normal+'#permissionsAI')
    await reviewer.getByText(/Last check for expired text/).waitFor()
    async function capture(page,label) {
      for(const width of [360,1440]){
        await page.setViewportSize({width,height:900})
        await page.evaluate(()=>document.fonts.ready)
        assert.equal(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth),true,label)
        if(process.env.REVIEW_SHOTS)await page.screenshot({path:process.env.REVIEW_SHOTS+'/'+label+width+'.png',fullPage:true})
      }
    }
    assert.equal(await reviewer.locator('select option:checked').innerText(),'7 days')
    assert.match(await reviewer.getByText(/Last check for expired text/).innerText(), /IST|GMT\+5:30/)
    await capture(reviewer,'permissions')
    await reviewer.getByRole('link',{name:'AI activity'}).click()
    await reviewer.getByRole('button',{name:'Open request text'}).first().click()
    await reviewer.locator('pre').waitFor()
    assert.match(await reviewer.locator('pre').innerText(),/messages/)
    await capture(reviewer,'inspect')
    await reviewer.getByRole('button',{name:'Refresh'}).click()
    await reviewer.getByText(/Opened request/).first().waitFor()
    await invited.getByRole('link',{name:/View AI activity/}).click()
    await invited.getByRole('button',{name:'Open request text'}).first().waitFor()
    await capture(invited,'personal')
    await admin.getByRole('link',{name:'Connections'}).click()
    await admin.getByRole('button',{name:'Remove OpenAI'}).waitFor()
    await capture(admin,'connections')
    await admin.getByLabel('Model name').fill('local/example')
    await adminButton('Register Hospital AI').click()
    await adminButton('Remove Hospital AI').waitFor()
    await admin.getByRole('link',{name:'Members'}).click()
    await reviewer.getByRole('link',{name:'AI permissions'}).click()
    await reviewer.getByText(/Inside the hospital/).waitFor()
    await capture(reviewer,'multiple')
    await reviewer.getByRole('button',{name:'Turn AI off'}).click()
    await reviewer.getByRole('heading',{name:'AI off'}).waitFor()
    await invited.getByRole('link',{name:'Ask',exact:true}).click()
    await invited.getByText('AI is off',{exact:true}).waitFor()
    await reviewer.getByLabel(/Inside the hospital/).check()
    await reviewer.getByRole('button',{name:'Save permissions'}).click()
    await reviewer.getByRole('button',{name:'Turn AI off'}).waitFor()
    await invited.reload()
    await destination.getByText('Hospital AI').waitFor()
    await destination.locator('summary').click()
    await destination.getByText(/including unfamiliar words/).waitFor()
    await destination.locator('summary').click()
    await ask.fill('Count ppl with gout')
    await reviewPlan.click()
    const hospitalEdit = invited.getByRole('button',{name:'Count people with gout',exact:true})
    await hospitalEdit.waitFor()
    assert.equal(await invited.locator('#reply').count(),0)
    assert.equal(await runCount.count(),0)
    await inspectReview('hospital-wording')
    await hospitalEdit.click()
    await runCount.waitFor()
    await invited.getByRole('link',{name:'New question'}).click()
    await ask.fill('How many kids have asthma?')
    await reviewPlan.click()
    await invited.getByLabel(/What age range/).waitFor()
    assert.equal(await runCount.count(),0)
    assert.equal(await invited.getByText('All ages').count(),0)
    await inspectReview('children')
    await reviewer.getByLabel(/Outside · OpenAI/).check()
    await reviewer.getByRole('button',{name:'Save permissions'}).click()
    await reviewer.getByRole('button',{name:'Turn AI off'}).waitFor()
    const manage = () => adminButton('Manage ' + email).click()
    await manage()
    await admin
      .getByRole('combobox', { name: 'Role', exact: true })
      .selectOption('manager')
    await adminButton('Save role').click()
    await admin.getByText(/changed to Data manager/).waitFor()
    await invited.reload()
    await invited.getByLabel('Email').waitFor()
    await signIn(invited, email, password)
    await invited.getByText(/rows accounted for/).waitFor()
    await invited.getByRole('link', { name: 'Unit review' }).click()
    const click = async (name) =>
      invited.getByRole('button', { name, exact: true }).click()
    await click('Approve correction')
    await click('Confirm approval')
    await invited.getByText('Approved by ' + email).waitFor()
    await invited.reload()
    await click('Reverse correction')
    await click('Confirm reversal')
    await invited.getByText('Reversed by ' + email).waitFor()
    for (const action of ['Block', 'Restore']) {
      await manage()
      await adminButton(action + ' access').click()
      await adminButton('Confirm ' + action.toLowerCase()).click()
      await admin
        .getByText(email + (action === 'Block' ? ' blocked.' : ' restored.'))
        .waitFor()
      assert.equal(
        (await invited.request.get(normal + 'session')).status(),
        401,
      )
    }
    await invited.reload()
    await invited.getByLabel('Email').waitFor()
    await signIn(invited, email, password)
    await invited.getByText(/Reversed by/).waitFor()
    for (const view of [admin, reviewer]) {
      await view.getByRole('link', {name:'Change log'}).click()
      await view.getByText('No gaps or edits detected').waitFor()
      const list = view.locator('.changes li')
      assert.match(await list.first().innerText(), /Restored access for/)
      assert.match(await list.nth(1).innerText(), /Blocked access for/)
      assert.match(await view.locator('.changes').innerText(), /Undid the protein unit correction/)
      assert.ok(!(await view.locator('.changes').innerText()).includes(code))
      for (const width of [1440,390]) {
        await view.setViewportSize({width,height:900})
        await view.evaluate(()=>document.fonts.ready)
        assert.ok(await view.evaluate(()=>document.documentElement.scrollWidth<=innerWidth))
        if (view === reviewer && process.env.CHANGE_SHOTS)
          await view.screenshot({path:process.env.CHANGE_SHOTS+'/log-'+width+'.png',fullPage:true,animations:'disabled'})
      }
    }
    await reviewer.close()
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
      await page.locator(".roles").getByRole("button", { name: /Researcher/ }).waitFor()
    }
    const calls = []
    page.on('request', (req) => {
      if (req.method() === 'POST') calls.push(req.url())
    })
    await page.goto(url)
    await page.locator('#root[data-ready] .hero').waitFor()
    await check('home')
    await page.getByRole('heading', {name:'Date shifting'}).waitFor()
    await page.getByRole('heading', {name:'Hospital control of AI'}).waitFor()
    const cards = page.locator('.cards article')
    assert.equal(await cards.count(), 6)
    const sizes = await cards.evaluateAll(items => items.map(i => [i.offsetWidth, i.offsetHeight]))
    assert(sizes.every(([w,h]) => Math.abs(w-sizes[0][0]) <= 1 && h === sizes[0][1]))
    assert.equal(await page.locator('#added .bonus').innerText(), 'Bonus')
    const dates = cards.first()
    assert.match(await dates.innerText(), /Invented patient/)
    const slide = dates.getByRole('slider', {name:'Shift both dates'})
    for (const [key, offset] of [['Home', -365], ['ArrowRight', -364], ['End', 365]]) {
      await slide.press(key)
      const rows = await dates.locator('tbody tr').evaluateAll(rows =>
        rows.map(row => [...row.querySelectorAll('td')].map(cell => Date.parse(cell.innerText+' UTC'))))
      assert.deepEqual(rows.map(([a,b]) => (b-a)/86400000), [offset,offset])
      assert.equal((rows[1][1] - rows[0][1])/86400000, 98)
      assert.match(await dates.textContent(), /Days in between: 98/)
      assert.match(await dates.textContent(), /Counted: yes/)
    }
    const trial = cards.filter({hasText:'Remembers every answer'})
    assert.match(await trial.innerText(), new RegExp('Loaded files.*' + expected + ' patients'))
    await trial.getByRole('button', {name:'5.8%'}).click()
    assert.match(await trial.locator('[role=status]').innerText(), /Refused.*Comparing/)
    await page.locator('#limit').press('ArrowRight')
    await page.locator('.limit.locked').waitFor()
    assert.equal(await page.locator('.limit .gold').count(), 0)
    await button(/Try 5.7/).click()
    assert.equal(await page.locator('.limit .total strong').innerText(), String(expected))
    await button('Reset').click()
    await button('Change the second count').press('Enter')
    await page.getByText(/Counts disagree/).waitFor()
    await button('Restore the sample').press('Enter')
    await page.getByText('Count verified').waitFor()
    assert.deepEqual(calls, [])
    await page.locator('.marketing .button').click()
    let allowPolicy
    if (width === 360) {
      const held = new Promise(resolve => { allowPolicy = resolve })
      await page.route('**/ai', async route => {
        await held
        await route.continue()
      }, {times: 1})
    }
    await page.locator(".roles").getByRole("button", { name: /Researcher/ }).click()
    if (width === 360) {
      const demoAsk = page.getByLabel('Research question')
      await demoAsk.fill('How many people like Jordan took insulin?')
      assert(await button('Review plan').isDisabled())
      assert(await button('Build a plan').isEnabled())
      await demoAsk.press('Enter')
      assert(!calls.some(url => url.endsWith('/drafts')))
      allowPolicy()
      await button('Review plan').click()
      await page.getByText(/Could that be a person/).waitFor()
      await demoAsk.fill('How many diabetics have a high HbA1c?')
      await button('Review plan').click()
      await page.getByLabel(/Which test/).waitFor()
      await page.getByRole('link', { name: 'Ask', exact: true }).click()
      await demoAsk.waitFor()
    }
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
      await page.getByLabel('Comparison', { exact: true }).selectOption('between')
      await page.getByLabel('Lower comparison').selectOption('>')
      await page.getByLabel('HbA1c upper threshold').fill('6.5')
      await page.getByLabel('HbA1c result selection').selectOption('first')
      await page.getByText(/Every usable reading/).waitFor()
    } else {
      await button(/How many adults with type 2 diabetes/).click()
      await button('Review plan').click()
    }
    await button('Run count').waitFor()
    if (width === 390) {
      await button('Show wording for Minimum age').press('Enter')
      assert.equal(await page.locator('#source-question mark').innerText(), 'adults')
      await button('Show wording for metformin').press('Space')
      assert.equal(await page.locator('#source-question mark').innerText(), 'starting metformin')
    }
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
    if (width === 360 || width === 1440) {
      assert.match(await page.locator('.definition').innerText(), /First usable day.*above 5.7% and at or below 6.5% on one reading/is)
      assert.match(await page.locator('.proof').innerText(), /Both counts found the same patients/)
      assert.match(await page.locator('.limits').innerText(), /Combining answers/)
    }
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
      await asthma.getByLabel('Count repeat matches by').selectOption('days')
      await asthma.getByText('At least 2 distinct days').waitFor()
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
      /Visitor.*5.8%.*Too close.*Refused/is,
    )
    assert.match(
      await latest.locator('.comparison').innerText(),
      /Earlier question.*5.7%/s,
    )
    await check('officer')
    await page.getByRole('link',{name:'AI permissions'}).click()
    await page.getByText(/Last check for expired text/).waitFor()
    await page.getByText(/Unknown words are never sent/).first().waitFor()
    await check('demo-policy')
    await page.getByRole('link',{name:'AI activity'}).click()
    await page.getByText(/See which AI the hospital used/).waitFor()
    await page.locator('.ai-entry, .ai-item').first().waitFor()
    await check('demo-activity')
    await leave()
    await button(/Data manager/).click()
    await page.getByText(/rows accounted for/).waitFor()
    const receipt = page.getByRole('region', {name:'Date shifting checked'})
    assert.match(await receipt.textContent(), /54 patients shifted.*all four files.*No ages changed/)
    assert.deepEqual(await receipt.locator('.date-pair strong').allTextContents(), [String(expected),String(expected)])
    await check('loads')
    await button(/Usable measurement/).click()
    await page.locator('.op-positions span').first().waitFor()
    await button('Next rows').click()
    await page.locator('.op-positions span').first().waitFor()
    await check('rows')
    await page.keyboard.press('Escape')
    await page.getByRole('link', { name: 'Unit review' }).click()
    await page.getByText('Typical gap (median) in grams per decilitre').waitFor()
    assert.equal(await button('Approve correction').count(), 0)
    await check('units')
    await page.getByRole('link', { name: 'Bad inputs' }).click()
    await page.getByText('Minimum group size').waitFor()
    assert.equal(await page.locator('.op-case').count(), 7)
    await page.getByText(/None entered the hospital data/).waitFor()
    await page.getByText(/A column was missing, so we refused the whole file/).waitFor()
    await check('inputs')
    await leave()
    await button(/Admin/).click()
    await page.getByText('Demo admin', { exact: true }).first().waitFor()
    assert.equal(await button('Invite member').count(), 0)
    await check('members')
    await page.getByRole('link',{name:'Permissions',exact:true}).click()
    await page.getByRole('heading',{name:'Role permissions'}).waitFor()
    await check('grants')
    await page.getByRole('link',{name:'Connections'}).click()
    await page.getByText(/Only this AI service is allowed/).waitFor()
    await check('demo-connections')
    await leave()
    assert.deepEqual(errors, [])
    console.log(
      width,
      'verified',
      total,
      'and refusal, history, officer, search and read-only demo operations',
    )
    await page.close()
  }
} finally {
  await browser.close()
}
