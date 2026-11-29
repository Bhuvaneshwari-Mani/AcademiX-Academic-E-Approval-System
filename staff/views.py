from decimal import Decimal
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib import messages
from django.db.models import Count, Q
from django.utils import timezone
from django.http import FileResponse, HttpResponse
import os
import tempfile

from accounts.decorators import staff_required
from submissions.models import Submission, SubmissionFile, Remark, Subject
from approvals.models import Approval
from marks.models import Mark
from submissions.services import (
    transition_submission_status,
    create_digital_approval_seal,
    record_audit
)
from submissions.document_preview import convert_to_pdf


@staff_required
def staff_dashboard(request):
    profile = getattr(request.user, 'staff_profile', None)
    if not profile:
        messages.error(request, "Staff profile record not found.")
        return redirect('logout')

    assigned_subs = Submission.objects.filter(assigned_staff=profile).select_related('student', 'subject')

    total_assigned = assigned_subs.count()
    pending_evaluations = assigned_subs.filter(
        status__in=[
            Submission.Status.SUBMITTED,
            Submission.Status.OPENED,
            Submission.Status.UNDER_REVIEW,
            Submission.Status.RESUBMITTED
        ]
    ).count()
    approved_count = assigned_subs.filter(
        status__in=[Submission.Status.APPROVED, Submission.Status.SIGNED]
    ).count()
    resubmissions_count = assigned_subs.filter(
        status=Submission.Status.RESUBMISSION_REQUIRED
    ).count()

    # Active review queue (top priority)
    queue = assigned_subs.filter(
        status__in=[
            Submission.Status.SUBMITTED,
            Submission.Status.RESUBMITTED,
            Submission.Status.OPENED,
            Submission.Status.UNDER_REVIEW
        ]
    ).order_by('updated_at')[:10]

    # Recently evaluated
    recently_evaluated = assigned_subs.filter(
        status__in=[Submission.Status.APPROVED, Submission.Status.SIGNED]
    ).order_by('-updated_at')[:5]

    context = {
        'profile': profile,
        'total_assigned': total_assigned,
        'pending_evaluations': pending_evaluations,
        'approved_count': approved_count,
        'resubmissions_count': resubmissions_count,
        'queue': queue,
        'recently_evaluated': recently_evaluated,
    }
    return render(request, 'staff/dashboard.html', context)


@staff_required
def staff_submissions(request):
    profile = request.user.staff_profile
    subs = Submission.objects.filter(assigned_staff=profile).select_related('student', 'subject', 'marks_record')

    status_filter = request.GET.get('status', 'all')
    if status_filter == 'pending':
        subs = subs.filter(status__in=[
            Submission.Status.SUBMITTED,
            Submission.Status.OPENED,
            Submission.Status.UNDER_REVIEW,
            Submission.Status.RESUBMITTED
        ])
    elif status_filter == 'approved':
        subs = subs.filter(status__in=[Submission.Status.APPROVED, Submission.Status.SIGNED])
    elif status_filter == 'resubmission':
        subs = subs.filter(status=Submission.Status.RESUBMISSION_REQUIRED)

    q = request.GET.get('q', '').strip()
    if q:
        subs = subs.filter(
            Q(title__icontains=q) |
            Q(student__reg_no__icontains=q) |
            Q(student__user__first_name__icontains=q) |
            Q(student__user__last_name__icontains=q)
        )

    context = {
        'profile': profile,
        'submissions': subs,
        'current_status': status_filter,
        'search_query': q,
        'total_count': subs.count(),
    }
    return render(request, 'staff/submissions_list.html', context)


@staff_required
def staff_review_detail(request, submission_id):
    profile = request.user.staff_profile
    # Security: Ensure staff can only evaluate submissions assigned to them (or superuser)
    if request.user.is_superuser:
        submission = get_object_or_404(Submission, id=submission_id)
    else:
        submission = get_object_or_404(Submission, id=submission_id, assigned_staff=profile)

    # Automatically transition from SUBMITTED to OPENED if staff visits the detail
    if submission.status == Submission.Status.SUBMITTED:
        transition_submission_status(
            submission=submission,
            new_status=Submission.Status.OPENED,
            actor_user=request.user,
            request=request,
            description=f"Staff {profile.signature_title} opened student document."
        )

    # Handle Staff Actions
    if request.method == 'POST':
        action = request.POST.get('action')

        if action == 'start_review':
            transition_submission_status(
                submission=submission,
                new_status=Submission.Status.UNDER_REVIEW,
                actor_user=request.user,
                request=request,
                description="Staff initiated active review tier"
            )
            messages.success(request, "Status updated to Under Review.")
            return redirect('staff_review_detail', submission_id=submission.id)

        elif action == 'request_resubmission':
            reason = request.POST.get('resubmission_reason', '').strip()
            if not reason:
                messages.error(request, "Please provide the reason/instructions for resubmission.")
            else:
                Remark.objects.create(
                    submission=submission,
                    author=request.user,
                    text=f"[Resubmission Required]: {reason}"
                )
                transition_submission_status(
                    submission=submission,
                    new_status=Submission.Status.RESUBMISSION_REQUIRED,
                    actor_user=request.user,
                    request=request,
                    description=reason
                )
                messages.warning(request, "Resubmission requested from student.")
                return redirect('staff_review_detail', submission_id=submission.id)

        elif action == 'enter_marks':
            marks_str = request.POST.get('marks_obtained', '').strip()
            max_str = request.POST.get('max_marks', '10.0').strip()
            try:
                marks_val = Decimal(marks_str)
                max_val = Decimal(max_str)
                if marks_val < 0 or marks_val > max_val:
                    messages.error(request, f"Marks obtained must be between 0 and {max_val}.")
                else:
                    mark, created = Mark.objects.update_or_create(
                        submission=submission,
                        defaults={
                            'student': submission.student,
                            'subject': submission.subject,
                            'marks_obtained': marks_val,
                            'max_marks': max_val,
                            'entered_by': profile
                        }
                    )
                    record_audit(
                        user=request.user,
                        action="MARKS_ENTERED",
                        submission=submission,
                        description=f"Marks entered: {marks_val}/{max_val} (Grade: {mark.grade})"
                    )
                    messages.success(request, f"Marks saved successfully ({marks_val}/{max_val}, Grade {mark.grade}).")
                    return redirect('staff_review_detail', submission_id=submission.id)
            except Exception as e:
                messages.error(request, f"Invalid marks entry: {e}")

        elif action == 'approve_and_sign':
            seal_remarks = request.POST.get('seal_remarks', 'Approved and ratified with institutional digital seal.').strip()
            # If marks not yet entered, require them
            if not hasattr(submission, 'marks_record'):
                messages.error(request, "Please enter evaluation marks before digitally approving and signing.")
                return redirect('staff_review_detail', submission_id=submission.id)

            transition_submission_status(
                submission=submission,
                new_status=Submission.Status.APPROVED,
                actor_user=request.user,
                request=request,
                description="Staff granted formal coursework approval."
            )
            approval = create_digital_approval_seal(
                submission=submission,
                staff_profile=profile,
                actor_user=request.user,
                remarks=seal_remarks,
                request=request
            )
            messages.success(request, f"Submission ratified and digitally signed! Seal ID: {approval.seal_id}")
            return redirect('staff_review_detail', submission_id=submission.id)

        elif action == 'add_remark':
            text = request.POST.get('remark_text', '').strip()
            if text:
                Remark.objects.create(submission=submission, author=request.user, text=text)
                messages.success(request, "Remark posted.")
                return redirect('staff_review_detail', submission_id=submission.id)

    remarks = submission.remarks.select_related('author').order_by('created_at')
    files = submission.files.order_by('-version')

    context = {
        'profile': profile,
        'submission': submission,
        'remarks': remarks,
        'files': files,
        'latest_file': submission.latest_file,
    }
    return render(request, 'staff/review_detail.html', context)


@staff_required
def staff_submission_file(request, submission_id, file_id, action):
    profile = request.user.staff_profile

    if request.user.is_superuser:
        submission = get_object_or_404(Submission, id=submission_id)
    else:
        submission = get_object_or_404(Submission, id=submission_id, assigned_staff=profile)

    submission_file = get_object_or_404(SubmissionFile, id=file_id, submission=submission)

    if action == 'open':
        suffix = os.path.splitext(submission_file.file_name or submission_file.file.name)[1].lower()
        fd, temporary_path = tempfile.mkstemp(suffix=suffix)
        try:
            with os.fdopen(fd, 'wb') as temporary_file:
                submission_file.file.open('rb')
                for chunk in submission_file.file.chunks():
                    temporary_file.write(chunk)

            pdf_bytes = convert_to_pdf(
                temporary_path,
                submission_file.file_name or submission_file.file.name,
            )
            if pdf_bytes:
                response = HttpResponse(pdf_bytes, content_type='application/pdf')
                response['Content-Disposition'] = 'inline; filename="submission-preview.pdf"'
                response['X-Content-Type-Options'] = 'nosniff'
                return response

            messages.error(request, 'This file format could not be converted to PDF for browser preview.')
            return redirect('staff_review_detail', submission_id=submission.id)
        finally:
            if os.path.exists(temporary_path):
                os.unlink(temporary_path)

    response = FileResponse(
        submission_file.file.open('rb'),
        as_attachment=True,
        filename=submission_file.file_name or submission_file.file.name,
    )
    return response
