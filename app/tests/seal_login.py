"""Create synthetic Studio credentials via the same session rotation as sign-in."""


def studio_cookies(user):
    from accounts.guard import LoginSessions, bootstrap, complete_login
    from django.db import transaction
    from django.http import HttpResponse
    from django.test import RequestFactory

    middleware = LoginSessions(lambda request: HttpResponse())
    request = RequestFactory().get("/auth/session")
    middleware.process_request(request)
    response = HttpResponse()
    bootstrap(request, response)
    user.backend = "django.contrib.auth.backends.ModelBackend"
    with transaction.atomic():
        complete_login(request, user)
    middleware.process_response(request, response)
    return {
        name: cookie.value for name, cookie in response.cookies.items() if cookie.value
    }
