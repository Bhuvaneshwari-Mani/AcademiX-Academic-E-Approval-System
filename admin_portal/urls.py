from django.urls import path
from admin_portal import views

urlpatterns = [
    path('dashboard/', views.admin_dashboard, name='admin_dashboard'),
    path('submissions/', views.admin_submissions, name='admin_submissions'),
    path('audit-logs/', views.admin_audit_logs, name='admin_audit_logs'),
]
