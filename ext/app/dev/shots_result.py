# Capturas del resultado, desplazando la hoja por tramos. Uso: SHOTS_OUT=dir python3 dev/shots_result.py [WxH ...] [--big]
import sys, os, asyncio
from playwright.async_api import async_playwright
BASE='http://127.0.0.1:8787'; OUT=os.environ.get('SHOTS_OUT','/home/claude/colombia-product-db/work/ui_shots2'); os.makedirs(OUT,exist_ok=True)
args=[a for a in sys.argv[1:] if not a.startswith('--')]; BIG='--big' in sys.argv; PCT=next((a.split('=')[1] for a in sys.argv if a.startswith('--pct=')),'200')
sizes=[tuple(map(int,a.split('x'))) for a in args] or [(390,844),(360,640)]
EANS=[('7702001082131','arequipe'),('7702004000026','galletas'),('7702004000019','cola'),('7702004000033','nodata')]
async def main():
    async with async_playwright() as p:
        b=await p.chromium.launch()
        for w,h in sizes:
            ctx=await b.new_context(viewport={'width':w,'height':h},device_scale_factor=2,locale='es-CO',service_workers='block')
            pg=await ctx.new_page(); errs=[]
            pg.on('pageerror',lambda e:errs.append(str(e))); pg.on('console',lambda m: errs.append(m.text) if m.type=='error' else None)
            await pg.goto(BASE+'/#/inicio'); await pg.wait_for_timeout(800)
            if BIG: await pg.evaluate("document.documentElement.setAttribute('data-big','1');"+("document.documentElement.setAttribute('data-big2','1');" if int(PCT)>=160 else "")+"document.documentElement.style.fontSize='"+PCT+"%'")
            for ean,name in EANS:
                await pg.evaluate(f"window.__ads&&window.__ads.open&&window.__ads.open('{ean}')"); await pg.wait_for_timeout(1200)
                tot=await pg.evaluate("(()=>{const s=document.querySelector('#sheets .sheet');return s?[s.scrollHeight,s.clientHeight]:[0,0]})()")
                step=max(1,tot[1]-90); k=0; y=0
                while True:
                    await pg.evaluate(f"(()=>{{const s=document.querySelector('#sheets .sheet');if(s)s.scrollTop={y}}})()"); await pg.wait_for_timeout(250)
                    await pg.screenshot(path=f"{OUT}/{w}x{h}{('_big'+PCT) if BIG else ''}_{name}_{k}.png")
                    k+=1; y+=step
                    if y>=tot[0]-tot[1]+step or k>9: break
                ov=await pg.evaluate('document.documentElement.scrollWidth-document.documentElement.clientWidth')
                if ov>1: errs.append(f'overflow {ov}px on {name}')
                await pg.keyboard.press('Escape'); await pg.wait_for_timeout(200)
            print(w,h,'errors:',sorted(set(errs))[:5])
            await ctx.close()
        await b.close()
asyncio.run(main())
