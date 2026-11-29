from functools import wraps
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.shortcuts import redirect
from django.contrib import messages


def student_required(view_func):
    @wraps(view_func)
    @login_required
    def _wrapped_view(request, *args, **kwargs):
        if request.user.is_student() and hasattr(request.user, 'student_profile'):
            return view_func(request, *args, **kwargs)
        messages.error(request, "Access restricted to Student accounts only.")
        return redirect('role_redirect')
    return _wrapped_view


def staff_required(view_func):
    @wraps(view_func)
    @login_required
    def _wrapped_view(request, *args, **kwargs):
        if request.user.is_staff_member() and hasattr(request.user, 'staff_profile'):
            return view_func(request, *args, **kwargs)
        messages.error(request, "Access restricted to Staff / Faculty evaluators only.")
        return redirect('role_redirect')
    return _wrapped_view


def admin_required(view_func):
    @wraps(view_func)
    @login_required
    def _wrapped_view(request, *args, **kwargs):
        if request.user.is_admin_user() or request.user.is_superuser:
            return view_func(request, *args, **kwargs)
        messages.error(request, "Administrative authorization required.")
        return redirect('role_redirect')
    return _wrapped_view
