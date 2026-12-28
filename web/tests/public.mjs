// Run against the isolated Docker fixture with its private test CA.
import { chromium } from 'playwright'
import assert from 'node:assert/strict'
const browser = await chromium.launch({
  channel:'chrome', args:['--no-proxy-server','--host-resolver-rules=MAP tour.test:443 127.0.0.1:44483'],
  env:{...process.env,TMPDIR:process.env.CHROME_TEMP||process.env.TMPDIR},
})
try {
  for (const width of [360,390,1440]) {
    const phone=width<500
    const page=await browser.newPage({viewport:{width,height:850},hasTouch:phone,isMobile:phone,ignoreHTTPSErrors:true})
    page.setDefaultTimeout(12000)
    const errors=[]
    page.on('pageerror',e=>errors.push(e.name))
    page.on('request',req=>{
      const url=new URL(req.url())
      if (url.hostname!=='tour.test'||url.pathname.includes('drafts')) errors.push('unexpected request')
    })
    const cdp=await page.context().newCDPSession(page)
    await cdp.send('Network.enable')
    await cdp.send('Network.setCacheDisabled',{cacheDisabled:true})
    await cdp.send('Network.emulateNetworkConditions',{offline:false,latency:200,downloadThroughput:200000,uploadThroughput:100000})
    await cdp.send('Emulation.setCPUThrottlingRate',{rate:phone?4:1})
    const check=async label=>{
      assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1),label)
      if (process.env.PUBLIC_SHOTS) await page.screenshot({path:process.env.PUBLIC_SHOTS+'/'+width+'-'+label+'.png',fullPage:true})
    }
    // Time rendering in the browser. Playwright locator polling and the trip
    // back to the test driver are not part of when the controls become visible.
    await page.addInitScript(() => {
      function visible() {
        const buttons = document.querySelectorAll('.quick-roles button')
        if (buttons.length !== 4 || !document.querySelector('#root + script') ||
            ![...buttons].every(button => button.getBoundingClientRect().height >= 40))
          return requestAnimationFrame(visible)
        requestAnimationFrame(() => requestAnimationFrame(() => performance.mark('roles-visible')))
      }
      requestAnimationFrame(visible)
    })
    const home=async()=>{
      await page.goto('https://tour.test/',{waitUntil:'commit'})
      await page.locator('.quick-roles [data-role=researcher]').waitFor()
    }
    const choose=key=>page.locator('[data-role='+key+']').click()
    await home()
    await page.waitForFunction(()=>performance.getEntriesByName('roles-visible').length &&
      performance.getEntriesByName('first-contentful-paint').length)
    const timing=await page.evaluate(()=>({
      paint:performance.getEntriesByName('first-contentful-paint')[0].startTime,
      visible:performance.getEntriesByName('roles-visible')[0].startTime,
      size:performance.getEntriesByType('navigation')[0].encodedBodySize,
    }))
    console.log(width,timing)
    assert(Math.max(timing.visible,timing.paint)+600<2000)
    const loaded = !!process.env.LOADED
    assert.match(await page.locator('.quick-roles').innerText(),loaded ? /Demo host’s data/ : /4,000 invented patients/)
    await page.locator('#root[data-ready] .cards').waitFor()
    const example = await page.locator('#examples').evaluate(node=>JSON.parse(node.textContent).slider)
    assert.equal(example[57].kind,'released')
    assert.equal(example[58].kind,'withheld')
    assert.equal(example[58].comparison,true)
    const first = page.locator('.cards article').filter({hasText:'Remembers every answer'})
    assert((await first.innerText()).includes(example[57].count+' patients'))
    await first.getByRole('button',{name:'5.8%'}).click()
    assert.match(await first.innerText(),/Refused.*Comparing/)
    if(process.env.PUBLIC_SHOTS) await page.locator('.additions').screenshot({path:process.env.PUBLIC_SHOTS+'/'+width+'-cards.png'})
    await check('home')
    await choose('researcher')
    await page.getByLabel('Research question').waitFor()
    await check('ask')
    const button=name=>page.getByRole('button',{name,exact:true})
    await button('Build a plan').click()
    const find=page.getByLabel('Find by name or code')
    for(const term of ['metformin','type 2 diabetes','hba1c']){
      await find.fill(term)
      await page.locator('.matches button').first().click()
    }
    await page.getByLabel('Minimum age').fill('18')
    await page.getByLabel('Comparison').selectOption('>')
    await page.getByLabel('HbA1c timing').selectOption('after')
    await check('builder')
    for(const threshold of ['5.7','5.8','9']) {
      if(threshold!=='5.7') await button('Edit plan').click()
      await page.getByLabel('HbA1c threshold').fill(threshold)
      await button('Run count').click()
      if(threshold==='5.7') await page.locator('.total strong').getByText(String(example[57].count)).waitFor()
      else await page.getByRole('heading',{name:'Count withheld'}).waitFor()
      if(threshold==='5.8') await page.getByText(/privacy protection at work/).waitFor()
      await check(threshold)
    }
    await page.getByLabel('Sign out').click()
    await page.locator('.roles').waitFor()
    for(const [role,label] of [['manager','patients.csv'],['officer','Too close'],['admin','Demo researcher']]){
      await home()
      await choose(role)
      await page.getByText(label).first().waitFor()
      if (role === 'manager') {
        const check = page.getByRole('region',{name:'Date shifting checked'})
        assert.deepEqual(await check.locator('.date-pair strong').allTextContents(), [String(example[57].count),String(example[57].count)])
      }
      await check(role)
      if (role !== 'manager') {
        await page.getByRole('link',{name:'Change log'}).click()
        await page.getByText('No gaps or edits detected').waitFor()
        await page.getByText('Loaded and checked the data').first().waitFor()
        assert.ok(!(await page.locator('.changes').innerText()).includes('@'))
        await check(role+'-changes')
      }
      await page.getByLabel('Sign out').click()
      await page.locator('.roles').waitFor()
    }
    assert.deepEqual(errors,[])
    await page.close()
    console.log(width,'public browser passed')
  }
} finally {await browser.close()}
