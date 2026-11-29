from django.shortcuts import render, redirect
from django.contrib.auth import authenticate, login, logout
from django.contrib import messages
from accounts.models import User


def login_view(request):
    if request.user.is_authenticated:
        return redirect('role_redirect')

    if request.method == 'POST':
        username = request.POST.get('username', '').strip()
        password = request.POST.get('password', '')

        user = authenticate(request, username=username, password=password)
        if user is not None:
            login(request, user)
            messages.success(request, f"Welcome back, {user.get_full_name() or user.username}!")
            return redirect('role_redirect')
        else:
            messages.error(request, "Invalid username or password. Please verify your institutional credentials.")

    return render(request, 'accounts/login.html')


def logout_view(request):
    logout(request)
    messages.info(request, "You have been securely signed out of AcademiX Portal.")
    return redirect('login')


def role_redirect_view(request):
    if not request.user.is_authenticated:
        return redirect('login')

    if request.user.is_admin_user():
        return redirect('admin_dashboard')
    elif request.user.is_staff_member():
        return redirect('staff_dashboard')
    else:
        return redirect('student_dashboard')
