from django.shortcuts import render, redirect, get_object_or_404
from django.contrib import messages
from django.db.models import Count, Q

from accounts.decorators import admin_required
from accounts.models import User, Department, StudentProfile, StaffProfile
from submissions.models import Submission, Subject
from approvals.models import Approval
from audit.models import AuditLog


@admin_required
def admin_dashboard(request):
    total_students = StudentProfile.objects.count()
    total_staff = StaffProfile.objects.count()
    total_subjects = Subject.objects.count()
    total_submissions = Submission.objects.count()

    approved_count = Submission.objects.filter(status__in=[Submission.Status.APPROVED, Submission.Status.SIGNED]).count()
    approval_rate = round((approved_count / total_submissions * 100), 1) if total_submissions > 0 else 0.0

    departments = Department.objects.annotate(
        students_count=Count('students', distinct=True),
        faculty_count=Count('faculty', distinct=True),
        subjects_count=Count('subjects', distinct=True)
    )

    recent_audits = AuditLog.objects.select_related('user', 'submission').order_by('-timestamp')[:8]

    context = {
        'total_students': total_students,
        'total_staff': total_staff,
        'total_subjects': total_subjects,
        'total_submissions': total_submissions,
        'approved_count': approved_count,
        'approval_rate': approval_rate,
        'departments': departments,
        'recent_audits': recent_audits,
    }
    return render(request, 'admin_portal/dashboard.html', context)


@admin_required
def admin_submissions(request):
    subs = Submission.objects.select_related('student', 'subject', 'assigned_staff', 'approval_record').all()

    status_filter = request.GET.get('status', 'all')
    if status_filter != 'all':
        subs = subs.filter(status=status_filter)

    q = request.GET.get('q', '').strip()
    if q:
        subs = subs.filter(
            Q(title__icontains=q) |
            Q(student__reg_no__icontains=q) |
            Q(subject__code__icontains=q) |
            Q(assigned_staff__signature_title__icontains=q)
        )

    context = {
        'submissions': subs,
        'current_status': status_filter,
        'search_query': q,
        'total_count': subs.count(),
        'status_choices': Submission.Status.choices,
    }
    return render(request, 'admin_portal/all_submissions.html', context)


@admin_required
def admin_audit_logs(request):
    logs = AuditLog.objects.select_related('user', 'submission').all()

    action_filter = request.GET.get('action', 'all')
    if action_filter != 'all':
        logs = logs.filter(action__icontains=action_filter)

    q = request.GET.get('q', '').strip()
    if q:
        logs = logs.filter(
            Q(description__icontains=q) |
            Q(user__username__icontains=q) |
            Q(ip_address__icontains=q) |
            Q(submission__title__icontains=q)
        )

    context = {
        'logs': logs,
        'search_query': q,
        'action_filter': action_filter,
        'total_count': logs.count(),
    }
    return render(request, 'admin_portal/audit_logs.html', context)
