"""Project-level URL configuration for Bharat Heritage Hub."""
from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.urls import include, path

# Customise the admin panel headings
admin.site.site_header = 'Herix Administration'
admin.site.site_title = 'Herix Admin'
admin.site.index_title = 'Manage Cultural Content'

urlpatterns = [
    path('admin/', admin.site.urls),
    path('accounts/', include('accounts.urls')),   # register, login, logout, profile
    path('', include('heritage.urls')),            # all heritage pages
]

# Serve uploaded images during development
if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
