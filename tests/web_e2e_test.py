import asyncio, json, time, datetime
from playwright.async_api import async_playwright
BASE='http://localhost:8765/optilife-app/'
R=[]
def ok(name,cond,info=''):
    R.append((name,bool(cond),info)); print(('PASS' if cond else 'FAIL'),name,info,flush=True)
STATE_JS="""()=>new Promise(r=>{const q=indexedDB.open('optilife');q.onsuccess=()=>{const g=q.result.transaction('kv').objectStore('kv').get('state');g.onsuccess=()=>r(g.result)}})"""
SW_JS="""(k)=>new Promise(r=>{const q=indexedDB.open('optilife-sw',1);q.onupgradeneeded=()=>q.result.createObjectStore('kv');q.onsuccess=()=>{const g=q.result.transaction('kv').objectStore('kv').get(k);g.onsuccess=()=>r(g.result)}})"""
NOTIFS="""async()=>{const r=await navigator.serviceWorker.ready;return (await r.getNotifications()).map(n=>({tag:n.tag,title:n.title,body:n.body}))}"""
def hm(dt): return dt.strftime('%H:%M')
async def click(pg,sel):
    await pg.locator(sel).first.click(); await pg.wait_for_timeout(700)
async def main():
    async with async_playwright() as p:
        import shutil,tempfile; ud=tempfile.mkdtemp()
        ctx=await p.chromium.launch_persistent_context(ud,executable_path='/usr/bin/google-chrome',headless=True,**{k:v for k,v in p.devices['Pixel 7'].items() if k!='default_browser_type'},locale='th-TH',timezone_id='Asia/Bangkok')
        await ctx.add_init_script("window.__shown=0;const _sn=ServiceWorkerRegistration.prototype.showNotification;ServiceWorkerRegistration.prototype.showNotification=function(){window.__shown++;return _sn.apply(this,arguments)}")
        errs=[]
        def hook(pg):
            pg.on('pageerror',lambda e: errs.append(('pageerror',str(e))))
            pg.on('console',lambda m: errs.append(('console',m.text)) if m.type=='error' and 'fonts.googleapis' not in m.text else None)
            pg.on('response',lambda r: errs.append(('http',r.status,r.url)) if r.status>=400 else None)
        pg=ctx.pages[0] if ctx.pages else await ctx.new_page(); hook(pg)
        await pg.goto(BASE); await pg.wait_for_timeout(4000)
        await pg.reload(); await pg.wait_for_timeout(3000)
        ok('SW controls page under /optilife-app/ subpath', await pg.evaluate("!!navigator.serviceWorker.controller && navigator.serviceWorker.controller.scriptURL"), await pg.evaluate("navigator.serviceWorker.controller&&navigator.serviceWorker.controller.scriptURL"))
        cdp=await ctx.new_cdp_session(pg)
        man=await cdp.send('Page.getAppManifest')
        ok('Manifest parsed without errors', not man.get('errors'), json.dumps(man.get('errors'),ensure_ascii=False)[:300])
        inst=await cdp.send('Page.getInstallabilityErrors')
        ok('PWA installable (no installability errors)', not inst['installabilityErrors'], json.dumps(inst['installabilityErrors'])[:300])
        ok('Speech API present in Chrome (mic button path)', await pg.evaluate("!!(window.SpeechRecognition||window.webkitSpeechRecognition)"))
        ok('Not treated as native APK on web', await pg.evaluate("ntNative()===null"))

        # --- notifications: grant + enable via UI ---
        await ctx.grant_permissions(['notifications'],origin='http://localhost:8765')
        await pg.evaluate("go('notif')"); await pg.wait_for_timeout(900)
        await pg.screenshot(path='/tmp/t/notif_before.png')
        await click(pg,'[data-a="ntmaster"]')
        st=await pg.evaluate(STATE_JS)
        ok('Notifications enabled and saved', st['p']['nt']['on'] is True)
        await click(pg,'[data-a="ntest"]')
        await pg.wait_for_timeout(800)
        n=await pg.evaluate(NOTIFS)
        ok('Test button shows real system notification via SW', any(x['tag']=='test' for x in n), json.dumps(n,ensure_ascii=False))
        await click(pg,'[data-a="ntest10"]')
        await pg.wait_for_timeout(11500)
        n=await pg.evaluate(NOTIFS)
        ok('10-second test notification fires', any(x['tag']=='test10' for x in n), json.dumps([x['tag'] for x in n]))
        await pg.screenshot(path='/tmp/t/notif_after.png')

        # --- task add via UI ---
        now=datetime.datetime.now()
        due=now+datetime.timedelta(minutes=20)
        await pg.evaluate("go('home')"); await pg.wait_for_timeout(800)
        await click(pg,'[data-a="addt"]')
        await pg.fill('#f_t','ทำรายงานวิทยาศาสตร์')
        await pg.fill('#f_d',due.strftime('%Y-%m-%d'))
        await pg.fill('#f_m',hm(due))
        await pg.screenshot(path='/tmp/t/add_sheet.png')
        await click(pg,'[data-a="sv"]')
        st=await pg.evaluate(STATE_JS)
        t=[x for x in st['tasks'] if x['title']=='ทำรายงานวิทยาศาสตร์']
        ok('Add task -> saved in IndexedDB', len(t)==1, json.dumps(t,ensure_ascii=False))
        tid=t[0]['id'] if t else None

        # --- class add via UI ---
        cs=now+datetime.timedelta(minutes=5); ce=now+datetime.timedelta(minutes=65)
        await pg.evaluate("go('sched')"); await pg.wait_for_timeout(900)
        await pg.evaluate("sheet('class')"); await pg.wait_for_timeout(600)
        await pg.fill('#f_t','คณิตศาสตร์')
        await pg.select_option('#f_w',str((now.weekday()+1)%7))
        await pg.fill('#f_r','ม.4/2')
        await pg.fill('#f_s',hm(cs)); await pg.fill('#f_n',hm(ce) if ce.date()==now.date() else '23:59')
        await click(pg,'[data-a="sv"]')
        st=await pg.evaluate(STATE_JS)
        c=[x for x in st['classes'] if x['name']=='คณิตศาสตร์']
        ok('Add class to timetable -> saved', len(c)==1, json.dumps(c,ensure_ascii=False))
        await pg.screenshot(path='/tmp/t/sched.png')

        # --- reminders fire from real data (ntCheck runs every 20s) ---
        await pg.wait_for_timeout(21000)
        n=await pg.evaluate(NOTIFS)
        ok('Task reminder (30 min before due) fired as system notification', any(x['tag'].startswith('t:'+str(tid)) for x in n), json.dumps([x['title']+' / '+x['body'] for x in n],ensure_ascii=False))
        ok('Class reminder (10 min before class) fired', any(x['tag'].startswith('c:') for x in n))
        sched=await pg.evaluate(SW_JS,'sched')
        ok('Upcoming 7-day reminders stored in service worker', sched and sched['on'] and len(sched['list'])>0, f"{len(sched['list']) if sched else 0} items")

        # --- edit task via UI ---
        await pg.evaluate(f"sheet('task',S.tasks.find(x=>x.id==='{tid}'))"); await pg.wait_for_timeout(600)
        await pg.fill('#f_t','ทำรายงานวิทยาศาสตร์ (แก้ไข)')
        await click(pg,'[data-a="sv"]')
        st=await pg.evaluate(STATE_JS)
        ok('Edit task -> saved', any(x['title']=='ทำรายงานวิทยาศาสตร์ (แก้ไข)' for x in st['tasks']))

        # --- toggle done ---
        await pg.evaluate(f"tg('{tid}')"); await pg.wait_for_timeout(500)
        st=await pg.evaluate(STATE_JS)
        ok('Mark task done -> saved (+EXP)', any(x['id']==tid and x['done'] for x in st['tasks']))
        await pg.evaluate(f"tg('{tid}')"); await pg.wait_for_timeout(500)

        # --- persistence after reload ---
        await pg.reload(); await pg.wait_for_timeout(3500)
        st=await pg.evaluate(STATE_JS)
        ok('Data persists after reload', any(x['id']==tid for x in st['tasks']) and any(x['name']=='คณิตศาสตร์' for x in st['classes']))
        await pg.wait_for_timeout(22000)
        ok('No duplicate reminders after reload (already-sent ones not re-shown)', await pg.evaluate('window.__shown')==0, 'shown after reload=%s'%await pg.evaluate('window.__shown'))
        n_before=len(await pg.evaluate(NOTIFS))

        # --- background path: page closed, SW checks on periodic sync ---
        bg=now+datetime.timedelta(minutes=1)
        await pg.evaluate(f"""()=>{{const n=NT();n.custom.push({{id:'bgtest',on:true,time:'{hm(bg)}',text:'ทบทวนบทเรียน',days:[]}});save()}}""")
        await pg.wait_for_timeout(1500)
        sched=await pg.evaluate(SW_JS,'sched')
        ok('Custom reminder synced to SW', any(x['k'].startswith('x:bgtest') for x in sched['list']))
        sw_target=[t for t in (await cdp.send('Target.getTargets'))['targetInfos'] if t['type']=='service_worker']
        await cdp.send('ServiceWorker.enable')
        regs={}
        cdp.on('ServiceWorker.workerRegistrationUpdated',lambda e: regs.update({r['registrationId']:r for r in e['registrations']}))
        await cdp.send('ServiceWorker.enable'); await pg.wait_for_timeout(500)
        regid=list(regs.keys())[0] if regs else None
        keep=await ctx.new_page()  # blank page keeps browser alive (not an OptiLife client)
        await pg.close()
        wait=(bg-datetime.datetime.now()).total_seconds()+62-bg.second
        await keep.wait_for_timeout(max(0,wait)*1000)
        kc=await ctx.new_cdp_session(keep); await kc.send('ServiceWorker.enable')
        await kc.send('ServiceWorker.dispatchPeriodicSyncEvent',{'origin':'http://localhost:8765','registrationId':regid,'tag':'ol-reminders'})
        await keep.wait_for_timeout(2000)
        pg=await ctx.new_page(); hook(pg)
        await pg.goto(BASE); await pg.wait_for_timeout(1200)
        n=await pg.evaluate(NOTIFS)
        fired=await pg.evaluate(SW_JS,'fired')
        ok('SW fired custom reminder while app was closed (periodic sync)', any(k.startswith('x:bgtest') for k in (fired or {})), json.dumps(fired,ensure_ascii=False))
        await pg.wait_for_timeout(4000)
        st=await pg.evaluate(STATE_JS)
        ok('App merged SW-fired key (no double alert on reopen)', any(k.startswith('x:bgtest') for k in st['p'].get('ntSent',{})))

        # --- delete task via UI ---
        await pg.evaluate(f"sheet('task',S.tasks.find(x=>x.id==='{tid}'))"); await pg.wait_for_timeout(600)
        await click(pg,'[data-a="del"]'); await click(pg,'[data-a="dok"]')
        st=await pg.evaluate(STATE_JS)
        ok('Delete task -> removed from storage', not any(x['id']==tid for x in st['tasks']))

        # --- offline ---
        await ctx.set_offline(True)
        await pg.reload(); await pg.wait_for_timeout(3000)
        ok('Opens offline (cached by SW)', await pg.evaluate("!!document.querySelector('#app')&&document.querySelector('#app').innerText.length>20"))
        await pg.screenshot(path='/tmp/t/offline.png')
        await ctx.set_offline(False)
        errs=[e for e in errs if 'fonts.g' not in json.dumps(e) and 'status of 403' not in json.dumps(e)]
        ok('No JS errors / 4xx-5xx responses (excluding Google Fonts blocked by this sandbox)', not errs, json.dumps(errs,ensure_ascii=False)[:800])
        await ctx.close()

        b=await p.chromium.launch(executable_path='/usr/bin/google-chrome',headless=True)
        # --- tablet ---
        for name,dev in [('tab_portrait',p.devices['Galaxy Tab S4']),('tab_landscape',p.devices['Galaxy Tab S4 landscape'])]:
            c2=await b.new_context(**dev,locale='th-TH'); q=await c2.new_page(); e2=[]
            q.on('pageerror',lambda e: e2.append(str(e)))
            await q.goto(BASE); await q.wait_for_timeout(4000)
            ow=await q.evaluate("document.documentElement.scrollWidth>innerWidth")
            ok(f'{name}: renders, no horizontal overflow, no errors', not ow and not e2)
            await q.screenshot(path=f'/tmp/t/{name}.png'); await c2.close()
        await b.close()
    print('\nSUMMARY: %d/%d passed'%(sum(r[1] for r in R),len(R)))
asyncio.run(main())
