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
    errors=[]
    p.on("pageerror",lambda e: errors.append(str(e)))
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
    p.keyboard.press("c")
    original = check()
    assert original["original"] and original["table_sum"] == initial["table_sum"]
    assert "Antes" in p.locator("#active").text_content()
    restored_trial = check("compare")
    assert not restored_trial["original"] and restored_trial["table_sum"] == trial["table_sum"]
    assert restored_trial["opens"] == trial["opens"]
    p.screenshot(path=str(ROOT/"out/compare.png"), full_page=True)
    # Drag up from SET. This used to confirm the film and rewrite Recents.
    assert p.locator("#groups").is_hidden()
    x = box["x"] + box["width"] / 2
    p.mouse.move(x, box["y"] + box["height"] * 438 / 480)
    p.mouse.down()
    p.mouse.move(x, box["y"] + box["height"] * 316 / 480, steps=8)
    p.mouse.up()
    moved = check()
    assert moved["preview"] and moved["list"] == -1 and moved["recent"] == initial["recent"]
    p.keyboard.press("ArrowUp")
    returned = check()
    assert returned["film"] == trial["film"] and returned["list"] == trial["list"]
    p.keyboard.press("Escape")
    assert check()["film"]=="Classic Chrome"
    p.locator("#faults summary").click()
    assert check("#busy")["busy"]==1
    assert p.locator("[data-a=restart]").is_disabled()
    assert p.locator("[data-a=recall]").is_disabled()
    assert not check("#busy")["busy"]
    check("shelf")
    check("right")
    assert check("set")["pending"]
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
    assert check("recipe")['bound']=='Portra 400'
    assert check('restart')['film']=='Portra 400'
    assert check('powerdown')['strength']==70
    assert check('amberup')['warm']==1
    assert "difiere" in p.locator("#changed").text_content()
    restored = check("recall")
    assert (restored["lens"], restored["film"], restored["strength"], restored["warm"]) == (1, "Portra 400", 80, 0)
    assert "Receta recuperada" in p.locator("#notice").text_content()
    assert check('lens2')['strength']==80
    assert check('lens1')['strength']==80
    check('powerdown')
    check('amberup')
    p.locator('#fine summary').click()
    assert check('greendown')['tint']==-1
    assert check('curveup')['contrast']==5
    assert check('scanup')['variant']==1
    assert check('wb')['awb']==0
    s=check('recipe')
    assert s['bound_strength']==70 and not s['pending'] and not s['differs']
    assert "Receta guardada" in p.locator('#notice').text_content()
    p.screenshot(path=str(ROOT/"out/recipe.png"),full_page=True)
    s=check('lens2')
    assert s["strength"]==80 and s["warm"]==s["variant"]==s["tint"]==s["contrast"]==0 and s["awb"]==1
    check("lens1")
    s=check("restart")
    assert (s['strength'],s['warm'],s['tint'],s['contrast'],s['variant'],s['awb'])==(70,1,-1,5,1,0)
    check("forget")
    assert p.locator("[data-a=recall]").is_disabled()
    assert check('restart')['bound']=='-'
    check("home")
    check("shelf")
    check("tune")
    # Use the same buttons as the user, including the four jump lists.
    a = check("shelf")
    with p.expect_response('**/event') as resp:
        p.keyboard.press("f")
    assert resp.value.ok and check()["films"] == [a["focus"]]
    b = check("right")
    assert check("star")["films"] == [a["focus"], b["focus"]]
    assert check("#films button >> nth=0")["list"] == 0
    assert check("#recent button >> nth=1")["list"] == 2
    assert check("luts")["lut_screen"]
    for _ in range(6):
        s = check("down")
    first = s["focus"]
    assert first == "Teal & Orange" and check("star")["luts"] == [first]
    trial = check("disp")
    assert trial["preview"] and trial["live_name"] == first and not trial["lut_recent"]
    assert p.locator("#luts button").is_disabled()
    assert check("right")["live_name"] == "Bleach bypass"
    assert check("back")["live"] == 0
    selected = check("#luts button")
    assert selected["focus"] == first and not selected["live"] and selected["list"] == 1
    assert check("set")["lut_recent"] == [first]
    assert check("restart")["luts"] == [first]
    assert check("#lut_recent button")["list"] == 3
    assert check("detail")["list"] == -1
    check("down")
    assert check("star")["luts"] == [first, "Bleach bypass"]
    assert check("set")["lut_recent"] == ["Bleach bypass", first]
    favorite = check("#luts button >> nth=0")
    assert favorite["live_name"] == "Bleach bypass"
    p.keyboard.press("g")
    assert check()["groups"] >= 3
    assert p.locator("#groups").is_disabled() and p.locator("#luts button").first.is_disabled()
    p.keyboard.press("Escape")
    cancel = check()
    assert (cancel["focus"], cancel["list"]) == (first, 1)
    p.screenshot(path=str(ROOT/"out/library.png"),full_page=True)
    p.set_viewport_size({"width":390,"height":844})
    assert p.evaluate("document.documentElement.scrollWidth")<=390
    p.screenshot(path=str(ROOT/'out/mobile.png'),full_page=True)
    assert check("groups")["groups"] >= 3
    assert p.evaluate("document.documentElement.scrollWidth") <= 390
    p.screenshot(path=str(ROOT/"out/groups.png"), full_page=True)
    check("right")
    check("right")
    jumped = check("set")
    assert (jumped["focus"], jumped["list"]) == ("Agfa Ultra 100", -1)
    assert jumped["table_sum"] == favorite["table_sum"] and jumped["lut_recent"] == favorite["lut_recent"]
    assert check("disp")["preview"] and p.locator("#groups").is_hidden()
    assert check("compare")["table_sum"] == favorite["table_sum"]
    assert p.evaluate("document.documentElement.scrollWidth") <= 390
    p.screenshot(path=str(ROOT/"out/compare-mobile.png"), full_page=True)
    assert check("down")["focus"] != jumped["focus"]
    assert check("back")["table_sum"] == favorite["table_sum"]
    assert not errors,errors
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
        if server.poll() is None: server.send_signal(2)
        server.wait()
