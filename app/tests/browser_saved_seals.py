"""Run against a temporary loopback database with synthetic Django sessions."""

import json
import os
import tempfile
import threading

os.environ["DJANGO_SETTINGS_MODULE"] = "accounts.test_settings"
from django.core.wsgi import get_wsgi_application
from django.core.management import call_command
from django.core.servers.basehttp import ThreadedWSGIServer
from django.conf import settings
from django.contrib.auth import get_user_model
from seal_login import studio_cookies
from playwright.sync_api import sync_playwright


def set_session(context, origin, cookies):
    context.clear_cookies()
    context.add_cookies(
        [dict(name=name, value=value, url=origin) for name, value in cookies.items()]
    )


def studio(browser, origin, key, width=1280, channel=None):
    context = browser.new_context(viewport={"width": width, "height": 850})
    errors = []

    def route(request):
        if request.request.url.startswith(origin + "/"):
            request.continue_()
        else:
            errors.append(request.request.url)
            request.abort()

    context.route("**/*", route)
    set_session(context, origin, key)
    if channel in ("absent", "quiet-peer", "draft-403", "file-403"):
        context.add_init_script("window.BroadcastChannel=undefined")
    elif channel == "throwing":
        context.add_init_script("""window.BroadcastChannel=class {
          constructor(){ throw new DOMException('Disabled','SecurityError') }
        }""")
    page = context.new_page()
    page.on("pageerror", lambda error: errors.append(str(error)))
    page.set_default_timeout(5000)
    page.goto(origin)
    assert not errors, errors

    def wait(expression):
        for _ in range(100):
            if page.evaluate(expression):
                return
            page.wait_for_timeout(50)
        raise AssertionError(
            (expression, errors, page.locator("dialog[open]").all_inner_texts())
        )

    return context, page, errors, wait


def homepage(browser, origin):
    context, page, errors, _ = studio(browser, origin, {})
    root = origin + "/"
    suffix = "?reading=%E7%8E%8B&tag=a+b&tag=%2B&empty=#workspace"
    for path in ("", "index.html", "index.html#workspace", "index.html" + suffix, suffix):
        page.goto("about:blank")
        expected = root + path.removeprefix("index.html")
        assert page.goto(root + path).status == 200
        assert page.url == expected
        assert page.reload().status == 200
        assert page.url == expected
        page.wait_for_selector("#art svg")
    assert page.locator('link[rel="canonical"]').get_attribute("href") == "https://sealcraft.studio/"
    assert page.locator(".brand").get_attribute("href") == "/"
    page.click(".brand")
    page.wait_for_url(root)
    assert page.reload().status == 200
    assert page.url == root
    assert page.goto(root + "privacy.html").status == 200
    contact = page.locator('a[href^="mailto:"]')
    assert contact.inner_text() == "info@syusik.com"
    assert contact.get_attribute("href") == "mailto:info@syusik.com"
    page.click('a[href="./"]')
    page.wait_for_url(root)
    assert page.goto(root + "other/index.html").status == 404
    assert not errors, errors
    context.close()


def navigation(browser, origin):
    context, page, errors, _ = studio(browser, origin, {}, 320)
    page.wait_for_selector("#accountOpen")
    assert page.inner_text("#libraryOpen") == "Historical forms"
    privacy = page.locator('nav a[href="privacy.html"]')
    for width, height in [(320, 568), (667, 320), (800, 600), (959, 720), (1280, 720)]:
        page.set_viewport_size({"width": width, "height": height})
        trigger = page.locator("#navTrigger")
        trigger.wait_for(state="visible")
        page.locator("#fileTrigger").wait_for(state="hidden" if width < 960 else "visible")
        assert not page.is_visible("#saveQuick")
        page.locator("#editor").evaluate("e => e.scrollTop = e.scrollHeight")
        assert page.evaluate("""() => {
            const header = document.querySelector('header');
            const art = document.querySelector('#art').getBoundingClientRect();
            return header.getBoundingClientRect().top === 0 &&
                art.top >= header.getBoundingClientRect().bottom && art.bottom <= innerHeight &&
                document.documentElement.scrollHeight <= innerHeight &&
                document.documentElement.scrollWidth <= innerWidth &&
                header.scrollWidth <= innerWidth &&
                [...document.querySelectorAll('.studio,.workspace,.tools,.tabs button')]
                    .every(e => e.scrollWidth <= e.clientWidth);
        }"""), width
        if trigger.is_visible():
            trigger.press("Enter")
            assert page.evaluate("""() => {
                const menu = $('navMenu').getBoundingClientRect();
                const trigger = $('navTrigger').getBoundingClientRect();
                const link = getComputedStyle($('privacyLink'));
                const button = getComputedStyle($('aboutOpen'));
                return menu.left <= trigger.left && menu.right >= trigger.left &&
                    menu.bottom <= innerHeight &&
                    ['fontSize','fontWeight','paddingLeft','color'].every(k=>link[k]===button[k]);
            }"""), width
        page.locator("#aboutOpen").focus()
        page.keyboard.press("Tab")
        assert privacy.evaluate("""a => {
            const r = a.getBoundingClientRect();
            return document.activeElement === a && r.top >= 0 && r.bottom <= innerHeight &&
                document.elementFromPoint(r.x + r.width/2, r.y + r.height/2) === a;
        }""")
        if trigger.is_visible():
            page.keyboard.press("Escape")
            assert trigger.evaluate("b => document.activeElement === b")
    assert not errors, errors
    context.close()


def exercise(browser, origin, chinese, key, width):
    context, page, errors, wait = studio(browser, origin, key, width)

    def click(name):
        target = page.locator("#" + name)
        menu = target.evaluate("button => button.closest('[popover]')?.id")
        if menu:
            page.click(f'[popovertarget="{menu}"]')
        target.click()

    page.wait_for_selector("#accountOpen.account-avatar", state="attached")
    assert page.is_visible("nav > #saveQuick")
    assert page.is_visible("#accountOpen") == (width >= 960)
    if chinese:
        click("language")
    click("accountOpen")
    assert page.inner_text('#accountDialog a[href="privacy.html"]') == (
        "隱私權聲明" if chinese else "Privacy notice"
    )
    click("accountClose")
    page.set_viewport_size({"width": width, "height": 320})
    click("aboutOpen")
    assert page.inner_text('#aboutDialog a[href="/source-credits"]') == (
        "歷史字形來源與授權" if chinese else "Historical forms source credits"
    )
    dialog = page.locator("#aboutDialog")
    assert dialog.locator("section > h3").all_inner_texts() == (
        ["關於", "授權"] if chinese else ["About", "Licenses"]
    )
    about, licenses = dialog.locator("section").all()
    for phrase in (
        ["SYUSIK", "女性擁有", "美國德拉瓦州", "中國的合作夥伴", "本地工匠", "SealCraft", "開放原始碼", "印章"]
        if chinese else
        ["SYUSIK", "woman-owned", "Delaware, USA", "partners in China", "local craftsmen",
         "SealCraft", "open-source", "designing seals"]
    ):
        assert phrase in about.inner_text()
    code = licenses.locator('a[href="https://github.com/ravila4/SealCraftStudio/blob/main/LICENSE"]')
    assert code.inner_text() == (
        "SealCraft Studio 原始碼 — MIT 授權條款" if chinese else "SealCraft Studio code — MIT License"
    )
    assert licenses.locator(".license-links a").count() == 12
    assert dialog.evaluate("d => d.scrollWidth <= d.clientWidth")
    assert page.locator("#aboutClose:focus").count()
    links = licenses.locator("a").all()
    page.keyboard.press("Shift+Tab")
    assert links[-1].evaluate("a => document.activeElement === a")
    for control in [page.locator("#aboutClose"), *links, page.locator("#aboutClose")]:
        page.keyboard.press("Tab")
        assert control.evaluate("""a => {
            const r = a.getBoundingClientRect(), d = a.closest('dialog').getBoundingClientRect();
            return document.activeElement === a && r.top >= d.top && r.bottom <= d.bottom;
        }""")
    page.keyboard.press("Escape")
    page.wait_for_selector("#aboutOpen:focus, #navTrigger:focus")
    page.set_viewport_size({"width": width, "height": 850})
    assert page.text_content("#mySeals") == ("我的印章" if chinese else "My Seals")
    click("mySeals")
    page.wait_for_selector("#sealsEmpty")
    assert page.locator("#sealsHeading").inner_text() == (
        "我的印章" if chinese else "My Seals"
    )
    click("sealsClose")
    page.fill("#text", "安王")
    click("saveQuick")
    assert page.inner_text("#saveQuick") == ("儲存" if chinese else "Save")
    assert page.is_visible("#saveQuick #dirtyMark")
    assert page.input_value("#text") == "安王" and page.evaluate("designIsDirty()")
    page.press("#text", "Enter")
    wait("s.inscriptionText==='安王'")
    click("saveQuick")
    for name, value in [
        ("title", "Fox"),
        ("englishName", "Longevity"),
        ("chineseName", "長壽"),
        ("description", "garden"),
    ]:
        page.fill("#sealEdit [name=" + name + "]", value)
    click("sealSubmit")
    wait("!designIsDirty()")
    raw = page.evaluate("DesignFile.encode(s,G)")
    click("newSeal")
    click("mySeals")
    for term in ["fox", "longevity", "長壽", "安王", "garden"]:
        page.fill("#sealQuery", term)
        assert page.locator(".saved-card").count() == 1
    page.select_option("#sealFilter", "finished")
    page.wait_for_selector("#sealsNoResults")
    click("sealClear")
    page.wait_for_selector(".saved-card img")
    wait("document.querySelector('.saved-card img').naturalWidth>0")
    page.select_option("#sealShape", "square")
    assert page.locator(".saved-card").count() == 1
    assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
    assert page.evaluate(
        "document.querySelector('#sealsDialog').scrollWidth<=document.querySelector('#sealsDialog').clientWidth"
    )
    page.click(".saved-card")
    page.wait_for_selector("#sealPicture img")
    assert page.inner_text("#sealDimensions") == ""
    separator = "、" if chinese else ", "
    assert page.inner_text("#sealNames") == separator.join(["Longevity", "長壽", "安王"])
    shape, status, updated = page.inner_text("#sealInfo").split(" · ")
    assert shape and status
    assert ("年" in updated and "月" in updated) if chinese else ", " in updated
    click("sealEditDetails")
    assert page.input_value("#sealEdit [name=description]") == "garden"
    page.fill("#sealEdit [name=description]", "orchard")
    click("sealSubmit")
    wait("$('sealNotes').textContent==='orchard' && !$('sealSave').open")
    assert page.evaluate("!savedSeals.current() && s.inscriptionText==='王安'")
    click("sealOpen")
    wait("s.inscriptionText==='安王'")
    assert page.evaluate("DesignFile.encode(s,G)") == raw
    click("editSeal")
    page.fill("#sealEdit [name=chineseName]", "安王")
    page.select_option("#sealEdit [name=status]", "finished")
    click("sealSubmit")
    page.wait_for_selector("#sealEdit", state="hidden")
    click("mySeals")
    page.select_option("#sealFilter", "finished")
    assert separator in page.inner_text(".saved-card small")
    page.click(".saved-card")
    assert page.inner_text("#sealNames") == separator.join(["Longevity", "安王"])
    page.keyboard.press("Escape")
    assert page.locator(".saved-card").evaluate("e=>e===document.activeElement")
    click("sealsClose")
    # A stale tab sees a conflict and can save a separate copy.
    page.fill("#text", "王王")
    page.press("#text", "Enter")
    click("matchApply")
    wait("s.inscriptionText==='王王'")
    page.route("**/seals/*", lambda route: route.fulfill(status=409, json={}), times=1)
    click("saveQuick")
    assert "Fox" in page.inner_text("#sealHeading")
    click("sealSubmit")
    wait("$('sealFeedback').textContent===tr('sealConflict')")
    assert page.evaluate("designIsDirty()")
    click("sealCopy")
    page.wait_for_selector("#sealEdit", state="hidden")
    wait("!designIsDirty()")
    click("mySeals")
    page.wait_for_selector(".saved-card:nth-child(2)")
    assert page.locator(".saved-card").count() == 2
    click("sealsClose")
    click("undo")
    assert page.evaluate("designIsDirty()")
    raw = page.evaluate("DesignFile.encode(s,G)")
    click("exportOpen")
    with page.expect_download() as svg:
        click("artExport")
    assert "<svg" in svg.value.path().read_text()
    if page.locator("#exportDialog").is_visible():
        click("exportClose")
    with page.expect_download() as download:
        click("designSave")
    assert download.value.path().read_text() == raw
    with page.expect_file_chooser() as picker:
        click("designOpen")
    picker.value.set_files(download.value.path())
    click("designApply")
    page.wait_for_selector("#designDialog", state="hidden")
    click("saveQuick")
    assert page.locator("#sealEdit [name=title]").input_value() != "Fox"
    page.keyboard.press("Escape")
    click("undo")
    assert page.evaluate("savedSeals.current()?.title") == "Fox"
    page.fill("#text", "未套用")
    page.once("dialog", lambda dialog: dialog.dismiss())
    click("accountOpen")
    click("signOut")
    assert page.input_value("#text") == "未套用"
    page.once("dialog", lambda dialog: dialog.accept())
    click("signOut")
    page.wait_for_selector("#accountOpen.account-avatar", state="detached")
    assert not page.locator("#mySeals").is_visible()
    assert page.evaluate("!savedSeals.current() && !history.length")
    assert not page.is_visible("#saveQuick")
    with page.expect_download() as local:
        click("designSave")
    assert local.value.suggested_filename.endswith(".sealcraft.json")
    assert not errors, errors
    context.close()


def regression(browser, origin, keys, case):
    context, page, errors, wait = studio(browser, origin, keys[case], channel=case)
    page.wait_for_selector("#accountOpen.account-avatar")
    run = page.evaluate

    def use_session(name):
        set_session(context, origin, keys[name])

    def switch(name="other"):
        use_session(name)
        run("document.dispatchEvent(new Event('visibilitychange'))")
        wait(f"$('accountAddress').textContent==='{name}@example.invalid'")

    def file_action(name):
        page.click("#fileTrigger")
        page.click("#" + name)

    def save():
        page.click("#saveQuick")
        page.click("#sealSubmit")

    # Hold a response only after the database has committed.
    def delay(method):
        run(
            """method => {
          const original=window.fetch;
          window.fetch=async (url,options)=>{
            const response=await original(url,options);
            if(String(url).startsWith('/seals/') && (method==='DETAIL'?url!=='/seals/':(options?.method||"GET")===method)){
              window.fetch=original;
              if(!response.ok)throw Error(response.status);
              const data=await response.json();
              await new Promise(resolve=>window.release=resolve);
              return {ok:true,json:async()=>data};
            }
            return response;
          };
        }""",
            method,
        )

    page.fill("#text", "安王")
    page.press("#text", "Enter")
    wait("s.inscriptionText==='安王'")

    def pause_cards():
        run("""() => {
          const observe=IntersectionObserver.prototype.observe;
          IntersectionObserver.prototype.observe=function(node){
            if(node.id==='sealPicture')observe.call(this,node);
          };
        }""")

    def reopen(title):
        page.click("#mySeals")
        page.locator(".saved-card").filter(has_text=title).click()
        page.click("#sealOpen")
        wait(f"savedSeals.current()?.title==='{title}' && !$('sealDetail').open")

    def write(title, raw, previous=None):
        return run(
            """async ([title,document,previous])=>{
          const auth=await (await fetch('/auth/session')).json();
          const body={title,document,status:'draft',englishName:'',chineseName:'',description:'',preview:''};
          if(previous)body.revision=previous.revision;
          const response=await fetch('/seals/'+(previous?.id||''),{
            method:'POST',body:JSON.stringify(body),
            headers:{'Content-Type':'application/json','X-CSRFToken':auth.csrf,
                     'X-Seal-Session':auth.sealSession,'Idempotency-Key':crypto.randomUUID()}
          });
          if(!response.ok)throw Error(response.status);
          return response.json();
        }""",
            [title, raw, previous],
        )

    def private_source():
        run("""() => {
          const source=Object.fromEntries('title creator holder provider dataset record sourceId license notice'.split(' ').map(k=>[k,'Synthetic']));
          Object.assign(source,{url:'https://example.invalid',cropSha256:'a'.repeat(64),svgSha256:'b'.repeat(64)});
          const record={id:'private',character:p().char,readingStatus:'source_label',path:'M0 0 L10 0 L10 10 Z',fillRule:'evenodd',source};
          const form=SourceForms.glyph(record);
          G.push(form);
          C.choose(s,G,form.id);
        }""")

    if case in (
        "draft-403",
        "file-403",
        "draft-pending",
        "file-pending",
        "after-private",
    ):
        if case == "after-private":
            private_source()
            save()
            wait("!!savedSeals.current()")
            file_action("newSeal")
            assert run("!G.some(g=>g.sourceRecord?.id==='private')")
        if case.startswith("file-"):
            raw = run("DesignFile.encode(s,G)")
            file_action("designOpen")
            page.set_input_files(
                "#designInput",
                {
                    "name": "local.sealcraft.json",
                    "mimeType": "application/json",
                    "buffer": raw.encode(),
                },
            )
            page.click("#designApply")
            wait("!$('designDialog').open")
        before = run("s.positions[0].scale")
        run("action('adjust',()=>s.positions[0].scale=0.8)")
        raw = run("DesignFile.encode(s,G)")
        assert run("designIsDirty() && !savedSeals.current()")
        depth = run("history.length")
        peer = context.new_page()
        peer.goto(origin)
        peer.wait_for_selector("#accountOpen.account-avatar")
        peer.click("#accountOpen")
        if case.endswith("-pending"):
            # Keep a rejected submission in flight while logout reaches Studio.
            page.route(
                "**/seals/",
                lambda route: route.continue_(
                    headers={**route.request.headers, "x-csrftoken": "invalid"}
                ),
            )
            run("""() => {
              const send=window.fetch;
              window.fetch=async (...args)=>{
                const response=await send(...args);
                if(args[0]==='/seals/' && response.status===403){
                  window.fetch=send;
                  await new Promise(resolve=>window.release=resolve);
                }
                return response;
              };
            }""")
            save()
            wait("!!window.release")
        peer.click("#signOut")
        peer.wait_for_selector("#accountOpen.account-avatar", state="detached")
        if case.endswith("-403"):
            with page.expect_response("**/seals/") as rejected:
                save()
            assert rejected.value.status == 403
            page.click("#sealCancel")
            with page.expect_response("**/seals/") as denied:
                page.click("#mySeals")
            assert denied.value.status == 401
        wait("$('mySeals').hidden && !$('sealSave').open")
        if case.endswith("-pending"):
            assert run("DesignFile.encode(s,G)") == raw
            run("() => {release(); return new Promise(requestAnimationFrame)}")
        assert run("DesignFile.encode(s,G)") == raw
        assert run("designIsDirty() && !$('undo').disabled")
        assert run("history.length") == (1 if case == "after-private" else depth)
        with page.expect_download() as local:
            file_action("designSave")
        assert local.value.path().read_text() == raw
        page.click("#undo")
        assert run("s.positions[0].scale") == before
        if case == "after-private":
            assert run("!history.length && $('undo').disabled && !savedSeals.current()")
    elif case in ("lost-logout", "unauthorized", "late-401", "offline"):
        raw = run("DesignFile.encode(s,G)")
        write("Private", raw)
        page.reload()
        reopen("Private")
        assert run("!document.hidden && s.inscriptionText==='安王'")
        if case == "late-401":
            # Deliver a real anonymous response after another account starts work.
            context.clear_cookies()
            run("""() => {
              const original=window.fetch;
              window.fetch=async (...args)=>{
                const response=await original(...args);
                if(args[0]==='/seals/' && response.status===401){
                  window.fetch=original;
                  await new Promise(resolve=>window.release=resolve);
                }
                return response;
              };
            }""")
            page.click("#mySeals")
            wait("!!window.release")
            switch("replacement")
            write("New owner", raw)
            reopen("New owner")
            run("() => {release(); return new Promise(requestAnimationFrame)}")
            assert run("savedSeals.current()?.title==='New owner'")
            assert run(
                "$('accountAddress').textContent==='replacement@example.invalid'"
            )
        elif case == "offline":
            page.route("**/seals/", lambda r: r.abort())
            page.click("#mySeals")
            wait("$('sealsMessage').textContent===tr('sealFailure')")
            page.click("#sealsClose")
            page.route("**/auth/logout", lambda r: r.abort())
            page.route("**/auth/session", lambda r: r.abort())
            page.click("#accountOpen")
            with page.expect_event(
                "requestfailed", predicate=lambda req: req.url.endswith("/auth/session")
            ):
                page.click("#signOut")
            assert run("savedSeals.current()?.title==='Private'")
            assert run("DesignFile.encode(s,G)") == raw
        else:
            peer = context.new_page()
            peer.goto(origin)
            peer.wait_for_selector("#accountOpen.account-avatar")
            page.route("**/auth/session", lambda r: r.abort())
            if case == "lost-logout":
                page.click("#mySeals")
                page.wait_for_selector(".saved-card img")

                def drop(route):
                    response = route.fetch(max_redirects=0)
                    assert response.status == 200 and response.headers["x-seal-session"]
                    route.abort()

                peer.route("**/auth/logout", drop)
                peer.click("#accountOpen")
                with peer.expect_response("**/auth/session") as recovered:
                    peer.click("#signOut")
                assert recovered.value.json()["sealSession"] is None
            else:
                peer.route("**/auth/session", lambda r: r.abort())
                context.clear_cookies()
                with page.expect_response("**/seals/") as denied:
                    page.click("#mySeals")
                assert denied.value.status == 401
            wait(
                "!savedSeals.current() && !$('sealsDialog').open && $('mySeals').hidden"
            )
            peer.wait_for_selector("#accountOpen.account-avatar", state="detached")
            assert run(
                "!history.length && !$('accountAddress').textContent && !$('sealGrid').childElementCount"
            )
            with page.expect_download() as export:
                file_action("designSave")
            assert (
                json.loads(export.value.path().read_text())["state"]["inscriptionText"]
                == "王安"
            )
    elif case == "quiet-peer":
        save()
        wait("!!savedSeals.current()")
        sender = context.new_page()
        sender.goto(origin)
        sender.click("#accountOpen.account-avatar")
        with sender.expect_response("**/auth/logout") as logout:
            sender.click("#signOut")
        assert logout.value.status == 200
        run("document.dispatchEvent(new Event('visibilitychange'))")
        wait("!savedSeals.current() && $('mySeals').hidden && !history.length")
        assert run("s.inscriptionText==='王安'")
    elif case == "rejected":
        save()
        wait("!!savedSeals.current()")
        before = run("savedSeals.current().id")
        page.route(
            "**/auth/logout",
            lambda r: r.continue_(
                headers={**r.request.headers, "x-csrftoken": "invalid"}
            ),
        )
        run("""() => {
          window.notices=[];
          BroadcastChannel.prototype.postMessage=m=>notices.push(m);
        }""")
        page.click("#accountOpen")
        with (
            page.expect_response("**/auth/logout") as response,
            page.expect_request_finished(lambda req: req.url.endswith("/auth/session")),
        ):
            page.click("#signOut")
        assert response.value.status == 403
        assert run("!notices.length && s.inscriptionText==='安王'")
        assert run("savedSeals.current()?.id") == before
    elif case in (
        "logout",
        "logout-peer",
        "held-refresh",
        "logout-stale",
        "panels",
        "absent",
        "throwing",
    ):
        save()
        wait("!!savedSeals.current()")
        run("""() => {
          setTab('style');
          $('showOrder').checked=true;
          setTab('layout');
          setTab('advanced');
          setTab('face');
        }""")
        assert run(
            "!!document.querySelector('#layouts svg') && !!document.querySelector('#stylePresets svg')"
        )
        if case != "panels":
            sender = page
            if case not in ("logout", "absent", "throwing"):
                # A stale sender can display a different login than the cookie now shared by both tabs.
                if case == "logout-stale":
                    use_session("other")
                sender = context.new_page()
                sender.goto(origin)
                sender.wait_for_selector("#accountOpen.account-avatar")
                if case == "logout-stale":
                    use_session(case)
                    # Model a current token with stale displayed account details.
                    csrf = run(
                        "fetch('/auth/session').then(r=>r.json()).then(a=>a.csrf)"
                    )
                    sender.route(
                        "**/auth/logout",
                        lambda r: r.continue_(
                            headers={**r.request.headers, "x-csrftoken": csrf}
                        ),
                    )
            if case == "held-refresh":
                # Hold a successful refresh inside the session lock across logout.
                run("""() => {
                  const fetchNow=window.fetch;
                  window.fetch=async (...args)=>{
                    const response=await fetchNow(...args);
                    if(args[0]==='/auth/session'){
                      window.fetch=fetchNow;
                      const data=await response.json();
                      if(!data.sealSession)throw Error('Expected signed session');
                      await new Promise(resolve=>window.release=resolve);
                      return {ok:true,json:async()=>data};
                    }
                    return response;
                  };
                  document.dispatchEvent(new Event('visibilitychange'));
                }""")
                wait("typeof window.release==='function'")
            page.route("**/auth/session", lambda r: r.abort())
            sender.click("#accountOpen")
            with page.expect_event(
                "requestfailed", predicate=lambda req: req.url.endswith("/auth/session")
            ):
                sender.click("#signOut")
                if case == "held-refresh":
                    wait("!savedSeals.current() && $('mySeals').hidden")
                    run("release()")
            wait(
                "!savedSeals.current() && $('mySeals').hidden && !$('accountAddress').textContent"
            )
            assert run("!history.length && $('text').value==='王安'")
            with page.expect_download() as local:
                file_action("designSave")
            assert (
                json.loads(local.value.path().read_text())["state"]["inscriptionText"]
                == "王安"
            )
        else:
            switch()
        assert run(
            """!document.querySelector('#layouts svg,#orderPreview svg,#stylePresets svg,#polarities svg,#fontFamilies svg,#altForms svg,#guide svg')"""
        )
        assert run("!$('positions').textContent && !$('orderNote').textContent")
    elif case == "late-logout":
        sender = context.new_page()
        sender.goto(origin)
        sender.wait_for_selector("#accountOpen.account-avatar")
        # Delay delivery of the confirmed logout until a new session is active.
        sender.evaluate("""() => {
          const post=BroadcastChannel.prototype.postMessage;
          BroadcastChannel.prototype.postMessage=function(message){
            if(message.signedOut)window.deliver=()=>post.call(this,message);
          };
        }""")
        sender.click("#accountOpen")
        sender.click("#signOut")
        sender.wait_for_selector("#accountOpen.account-avatar", state="detached")
        use_session("renewed")
        with page.expect_request_finished(
            lambda req: req.url.endswith("/auth/session")
        ):
            run("new BroadcastChannel('sealcraft-auth').postMessage('changed')")
        page.fill("#text", "安王")
        page.press("#text", "Enter")
        wait("s.inscriptionText==='安王'")
        save()
        wait("!!savedSeals.current()")
        before = run("savedSeals.current().id")
        page.route("**/auth/session", lambda r: r.abort())
        with page.expect_event(
            "requestfailed", predicate=lambda req: req.url.endswith("/auth/session")
        ):
            sender.evaluate("deliver()")
        assert run("savedSeals.current()?.id") == before
        assert run("$('accountAddress').textContent==='late-logout@example.invalid'")
    elif case in ("revisit", "revisit-escape"):
        save()
        wait("!!savedSeals.current()")
        file_action("newSeal")
        before = run("DesignFile.encode(s,G)")
        page.click("#mySeals")
        page.click(".saved-card")
        page.wait_for_selector("#sealPicture img")
        delay("DETAIL")
        page.click("#sealOpen")
        wait("!!window.release")
        if case == "revisit":
            page.click("#sealBack")
        else:
            page.keyboard.press("Escape")
        page.click(".saved-card")
        run("() => {release(); return new Promise(requestAnimationFrame)}")
        wait("!$('sealOpen').disabled")
        assert run("!savedSeals.current() && $('sealDetail').open")
        assert run("DesignFile.encode(s,G)") == before
        page.click("#sealOpen")
        wait("!!savedSeals.current() && s.inscriptionText==='安王'")
    elif case == "degraded":
        assert run("!G.some(g=>g.sourceRecord) && !bundledSources.length")
        assert run("!!document.querySelector('#art svg')")
        result = run("""async () => {
          const r=await fetch('/api/catalog');
          return [r.status,(await r.json()).reason];
        }""")
        assert result == [503, "configuration_missing"]
        save()
        wait("!!savedSeals.current()")
        before = run("DesignFile.encode(s,G)")
        missing = json.loads(before)
        missing["state"]["positions"][0].update(
            autoForm=False,
            form=dict(kind="source", id="unavailable", traceChecksum="12345678"),
        )
        file_action("designOpen")
        page.set_input_files(
            "#designInput",
            {
                "name": "missing.sealcraft.json",
                "mimeType": "application/json",
                "buffer": json.dumps(missing).encode(),
            },
        )
        wait("$('designStatus').textContent===tr('designUnbundled')")
        assert run("$('designApply').disabled && !!savedSeals.current()")
        assert run("DesignFile.encode(s,G)") == before
    elif case == "legacy":
        # Construct a matching local trace with invented geometry.
        page.route(
            "**/legacy-source-record.js",
            lambda route: route.fulfill(
                content_type="application/javascript",
                body="""(()=>{
            const loops=[[[0,0],[10,0],[10,10],[0,10]]], size=10;
            const source=Object.fromEntries('title creator holder provider dataset record sourceId license notice'.split(' ').map(k=>[k,'Fixture']));
            Object.assign(source,{url:'https://example.invalid',cropSha256:'a'.repeat(64)});
            const shape={loops,svgSha256:'b'.repeat(64)};
            let h=2166136261;
            for(const c of JSON.stringify([size,loops,loops,loops]))h=Math.imul(h^c.charCodeAt(0),16777619);
            globalThis.SealCraftLegacySourceRecord={id:'fixture',character:'王',size,source,
              traceChecksum:(h>>>0).toString(16).padStart(8,'0'),variants:{soft:shape,balanced:shape,strict:shape}};
          })()""",
            ),
        )
        page.reload()
        page.wait_for_selector("#accountOpen.account-avatar")
        raw, art = run("""()=>{
          const t=C.create([],'王'), registry=[];
          Object.assign(t.positions[0],{autoForm:false,legacyRef:{kind:'source',id:'fixture',traceChecksum:SealCraftLegacySourceRecord.traceChecksum}});
          LegacySource.restore(t,registry);
          return [DesignFile.encode(t,registry),C.artworkSVG(t,registry,false)];
        }""")
        file_action("designOpen")

        def load(text):
            page.set_input_files(
                "#designInput",
                dict(
                    name="fixture.sealcraft.json",
                    mimeType="application/json",
                    buffer=text.encode(),
                ),
            )

        load(raw)
        page.click("#designApply")
        wait("!$('designDialog').open")
        assert run("C.artworkSVG(s,G,false)") == art
        with page.expect_download() as file:
            file_action("designSave")
        assert file.value.path().read_text() == raw
        mismatch = json.loads(raw)
        mismatch["state"]["positions"][0]["form"]["traceChecksum"] = "00000000"
        load(json.dumps(mismatch))
        wait("$('designStatus').textContent===tr('designTraceChanged')")
        assert run("$('designApply').disabled")
        page.click("#designClose")
        with page.expect_response(
            lambda r: r.url == origin + "/seals/" and r.request.method == "POST"
        ) as response:
            save()
        assert response.value.status == 400
        assert run("DesignFile.encode(s,G)") == raw
        assert run("C.artworkSVG(s,G,false)") == art
    elif case in ("snapshots", "pilot", "bad-pilot", "edits"):

        def snapshot(title):
            return run(
                """title=>{
              const trial=C.clone(s), pos=S.position(trial);
              const source=Object.fromEntries('title creator holder provider dataset record sourceId license notice'.split(' ').map(k=>[k,'Synthetic']));
              Object.assign(source,{title,url:'https://example.invalid',cropSha256:'a'.repeat(64),svgSha256:'b'.repeat(64)});
              const record={id:'private',character:pos.char,readingStatus:'source_label',path:'M0 0 L10 0 L10 10 Z',fillRule:'evenodd',source};
              const form=SourceForms.glyph(record), registry=G.concat(form);
              C.choose(trial,registry,form.id);
              return [DesignFile.encode(trial,registry), C.artworkSVG(trial,registry,false)];
            }""",
                title,
            )

        def check_snapshot(raw, artwork):
            assert run("DesignFile.encode(s,G)") == raw
            assert run("C.artworkSVG(s,G,false)") == artwork

        (first, art_first), (second, art_second) = snapshot("First"), snapshot("Second")
        assert "Synthetic — First" in art_first and "Synthetic — Second" in art_second
        row = write("First", first)
        write("Second", second)
        if case in ("pilot", "bad-pilot"):
            record = next(
                p["form"]["record"]
                for p in json.loads(first)["state"]["positions"]
                if p["form"] and p["form"]["kind"] == "source-svg"
            )
            record["source"]["title"] = "Pilot"
            record["path"] = "M0 0 L20 0 L0 10 Z"
            pack = dict(
                format="SealCraft-source-forms",
                version=1,
                forms=[record, {**record, "id": "extra"}],
            )
            if case == "bad-pilot":
                pack["forms"].append({**record, "path": "not a path"})
            page.route(
                "**/source-forms-pilot.js",
                lambda r: r.fulfill(
                    content_type="application/javascript",
                    body="globalThis.SealCraftSourceFormsPilot=" + json.dumps(pack),
                ),
            )
        page.reload()
        if case == "pilot":
            assert run("bundledSources.length===2")

        if case == "bad-pilot":
            assert not errors, errors
            assert run("!G.some(g=>g.sourceRecord) && !bundledSources.length")
            page.click("#libraryOpen")
            wait(
                "$('libraryStatus').textContent.includes('Could not load historical forms')"
            )
            assert "invalid" in page.inner_text("#libraryStatus")
            page.click("#libraryClose")
            page.click("#navTrigger")
            page.click("#language")
            page.click("#libraryOpen")
            wait("$('libraryStatus').textContent.includes('無效')")
            assert "無法載入歷史字形" in page.inner_text("#libraryStatus")
            assert "本機" not in page.inner_text("#libraryStatus")
            page.click("#libraryClose")
            page.click("#navTrigger")
            page.click("#language")

        reopen("First")
        check_snapshot(first, art_first)
        if case == "edits":
            doc = json.loads(first)
            pos = next(
                p
                for p in doc["state"]["positions"]
                if p["form"] and p["form"]["kind"] == "source-svg"
            )
            pos["edits"]["balanced"] = [[[1, 2], [3, 4]]]
            raw = json.dumps(doc)
            depth = run("history.length")
            file_action("designOpen")
            page.set_input_files(
                "#designInput",
                dict(
                    name="edited.sealcraft.json",
                    mimeType="application/json",
                    buffer=raw.encode(),
                ),
            )
            wait("$('designStatus').textContent || !$('designApply').disabled")
            assert run(
                "$('designApply').disabled && $('designStatus').textContent===tr('designNodeEdits')"
            )
            page.click("#designClose")
            # Simulate an existing account document accepted by an older decoder.
            page.route(
                "**/seals/" + row["id"],
                lambda route: route.fulfill(json={**row, "document": raw}),
            )
            page.click("#mySeals")
            page.locator(".saved-card").filter(has_text="First").click()
            page.click("#sealOpen")
            wait("$('sealError').textContent || !$('sealDetail').open")
            assert run("$('sealError').textContent===tr('designNodeEdits')")
            assert run("history.length") == depth
            assert run("savedSeals.current().id") == row["id"]
            check_snapshot(first, art_first)
            page.click("#sealBack")
            page.click("#sealsClose")
            page.unroute("**/seals/" + row["id"])
            run("p().nodes=[[1,2]]")
            page.click("#saveQuick")
            page.click("#sealSubmit")
            assert run("$('sealFeedback').textContent===tr('designNodeEdits')")
            page.click("#sealCancel")
            run("p().nodes=null")
        page.click("#mySeals")
        card = page.locator(".saved-card").filter(has_text="Second")
        card.locator("img").wait_for()
        check_snapshot(first, art_first)
        if case == "pilot":
            assert run(
                "G.some(g=>g.sourceRecord?.id==='extra') && bundledSources[0].sourceRecord.source.title==='Pilot'"
            )
        card.click()
        page.click("#sealOpen")
        wait("savedSeals.current()?.title==='Second'")
        check_snapshot(second, art_second)
        page.click("#undo")
        check_snapshot(first, art_first)
        reopen("Second")
        check_snapshot(second, art_second)
    elif case == "dismiss":
        first = write("Old", run("DesignFile.encode(s,G)"))
        pause_cards()
        page.click("#mySeals")
        page.wait_for_selector(".saved-card")
        write("New", run("DesignFile.encode(s,G)"), first)
        delay("DETAIL")
        page.click(".saved-card")
        wait("!!window.release")
        page.click("#sealBack")
        run("release()")
        wait("document.querySelector('.saved-card strong').textContent==='New'")
        assert not run("$('sealDetail').open")
    elif case in ("list", "detail"):
        first = write("Old", run("DesignFile.encode(s,G)"))
        page.reload()
        page.wait_for_selector("#accountOpen.account-avatar")
        delay("GET" if case == "list" else "DETAIL")
        page.click("#mySeals")
        wait("!!window.release")
        # The same seal changes while its list or card response is in flight.
        changed = run(
            "() => {const copy=C.clone(s);S.setDimensions(copy,50,45);return DesignFile.encode(copy,G)}"
        )
        write("New", changed, first)
        if case == "detail":
            page.click(".saved-card")
            page.wait_for_selector("#sealPicture img")
        run("() => {release(); return new Promise(requestAnimationFrame)}")
        page.wait_for_selector(".saved-card img")
        assert page.inner_text(".saved-card strong") == "New"
        if case == "list":
            page.click(".saved-card")
        page.wait_for_selector("#sealPicture img")
        assert page.inner_text("#sealDetailTitle") == "New"
        assert page.inner_text("#sealDimensions") == "50 × 45 mm"
        assert page.get_attribute("#sealPicture img", "src") == page.get_attribute(
            ".saved-card img", "src"
        )
        page.click("#sealOpen")
        wait("savedSeals.current()?.revision===2")
        assert run("DesignFile.encode(s,G)") == changed
    elif case in ("reload", "expired", "owner"):
        sent = []

        def capture(request):
            if request.method == "POST" and request.url == origin + "/seals/":
                sent.append(request.headers["idempotency-key"])

        page.on("request", capture)
        page.route("**/seals/", lambda r: (r.fetch(), r.abort()), times=1)
        save()
        wait("$('sealFeedback').textContent===tr('sealFailure')")
        assert run("!JSON.stringify(sessionStorage).includes('安王')")
        if case == "owner":
            use_session("other")
        elif case == "expired":
            page.add_init_script(
                "(()=>{const now=Date.now; Date.now=()=>now()+16*60*1000})()"
            )
        page.reload()
        page.wait_for_selector("#accountOpen.account-avatar")
        page.fill("#text", "安王")
        page.press("#text", "Enter")
        wait("s.inscriptionText==='安王'")
        save()
        wait("!!savedSeals.current()")
        page.click("#mySeals")
        page.wait_for_selector(".saved-card")
        assert len(sent) == 2
        assert (sent[0] == sent[1]) == (case == "reload")
        assert page.locator(".saved-card").count() == (2 if case == "expired" else 1)
        page.click("#sealsClose")
        file_action("saveAsNew")
        page.click("#sealSubmit")
        wait("!$('sealSave').open")
        page.click("#mySeals")
        page.wait_for_selector(".saved-card")
        assert sent[2] != sent[1]
        assert page.locator(".saved-card").count() == (3 if case == "expired" else 2)
    elif case in ("switch", "switch-edit"):
        private_source()
        delay("POST")
        save()
        wait("!!window.release")
        switch()
        if case == "switch-edit":
            run("action('adjust',()=>s.positions[0].scale=0.8)")
            edited = run("DesignFile.encode(s,G)")
        run("() => {release(); return new Promise(requestAnimationFrame)}")
        wait("!$('sealSubmit').disabled")
        if case == "switch-edit":
            assert run("!savedSeals.current() && designIsDirty() && !!history.length")
            assert run("DesignFile.encode(s,G)") == edited
            assert run("s.inscriptionText==='安王'")
        else:
            assert run(
                "!savedSeals.current() && !history.length && $('text').value==='王安'"
            )
            assert run("!G.some(g=>g.sourceRecord?.id==='private')")
    elif case == "retry":
        page.route("**/seals/", lambda r: (r.fetch(), r.abort()), times=1)
        save()
        wait("$('sealFeedback').textContent===tr('sealFailure')")
        page.click("#sealSubmit")
        wait("!!savedSeals.current()")
        page.click("#mySeals")
        page.wait_for_selector(".saved-card")
        assert page.locator(".saved-card").count() == 1
    elif case == "source":
        private_source()
        raw = run("DesignFile.encode(s,G)")
        save()
        wait("!!savedSeals.current()")
        page.reload()
        page.click("#mySeals")
        page.click(".saved-card")
        page.click("#sealOpen")
        wait("!!savedSeals.current()")
        assert run("DesignFile.encode(s,G)") == raw
        assert run("G.some(g=>g.sourceRecord?.id==='private')")
        run("changeText('安安王王')")
        page.wait_for_selector("#matchCards .match-card")
        switch()
        assert run("!$('matchCards').childElementCount")
        assert run("!G.some(g=>g.sourceRecord?.id==='private')")
        assert not page.locator('[data-source-form*="private"]').count()
    elif case == "delete":
        save()
        wait("!!savedSeals.current()")
        original = run("savedSeals.current().id")
        file_action("editSeal")
        page.fill("#sealEdit [name=title]", "Unsaved rename")
        page.click("#sealDelete")
        assert "安王" in page.inner_text("#deleteHeading")
        assert page.is_visible("#deleteCancel:focus")
        page.keyboard.press("Escape")
        assert page.input_value("#sealEdit [name=title]") == "Unsaved rename"
        page.click("#sealCancel")
        page.fill("#text", "未套用")
        page.click("#mySeals")
        page.click(".saved-card")
        page.click("#sealEditDetails")
        page.click("#sealDelete")
        page.route("**/seals/*/delete", lambda r: r.fulfill(status=409, json={}), times=1)
        page.click("#deleteConfirm")
        wait("$('deleteFeedback').textContent===tr('deleteConflict')")
        page.click("#deleteCancel")
        page.click("#sealDelete")
        page.click("#deleteConfirm")
        page.wait_for_selector("#sealsEmpty")
        page.click("#sealsClose")
        assert page.input_value("#text") == "未套用"
        assert run("!savedSeals.current() && designIsDirty()")
        page.fill("#text", "安王")
        page.click("#saveQuick")
        assert page.is_hidden("#sealDelete")
        page.click("#sealSubmit")
        wait("!!savedSeals.current()")
        assert run("savedSeals.current().id") != original
        file_action("editSeal")
        page.click("#sealDelete")
        page.click("#deleteConfirm")
        wait("!savedSeals.current() && !$('sealSave').open")
        page.click("#mySeals")
        page.wait_for_selector("#sealsEmpty")
    elif case == "details":
        save()
        wait("!!savedSeals.current()")
        page.fill("#text", "未套用")
        page.click("#mySeals")
        page.click(".saved-card")
        page.click("#sealEditDetails")
        page.fill("#sealEdit [name=title]", "Renamed")
        page.click("#sealSubmit")
        wait("$('sealDetailTitle').textContent==='Renamed'")
        page.click("#sealBack")
        assert page.inner_text(".saved-card strong") == "Renamed"
        page.wait_for_selector(".saved-card:focus")
        page.click("#sealsClose")
        assert page.inner_text("#activeSeal") == "Renamed"
        assert page.input_value("#text") == "未套用"
        assert run("designIsDirty() && savedSeals.current().revision===2")
    elif case == "template":
        save()
        wait("!!savedSeals.current()")
        original = run("savedSeals.current().id")
        raw = run("DesignFile.encode(s,G)")
        page.click("#mySeals")
        page.click(".saved-card")
        page.click("#sealTemplate")
        wait("!savedSeals.current()")
        page.fill("#text", "王王")
        page.press("#text", "Enter")
        wait("s.inscriptionText==='王王'")
        save()
        wait("!!savedSeals.current()")
        assert run("savedSeals.current().id") != original
        reopen("安王")
        assert run("savedSeals.current().id") == original
        assert run("savedSeals.current().revision") == 1
        assert run("DesignFile.encode(s,G)") == raw
    elif case in ("stored-preview", "large-preview"):
        run("s.dimensions={width:50,height:45}")
        if case == "large-preview":
            run("""() => {
              const layered=C.layered;
              C.layered=(...args)=>{
                const art=layered(...args);
                return args[2]==='card'?{...art,svg:art.svg+' '.repeat(262144)}:art;
              };
            }""")
        expected = run("C.layered(s,G,'card').svg")
        save()
        wait("!!savedSeals.current()")
        run("""() => {
          window.prepared=0;
          const prepare=prepareDesign;
          prepareDesign=(...args)=>{prepared++;return prepare(...args)};
        }""")
        page.click("#mySeals")
        page.wait_for_selector(".saved-card img")
        wait("document.querySelector('.saved-card img').naturalWidth>0")
        # Only a seal without a stored preview needs its fonts to draw the card.
        assert run("prepared") == (0 if case == "stored-preview" else 1)
        if case == "stored-preview":
            page.click(".saved-card")
            page.wait_for_selector("#sealPicture img")
            assert page.inner_text("#sealDimensions") == "50 × 45 mm"
            assert (
                page.evaluate(
                    """async id => {
              const {sealSession}=await (await fetch('/auth/session')).json();
              const headers={'X-Seal-Session':sealSession};
              return (await (await fetch('/seals/'+id+'/preview',{headers})).json()).preview;
            }""",
                    run("savedSeals.current().id"),
                )
                == expected
            )
    elif case == "backup":
        save()
        wait("!!savedSeals.current()")
        run("action('adjust',()=>s.positions[0].scale=0.8)")
        assert run("designIsDirty()")
        with page.expect_download():
            file_action("designSave")
        assert run("designIsDirty() && !$('dirtyMark').hidden")
        save()
        wait("savedSeals.current()?.revision===2 && !designIsDirty()")
    else:
        save()
        wait("!!savedSeals.current()")
        run("action('adjust',()=>s.positions[0].scale=0.8)")
        file_action("saveAsNew")
        page.fill("#sealEdit [name=title]", "Second")
        page.click("#sealSubmit")
        wait("savedSeals.current()?.title==='Second'")
        # Delay only the detail request, leaving card previews uncached.
        pause_cards()
        page.click("#mySeals")
        page.wait_for_selector(".saved-card")
        delay("GET")
        page.locator(".saved-card").first.click()
        wait("!!window.release")
        page.click("#sealBack")
        page.locator(".saved-card").last.click()
        page.wait_for_selector("#sealPicture img")
        expected = page.locator("#sealPicture img").get_attribute("src")
        run("() => {release(); return new Promise(requestAnimationFrame)}")
        assert page.locator("#sealPicture img").get_attribute("src") == expected
    assert not errors, errors
    context.close()


if __name__ == "__main__":
    empty_library = tempfile.TemporaryDirectory()
    os.environ["SEALCRAFT_DATA_ROOT"] = empty_library.name
    from login import PreviewHandler

    with ThreadedWSGIServer(("127.0.0.1", 0), PreviewHandler) as server:
        server.set_app(get_wsgi_application())
        settings.LOCAL_PORT = server.server_port
        call_command("migrate", verbosity=0, interactive=False)
        keys = {}
        for scenario in [
            (lang, width) for lang in (False, True) for width in (375, 1280)
        ]:
            user = get_user_model().objects.create_user(
                username=str(scenario), email=f"user{len(keys)}@example.invalid"
            )
            keys[scenario] = studio_cookies(user)
        cases = [
            "delete",
            "details",
            "template",
            "legacy",
            "edits",
            "bad-pilot",
            "degraded",
            "pilot",
            "logout",
            "draft-403",
            "file-403",
            "draft-pending",
            "file-pending",
            "after-private",
            "lost-logout",
            "unauthorized",
            "late-401",
            "offline",
            "quiet-peer",
            "absent",
            "throwing",
            "rejected",
            "logout-peer",
            "held-refresh",
            "logout-stale",
            "late-logout",
            "revisit",
            "revisit-escape",
            "panels",
            "snapshots",
            "list",
            "detail",
            "dismiss",
            "reload",
            "expired",
            "owner",
            "switch",
            "switch-edit",
            "source",
            "retry",
            "backup",
            "preview",
            "stored-preview",
            "large-preview",
        ]
        sessions = {}
        for case in [*cases, "other", "replacement"]:
            user = get_user_model().objects.create_user(
                username=case, email=case + "@example.invalid"
            )
            sessions[case] = studio_cookies(user)
            if case == "late-logout":
                sessions["renewed"] = studio_cookies(user)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            with sync_playwright() as playwright:
                browser = playwright.chromium.launch()
                homepage(browser, f"http://127.0.0.1:{server.server_port}")
                navigation(browser, f"http://127.0.0.1:{server.server_port}")
                for case in cases:
                    regression(
                        browser,
                        f"http://127.0.0.1:{server.server_port}",
                        sessions,
                        case,
                    )
                    print("Passed", case)
                for (chinese, width), key in keys.items():
                    exercise(
                        browser,
                        f"http://127.0.0.1:{server.server_port}",
                        chinese,
                        key,
                        width,
                    )
                    print("Passed", width, "zh-Hant" if chinese else "en")
                browser.close()
        finally:
            server.shutdown()
            thread.join()
