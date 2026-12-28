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
    const page=await browser.newPage({viewport:{width,height:850},hasTouch:phone,ignoreHTTPSErrors:true})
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
    const home=async()=>{await page.goto('https://tour.test/');await page.locator('#question').waitFor()}
    const choose=key=>page.locator('[data-start='+key+']').first().click()
    await home()
    await page.evaluate(()=>new Promise(resolve=>requestAnimationFrame(()=>requestAnimationFrame(resolve))))
    const timing=await page.evaluate(()=>({paint:performance.getEntriesByName('first-contentful-paint')[0]?.startTime, interactive:performance.now(),size:performance.getEntriesByType('navigation')[0].encodedBodySize}))
    console.log(width,timing)
    assert(timing.interactive+600<2000)
    await check('home')
    await page.locator('#question').fill('How many people had asthma?')
    await choose('ask')
    const input=page.getByLabel('Research question')
    await input.waitFor()
    assert.equal(await input.inputValue(),'How many people had asthma?')
    await check('ask')
    await page.getByRole('button',{name:'Build a plan'}).click()
    await page.getByLabel('Find by name or code').waitFor()
    await check('builder')
    await home()
    for (const key of ['standard','rare','near','unsupported']) {
      await choose(key)
      if(key==='unsupported') {
        await page.getByText(/cannot calculate an average/).waitFor()
      } else {
        await page.getByRole('button',{name:'Run count'}).click()
        if(key==='standard') await page.locator('.total strong').getByText('241').waitFor()
        else await page.getByRole('heading',{name:'Count withheld'}).waitFor()
      }
      await check(key)
      await page.getByLabel('Sign out').click()
      await page.locator('#question').waitFor()
    }
    for(const [route,label] of [['loads','patients.csv'],['decisions','Too close'],['members','Demo researcher']]){
      await choose(route)
      await page.getByText(label).first().waitFor()
      await check(route)
      await page.getByLabel('Sign out').click()
      await page.locator('#question').waitFor()
    }
    assert.deepEqual(errors,[])
    await page.close()
    console.log(width,'public browser passed')
  }
} finally {await browser.close()}
