import asyncio
from playwright.async_api import async_playwright
async def main():
    async with async_playwright() as p:
        b=await p.chromium.launch(executable_path='/usr/bin/google-chrome',headless=True)
        for name,vp in [('w360',{'width':360,'height':780}),('w412',{'width':412,'height':915}),('w500',{'width':500,'height':900}),('tab',{'width':800,'height':1280})]:
            ctx=await b.new_context(viewport=vp,device_scale_factor=2,is_mobile=True,has_touch=True,locale='th-TH')
            pg=await ctx.new_page(); errs=[]
            pg.on('pageerror',lambda e:errs.append(str(e)))
            await pg.goto('http://localhost:8765/optilife-app/'); await pg.wait_for_timeout(4500)
            has=await pg.locator('#olfs').count()
            r=await pg.evaluate("(()=>{const t=document.querySelector('.hm .h-top').getBoundingClientRect(),b=[...document.querySelectorAll('.hm .h-top>*')].map(e=>e.getBoundingClientRect());return {over:document.documentElement.scrollWidth>innerWidth, maxRight:Math.max(...b.map(x=>x.right)), w:innerWidth, oneRow:new Set(b.map(x=>Math.round(x.top/20))).size}})()")
            await pg.click('#olfs'); await pg.wait_for_timeout(600)
            on=await pg.evaluate("!!document.fullscreenElement"); pr=await pg.get_attribute('#olfs','aria-pressed')
            await pg.screenshot(path=f'/tmp/t/fs_{name}.png',clip={'x':0,'y':0,'width':vp['width'],'height':140})
            await pg.click('#olfs'); await pg.wait_for_timeout(600)
            off=await pg.evaluate("!document.fullscreenElement")
            # survives re-render (go to sched and back)
            await pg.evaluate("go('sched')"); await pg.wait_for_timeout(700); await pg.evaluate("go('home')"); await pg.wait_for_timeout(900)
            again=await pg.locator('#olfs').count()
            print(name,'btn',has,r,'fs_on',on,pr,'fs_off',off,'after rerender',again,'errs',errs)
            await ctx.close()
        await b.close()
asyncio.run(main())
