import sys, json, asyncio
from playwright.async_api import async_playwright
BASE='http://127.0.0.1:8787'; import os
OUT=os.environ.get('SHOTS_OUT','/home/claude/colombia-product-db/work/ui_shots')
os.makedirs(OUT,exist_ok=True)
SIZES={'360x640':(360,640),'390x844':(390,844),'412x915':(412,915),'768x1024':(768,1024)}
ONLY=sys.argv[1:] 
async def main():
    async with async_playwright() as p:
        b=await p.chromium.launch(args=['--use-fake-ui-for-media-stream','--use-fake-device-for-media-stream'])
        problems=[]
        for sn,(w,h) in SIZES.items():
            if ONLY and sn not in ONLY: continue
            ctx=await b.new_context(viewport={'width':w,'height':h},device_scale_factor=2,locale='es-CO',service_workers='block')
            pg=await ctx.new_page(); errs=[]
            pg.on('pageerror',lambda e:errs.append(str(e))); pg.on('console',lambda m: errs.append(m.text+' '+m.location.get('url','')) if m.type=='error' else None)
            async def shot(name,full=False):
                await pg.wait_for_timeout(700)
                await pg.screenshot(path=f'{OUT}/{sn}_{name}.png',full_page=full)
                ov=await pg.evaluate('document.documentElement.scrollWidth-document.documentElement.clientWidth')
                if ov>1: problems.append(f'{sn} {name}: horizontal overflow {ov}px')
            async def go(h_): await pg.goto(BASE+'/#'+h_); await pg.wait_for_timeout(300)
            await pg.goto(BASE+'/'); await pg.wait_for_timeout(500); await shot('00_boot_or_welcome')
            await go('/bienvenida'); await shot('01_welcome',True)
            await go('/inicio'); await shot('02_home')
            await go('/escanear'); await shot('03_scanner')
            await go('/buscar'); await shot('04_search')
            await go('/historial'); await shot('05_history')
            await go('/ajustes'); await shot('06_settings',True)
            await go('/perfil'); await shot('07_onboarding_1')
            for ean,name in [('7702001082131','10_result_arequipe'),('7702004000026','11_result_galletas_alert'),('7702004000019','12_result_cola'),('7702004000033','13_result_nodata'),('7702004000040','14_result_care'),('7704269100596','15_result_atun'),('7702004000125','16_result_unknown')]:
                await pg.evaluate(f"window.__ads&&window.__ads.open&&window.__ads.open('{ean}')")
                await pg.wait_for_timeout(900)
                await shot(name)
                sheet=pg.locator('#sheets .sheet-body, #sheets [role=dialog]').first
                try:
                    await pg.evaluate("(()=>{const s=document.querySelector('#sheets .sheet');if(s)s.scrollTop=s.scrollHeight})()"); await shot(name+'_bottom')
                except Exception as e: pass
                await pg.keyboard.press('Escape'); await pg.wait_for_timeout(200)
            if errs: problems.append(f'{sn} console/page errors: '+' | '.join(sorted(set(errs))[:6]))
            await ctx.close()
        await b.close()
        print('\n'.join(problems) or 'no problems detected')
asyncio.run(main())
