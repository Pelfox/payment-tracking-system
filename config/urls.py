from django.conf import settings
from django.contrib import admin
from django.urls import include, path

from payments.views import payment_receipt

handler404 = "homepage.views.page_not_found"

urlpatterns = [
    path("admin/", admin.site.urls),
    path("", include("homepage.urls")),
    path("payments/", include("payments.urls")),
    path("users/", include("users.urls")),
    path("media/<path:receipt_name>", payment_receipt, name="payment_receipt"),
]

if settings.DEBUG_TOOLBAR_ENABLED:
    urlpatterns += [path("__debug__/", include("debug_toolbar.urls"))]
