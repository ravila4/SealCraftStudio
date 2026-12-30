from django.urls import path

from . import google, views

from seals.views import designs

urlpatterns = [
    path("seals/", designs),
    path("seals/<uuid:pk>", designs),
    path("auth/session", views.session),
    path("auth/email", views.send_code),
    path("auth/verify", views.verify),
    path("auth/logout", views.sign_out),
    path("auth/google", google.begin),
    path("auth/google/status", google.status),
    path("auth/google/cancel", google.cancel),
    path("auth/google/callback", google.callback, name="google_callback"),
]
