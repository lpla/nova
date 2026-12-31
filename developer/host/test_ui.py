"""Optional Chromium end-to-end test. Always use an empty temporary virtual card."""
from pathlib import Path
from playwright.sync_api import sync_playwright
import argparse
import json
import subprocess
import sys
ROOT=Path(__file__).resolve().parents[1]
def exercise(br,url):
    p=br.new_page(viewport={"width":1260,"height":864})
    p.on("pageerror",lambda e: print("ERROR",e))
    p.goto(url)
    p.wait_for_function("document.getElementById('debug').textContent.length>5")
    def check(a=None):
        if a:
            with p.expect_response('**/event') as resp:
                p.locator(a if a.startswith('#') else '[data-a="'+a+'"]').click()
            assert resp.value.ok,resp.value.status
        p.evaluate("()=>chain")
        s=json.loads(p.locator('#debug').text_content())
        print(a,s['film'],s['status'],s['bound'],s['recent'][:3],s['screen'],s["mm"],s["low"],s['loaded'],flush=True)
        return s
    initial=check()
    p.screenshot(path=str(ROOT/"out/browser.png"),full_page=True)
    box=p.locator("#display").bounding_box()
    p.mouse.move(box["x"]+450,box["y"]+170)
    p.mouse.down()
    p.mouse.move(box["x"]+240,box["y"]+170,steps=12)
    p.mouse.up()
    assert check()["sel"]==1
    p.keyboard.press("d")
    trial=check()
    assert trial["preview"]==1 and trial["film"]=="Portra 400" and trial["recent"]==initial["recent"]
    p.keyboard.press("Escape")
    assert check()["film"]=="Classic Chrome"
    p.locator("#faults summary").click()
    assert check("#busy")["busy"]==1
    assert p.locator("[data-a=restart]").is_disabled()
    assert not check("#busy")["busy"]
    check("shelf")
    check("right"); check("set")
    assert check("link")["pending"]
    p.once("dialog",lambda dialog:dialog.accept())
    post=check("cut")
    assert post["film"]=="Classic Chrome" and post["boots"]==2
    p.locator("#faults summary").click()
    s=check("lens2")
    assert s["look"]==4 and s["name"]=="SIM PRIME"
    assert check("#low")["low"]==1
    s=check("restart")
    assert s['loaded']==1 and s['restored'][:2]==['Portra 400','Classic Chrome']
    assert check("lens1")["look"]==34
    s=check("#zoom")
    assert s["mm"]==25 and s["look"]==34
    check("right")
    assert check("set")['status']=='Manual'
    assert check("link")['bound']=='Portra 400'
    check("save")
    assert check('restart')['film']=='Portra 400'
    check("unlink")
    check('save')
    assert check('restart')['bound']=='-'
    check("home")
    check("shelf")
    check("tune")
    p.set_viewport_size({"width":390,"height":844})
    assert p.evaluate("document.documentElement.scrollWidth")<=390
    p.screenshot(path=str(ROOT/'out/mobile.png'),full_page=True)
    br.close()

if __name__=="__main__":
    cli=argparse.ArgumentParser()
    cli.add_argument("--arm", action="store_true")
    cli.add_argument("--chromium")
    opt=cli.parse_args()
    (ROOT/"out").mkdir(exist_ok=True)
    cmd=[sys.executable,str(ROOT/"host/desk.py"),"--no-browser","--temporary"]
    if opt.arm: cmd.append("--arm")
    server=subprocess.Popen(cmd,cwd=ROOT,stdout=subprocess.PIPE,text=True)
    try:
        url=server.stdout.readline().strip()
        assert url.startswith("http://127.0.0.1:"),url
        with sync_playwright() as pw:
            browser=pw.chromium.launch(executable_path=opt.chromium,headless=True)
            exercise(browser,url)
    finally:
        if server.poll() is None: server.terminate()
        server.wait()
