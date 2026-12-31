"""Exercise sharing through the loopback Studio and in-memory mailbox."""

import os
import tempfile
import threading

from browser_saved_seals import (
    ThreadedWSGIServer,
    call_command,
    get_user_model,
    get_wsgi_application,
    settings,
    studio,
    studio_cookies,
    sync_playwright,
)


def exercise(browser, origin):
    from allauth.account.models import EmailAddress
    from django.core import mail

    def credentials(name):
        user = get_user_model().objects.create_user(
            username=name, email=name + "@example.invalid"
        )
        EmailAddress.objects.create(
            user=user, email=user.email, verified=True, primary=True
        )
        return studio_cookies(user)

    def visit(name, width):
        from concurrent.futures import ThreadPoolExecutor

        with ThreadPoolExecutor() as pool:
            key = pool.submit(credentials, name).result()
        return studio(browser, origin, key, width)

    guest, page, errors, wait = studio(browser, origin, {}, 375)
    page.goto(origin + "/#my-seals")
    page.reload()
    page.wait_for_selector("#accountEmail:visible, #accountClose:visible")
    guest.close()
    context, page, errors, wait = visit("artist", 1280)
    page.click("#saveQuick")
    page.click("#sealSubmit")
    wait("!!savedSeals.current()")
    page.click("#mySeals")
    page.click(".saved-card")
    page.click("#sealShare")
    page.fill("#shareEmail", "friend@example.invalid")
    page.fill("#shareName", "Ricardo")
    page.fill("#shareMessage", "For your next painting!")
    assert "For your next painting!" in page.inner_text("#postcard")
    assert "王安" in page.inner_text("#postcard")
    page.wait_for_selector("#postcard img")
    for width, height in [(1280, 850), (320, 568), (375, 812)]:
        page.set_viewport_size({"width": width, "height": height})
        assert page.eval_on_selector(
            "#shareForm",
            """form => {
                const send = document.getElementById('shareSend');
                return form.scrollWidth <= form.clientWidth &&
                    form.getBoundingClientRect().bottom <= send.getBoundingClientRect().top;
            }""",
        )
        assert page.eval_on_selector("#shareDialog", "d=>d.scrollWidth<=d.clientWidth")
        assert page.eval_on_selector(
            "#shareSend", "b=>b.getBoundingClientRect().bottom <= innerHeight"
        )
    page.click("#shareSend")
    wait("!$('shareDialog').open")
    assert "sent" in page.inner_text("#shareResult").lower()
    assert len(mail.outbox) == 1
    expected = page.evaluate("C.artworkSVG(s,G)")
    svg = next(
        part
        for part in mail.outbox[0].message().walk()
        if part.get_content_type() == "image/svg+xml"
    )
    assert svg.get_payload(decode=True).decode() == expected
    assert not errors, errors
    context.close()
    context, page, errors, wait = visit("friend", 375)
    page.goto(origin + "/#my-seals")
    page.reload()
    page.wait_for_selector("#sealsDialog[open]")
    page.select_option("#sealOrigin", "mine")
    wait("!$('sealsNoResults').hidden")
    page.select_option("#sealOrigin", "shared")
    page.click(".saved-card")
    assert "For your next painting!" in page.inner_text("#receivedPostcard")
    assert "Ricardo" in page.inner_text("#receivedPostcard")
    page.click("#sealOpen")
    wait("!!savedSeals.current()")
    assert not errors, errors
    context.close()


if __name__ == "__main__":
    from login import PreviewHandler

    with (
        tempfile.TemporaryDirectory() as root,
        ThreadedWSGIServer(("127.0.0.1", 0), PreviewHandler) as server,
    ):
        os.environ["SEALCRAFT_DATA_ROOT"] = root
        server.set_app(get_wsgi_application())
        settings.LOCAL_PORT = server.server_port
        settings.EMAIL_BACKEND = "django.core.mail.backends.locmem.EmailBackend"
        settings.EMAIL_ENABLED = True
        call_command("migrate", verbosity=0, interactive=False)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        try:
            with sync_playwright() as p:
                browser = p.chromium.launch()
                exercise(browser, f"http://127.0.0.1:{server.server_port}")
                browser.close()
        finally:
            server.shutdown()
