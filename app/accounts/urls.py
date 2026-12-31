from django.urls import path
from seals.sharing import share
from seals.views import delete_seal, designs, preview

from . import google, views

urlpatterns = [
    path("seals/", designs),
    path("seals/<uuid:pk>", designs),
    path("seals/<uuid:pk>/delete", delete_seal),
    path("seals/<uuid:pk>/preview", preview),
    path("seals/<uuid:pk>/share", share),
    path("auth/session", views.session),
    path("auth/email", views.send_code),
    path("auth/verify", views.verify),
    path("auth/logout", views.sign_out),
    path("auth/google", google.begin),
    path("auth/google/status", google.status),
    path("auth/google/cancel", google.cancel),
    path("auth/google/callback", google.callback, name="google_callback"),
]
