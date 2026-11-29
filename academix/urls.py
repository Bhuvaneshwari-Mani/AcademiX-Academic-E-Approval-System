"""
URL configuration for academix project.
"""

from django.contrib import admin
from django.urls import path, include
from django.conf import settings
from django.conf.urls.static import static
from django.shortcuts import redirect
from accounts.views import role_redirect_view

urlpatterns = [
    # Root redirects to role-based dashboard or login
    path('', role_redirect_view, name='home'),

    # Django Admin
    path('django-admin/', admin.site.urls),

    # Authentication & Accounts
    path('accounts/', include('accounts.urls')),

    # Role Portals
    path('student/', include('students.urls')),
    path('staff/', include('staff.urls')),
    path('admin-portal/', include('admin_portal.urls')),
]

# Serve media and static files in development
if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
    urlpatterns += static(settings.STATIC_URL, document_root=settings.STATIC_ROOT)
