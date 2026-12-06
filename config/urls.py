from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.urls import include, path

from bookings.ratelimit import rate_limit

admin.site.site_header = "Martin Protocol — Admin"
admin.site.site_title = "Martin Protocol"
admin.site.index_title = "Bookings and website content"

urlpatterns = [
    # Caps admin sign-in attempts per IP, whatever usernames are tried.
    path(settings.ADMIN_URL + "login/", rate_limit("admin-login")(admin.site.login)),
    path(settings.ADMIN_URL, admin.site.urls),
    path("portal/", include("portal.urls")),
    path("api/", include("bookings.urls")),
    path("", include("website.urls")),
]
# Development only (returns nothing when DEBUG=False).
urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
