import asyncio,subprocess,tempfile
from playwright.async_api import async_playwright
async def main():
    async with async_playwright() as p:
        ctx=await p.chromium.launch_persistent_context(tempfile.mkdtemp(),executable_path='/usr/bin/google-chrome',headless=True,viewport={'width':412,'height':900})
        pg=ctx.pages[0]; errs=[]; pg.on('pageerror',lambda e:errs.append(str(e)))
        U='http://localhost:8765/optilife-app/'
        await pg.goto(U); await pg.wait_for_timeout(4000); await pg.reload(); await pg.wait_for_timeout(3000)
        print('v1 controlled',await pg.evaluate('!!navigator.serviceWorker.controller'),'btn',await pg.locator('#olfs').count())
        # simulate a new deploy: change web-runtime + sw
        subprocess.run("sed -i 's/#olfs{flex:none}/#olfs{flex:none;outline:0}/' /home/claude/optilife-app/_site/web-runtime.js && sed -i 's/const BUILD = \"/const BUILD = \"v2-/' /home/claude/optilife-app/_site/sw.js",shell=True)
        await pg.reload(); await pg.wait_for_timeout(5000)
        css=await pg.evaluate("[...document.querySelectorAll('style')].some(s=>s.textContent.includes('outline:0'))")
        print('after ONE reload new version active:',css)
        await ctx.set_offline(True); await pg.reload(); await pg.wait_for_timeout(3000)
        print('offline ok:',await pg.locator('#olfs').count()==1 and await pg.evaluate("document.querySelector('#app').innerText.length>20"),'errs',errs)
        await ctx.close()
asyncio.run(main())
