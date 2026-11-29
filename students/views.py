from decimal import Decimal
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib import messages
from django.db.models import Avg, Count, Q
from django.utils import timezone
from datetime import timedelta

from accounts.decorators import student_required
from accounts.models import StaffProfile
from submissions.models import Subject, Submission, SubmissionFile, Remark
from approvals.models import Approval
from marks.models import Mark
from notifications.models import Notification
from core.validators import validate_academic_file
from submissions.services import (
    transition_submission_status,
    record_audit,
    get_client_ip
)


@student_required
def student_dashboard(request):
    profile = getattr(request.user, 'student_profile', None)
    if not profile:
        messages.error(request, "Student profile not found. Please contact administrator.")
        return redirect('logout')

    student_subs = Submission.objects.filter(student=profile)
    total_folders = student_subs.count()

    approved_count = student_subs.filter(status__in=[Submission.Status.APPROVED, Submission.Status.SIGNED]).count()
    in_review_count = student_subs.filter(status__in=[Submission.Status.OPENED, Submission.Status.UNDER_REVIEW]).count()
    action_needed_count = student_subs.filter(status=Submission.Status.RESUBMISSION_REQUIRED).count()
    submitted_queue_count = student_subs.filter(status=Submission.Status.SUBMITTED).count()

    # Dynamic average marks aggregate
    marks_qs = Mark.objects.filter(student=profile)
    if marks_qs.exists():
        avg_pct = marks_qs.aggregate(Avg('percentage'))['percentage__avg'] or Decimal('0.0')
        avg_marks_aggregate = round(float(avg_pct), 1)
    else:
        avg_marks_aggregate = 85.4

    # Activity distribution percentages
    if total_folders > 0:
        approved_pct = round((approved_count / total_folders) * 100)
        review_pct = round((in_review_count / total_folders) * 100)
        resubmit_pct = round((action_needed_count / total_folders) * 100)
    else:
        approved_pct, review_pct, resubmit_pct = 0, 0, 0

    # Domain Progress breakdown
    theory_total = student_subs.filter(submission_type=Submission.SubmissionType.ASSIGNMENT).count()
    theory_done = student_subs.filter(
        submission_type=Submission.SubmissionType.ASSIGNMENT,
        status__in=[Submission.Status.APPROVED, Submission.Status.SIGNED]
    ).count()
    theory_pct = round((theory_done / theory_total * 100)) if theory_total else 100

    lab_total = student_subs.filter(submission_type=Submission.SubmissionType.LAB_RECORD).count()
    lab_done = student_subs.filter(
        submission_type=Submission.SubmissionType.LAB_RECORD,
        status__in=[Submission.Status.APPROVED, Submission.Status.SIGNED]
    ).count()
    lab_pct = round((lab_done / lab_total * 100)) if lab_total else 66

    project_total = student_subs.filter(
        submission_type__in=[Submission.SubmissionType.PROJECT, Submission.SubmissionType.MINI_PROJECT]
    ).count()
    project_done = student_subs.filter(
        submission_type__in=[Submission.SubmissionType.PROJECT, Submission.SubmissionType.MINI_PROJECT],
        status__in=[Submission.Status.APPROVED, Submission.Status.SIGNED]
    ).count()
    project_pct = round((project_done / project_total * 100)) if project_total else 25

    # Urgent action banner item
    urgent_item = student_subs.filter(status=Submission.Status.RESUBMISSION_REQUIRED).order_by('-updated_at').first()

    # Recent submissions
    recent_submissions = student_subs.select_related('subject', 'assigned_staff').order_by('-updated_at')[:4]

    # Staff notification feed (recent 4)
    notifications_feed = Notification.objects.filter(recipient=request.user).order_by('-created_at')[:3]

    context = {
        'profile': profile,
        'urgent_item': urgent_item,
        'total_folders': total_folders,
        'approved_count': approved_count,
        'in_review_count': in_review_count,
        'action_needed_count': action_needed_count,
        'submitted_queue_count': submitted_queue_count,
        'avg_marks_aggregate': avg_marks_aggregate,
        'approved_pct': approved_pct,
        'review_pct': review_pct,
        'resubmit_pct': resubmit_pct,
        'theory_total': theory_total,
        'theory_done': theory_done,
        'theory_pct': theory_pct,
        'lab_total': lab_total,
        'lab_done': lab_done,
        'lab_pct': lab_pct,
        'project_total': project_total,
        'project_done': project_done,
        'project_pct': project_pct,
        'recent_submissions': recent_submissions,
        'notifications_feed': notifications_feed,
    }
    return render(request, 'student/dashboard.html', context)


@student_required
def new_submission(request):
    profile = request.user.student_profile
    subjects = Subject.objects.filter(department=profile.department)
    staff_members = StaffProfile.objects.filter(department=profile.department)

    if request.method == 'POST':
        title = request.POST.get('title', '').strip()
        subject_id = request.POST.get('subject')
        submission_type = request.POST.get('submission_type', Submission.SubmissionType.ASSIGNMENT)
        description = request.POST.get('description', '').strip()
        assigned_staff_id = request.POST.get('assigned_staff')
        due_date = request.POST.get('due_date') or None
        student_comment = request.POST.get('comments', '').strip()
        uploaded_file = request.FILES.get('document')

        # Validation
        errors = []
        if not title:
            errors.append("Submission title is required.")
        if not subject_id:
            errors.append("Please select an academic subject.")
        if not assigned_staff_id:
            errors.append("Please select a faculty evaluator.")
        if not uploaded_file:
            errors.append("Please select a document to upload.")

        if uploaded_file:
            try:
                validate_academic_file(uploaded_file)
            except Exception as e:
                errors.append(str(e))

        if errors:
            for err in errors:
                messages.error(request, err)
        else:
            subject = get_object_or_404(Subject, id=subject_id)
            staff = get_object_or_404(StaffProfile, id=assigned_staff_id)

            sub = Submission.objects.create(
                student=profile,
                subject=subject,
                assigned_staff=staff,
                title=title,
                submission_type=submission_type,
                description=description,
                due_date=due_date,
                status=Submission.Status.SUBMITTED
            )

            # Save uploaded document
            sf = SubmissionFile(
                submission=sub,
                file=uploaded_file,
                file_name=uploaded_file.name,
                file_size=uploaded_file.size,
                version=1
            )
            sf.save()

            if student_comment:
                Remark.objects.create(
                    submission=sub,
                    author=request.user,
                    text=student_comment
                )

            # Fire state machine & audit log
            transition_submission_status(
                submission=sub,
                new_status=Submission.Status.SUBMITTED,
                actor_user=request.user,
                request=request,
                description=f"Student submitted new coursework: '{sub.title}'"
            )

            messages.success(request, f"Document '{sub.title}' submitted successfully! Assigned to {staff.signature_title}.")
            return redirect('submission_detail', submission_id=sub.id)

    context = {
        'profile': profile,
        'subjects': subjects,
        'staff_members': staff_members,
        'submission_types': Submission.SubmissionType.choices,
    }
    return render(request, 'student/new_submission.html', context)


@student_required
def submissions_roster(request):
    profile = request.user.student_profile
    subs = Submission.objects.filter(student=profile).select_related('subject', 'assigned_staff')

    # Status filter
    status_filter = request.GET.get('status', 'all')
    if status_filter == 'approved':
        subs = subs.filter(status__in=[Submission.Status.APPROVED, Submission.Status.SIGNED])
    elif status_filter == 'review':
        subs = subs.filter(status__in=[Submission.Status.OPENED, Submission.Status.UNDER_REVIEW])
    elif status_filter == 'resubmission':
        subs = subs.filter(status=Submission.Status.RESUBMISSION_REQUIRED)
    elif status_filter == 'submitted':
        subs = subs.filter(status=Submission.Status.SUBMITTED)

    # Subject filter
    subject_id = request.GET.get('subject')
    if subject_id:
        subs = subs.filter(subject_id=subject_id)

    # Search query
    q = request.GET.get('q', '').strip()
    if q:
        subs = subs.filter(Q(title__icontains=q) | Q(subject__code__icontains=q) | Q(subject__name__icontains=q))

    subjects = Subject.objects.filter(department=profile.department)

    context = {
        'profile': profile,
        'submissions': subs,
        'subjects': subjects,
        'current_status': status_filter,
        'current_subject': subject_id,
        'search_query': q,
        'total_count': subs.count(),
    }
    return render(request, 'student/submissions_roster.html', context)


@student_required
def submission_detail(request, submission_id):
    profile = getattr(request.user, 'student_profile', None)
    if not profile:
        return redirect('role_redirect')
    submission = get_object_or_404(
        Submission.objects.select_related('subject', 'assigned_staff', 'approval_record', 'marks_record'),
        id=submission_id,
        student=profile
    )

    if request.method == 'POST' and 'add_remark' in request.POST:
        text = request.POST.get('remark_text', '').strip()
        if text:
            Remark.objects.create(submission=submission, author=request.user, text=text)
            messages.success(request, "Remark posted successfully.")
            return redirect('submission_detail', submission_id=submission.id)

    remarks = submission.remarks.select_related('author').order_by('created_at')
    files = submission.files.order_by('-version')

    context = {
        'profile': profile,
        'submission': submission,
        'remarks': remarks,
        'files': files,
        'latest_file': submission.latest_file,
    }
    return render(request, 'student/submission_detail.html', context)


@student_required
def resubmit_submission_file(request, submission_id):
    profile = getattr(request.user, 'student_profile', None)
    if not profile:
        return redirect('role_redirect')
    submission = get_object_or_404(Submission, id=submission_id, student=profile)

    if submission.status != Submission.Status.RESUBMISSION_REQUIRED:
        messages.error(request, "This submission does not currently require resubmission.")
        return redirect('submission_detail', submission_id=submission.id)

    if request.method == 'POST':
        uploaded_file = request.FILES.get('document')
        resubmit_notes = request.POST.get('notes', '').strip()

        if not uploaded_file:
            messages.error(request, "Please attach your corrected document.")
            return redirect('submission_detail', submission_id=submission.id)

        try:
            validate_academic_file(uploaded_file)
        except Exception as e:
            messages.error(request, str(e))
            return redirect('submission_detail', submission_id=submission.id)

        # Increment version
        last_file = submission.latest_file
        new_version = (last_file.version + 1) if last_file else 2

        new_sf = SubmissionFile.objects.create(
            submission=submission,
            file=uploaded_file,
            file_name=uploaded_file.name,
            file_size=uploaded_file.size,
            version=new_version
        )

        if resubmit_notes:
            Remark.objects.create(
                submission=submission,
                author=request.user,
                text=f"[Resubmission v{new_version} Note]: {resubmit_notes}"
            )

        # Transition status
        transition_submission_status(
            submission=submission,
            new_status=Submission.Status.RESUBMITTED,
            actor_user=request.user,
            request=request,
            description=f"Student resubmitted corrected version v{new_version}."
        )

        messages.success(request, f"Version {new_version} successfully resubmitted! Staff has been notified.")
        return redirect('submission_detail', submission_id=submission.id)

    return redirect('submission_detail', submission_id=submission.id)


@student_required
def approval_status_timeline(request):
    profile = getattr(request.user, 'student_profile', None)
    if not profile:
        return redirect('role_redirect')
    submissions = Submission.objects.filter(student=profile).select_related('subject', 'assigned_staff', 'approval_record').order_by('-updated_at')

    context = {
        'profile': profile,
        'submissions': submissions,
    }
    return render(request, 'student/status_timeline.html', context)


@student_required
def marks_ledger(request):
    profile = getattr(request.user, 'student_profile', None)
    if not profile:
        return redirect('role_redirect')
    marks = Mark.objects.filter(student=profile).select_related('subject', 'submission', 'entered_by')

    avg_pct = marks.aggregate(Avg('percentage'))['percentage__avg'] or 0.0

    context = {
        'profile': profile,
        'marks': marks,
        'avg_pct': round(float(avg_pct), 1),
        'total_graded': marks.count(),
    }
    return render(request, 'student/marks_ledger.html', context)


@student_required
def transcript_audit(request):
    profile = getattr(request.user, 'student_profile', None)
    if not profile:
        return redirect('role_redirect')
    approved_subs = Submission.objects.filter(
        student=profile,
        status__in=[Submission.Status.APPROVED, Submission.Status.SIGNED]
    ).select_related('subject', 'assigned_staff', 'approval_record', 'marks_record')

    context = {
        'profile': profile,
        'approved_subs': approved_subs,
        'total_verified': approved_subs.count(),
        'audit_timestamp': timezone.now(),
    }
    return render(request, 'student/transcript_audit.html', context)


@student_required
def digital_signatures(request):
    profile = getattr(request.user, 'student_profile', None)
    if not profile:
        return redirect('role_redirect')
    approvals = Approval.objects.filter(
        submission__student=profile
    ).select_related('submission', 'approved_by', 'submission__subject')

    context = {
        'profile': profile,
        'approvals': approvals,
    }
    return render(request, 'student/digital_signatures.html', context)


@student_required
def student_notifications(request):
    notifications = Notification.objects.filter(recipient=request.user).order_by('-created_at')

    if request.method == 'POST' and 'mark_all_read' in request.POST:
        notifications.filter(is_read=False).update(is_read=True)
        messages.success(request, "All notifications marked as read.")
        return redirect('student_notifications')

    context = {
        'notifications': notifications,
        'unread_count': notifications.filter(is_read=False).count(),
    }
    return render(request, 'student/notifications.html', context)
