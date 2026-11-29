import hashlib
import random
import string
from django.utils import timezone
from audit.models import AuditLog
from notifications.models import Notification
from approvals.models import Approval
from submissions.models import Submission


def get_client_ip(request):
    if not request:
        return None
    x_forwarded_for = request.META.get('HTTP_X_FORWARDED_FOR')
    if x_forwarded_for:
        ip = x_forwarded_for.split(',')[0].strip()
    else:
        ip = request.META.get('REMOTE_ADDR')
    return ip


def record_audit(user, action, submission=None, prev_status="", new_status="", description="", ip_address=None):
    return AuditLog.objects.create(
        user=user if (user and user.is_authenticated) else None,
        action=action,
        submission=submission,
        previous_status=prev_status,
        new_status=new_status,
        description=description,
        ip_address=ip_address
    )


def send_notification(recipient, title, message, link="", notification_type=Notification.NotificationType.INFO):
    return Notification.objects.create(
        recipient=recipient,
        title=title,
        message=message,
        link=link,
        notification_type=notification_type
    )


def generate_seal_id(submission):
    """
    Generates an institutional digital approval seal ID reference.
    Matches prototype format: #DEMO-8F99
    """
    prefix = ''.join(random.choices('0123456789ABCDEF', k=4))
    reg_code = "BCS"
    if hasattr(submission.student, 'reg_no') and submission.student.reg_no:
        clean_reg = "".join(filter(str.isalnum, submission.student.reg_no))
        if len(clean_reg) >= 5:
            reg_code = clean_reg[2:5].upper()
    year_prefix = str(timezone.now().year)[-2:]
    return f"#{prefix}-{year_prefix}{reg_code}"


def transition_submission_status(submission, new_status, actor_user, request=None, description=None):
    """
    Central state transition handler:
    Updates submission status, logs audit trail, and generates notifications.
    """
    prev_status = submission.status
    submission.status = new_status

    if new_status == Submission.Status.RESUBMISSION_REQUIRED:
        submission.is_urgent_action = True
    elif new_status in [Submission.Status.APPROVED, Submission.Status.SIGNED, Submission.Status.RESUBMITTED]:
        submission.is_urgent_action = False

    submission.save()

    ip = get_client_ip(request)
    desc = description or f"Status changed from {prev_status} to {new_status} by {actor_user.username}"
    record_audit(
        user=actor_user,
        action=f"STATUS_TRANSITION_{new_status}",
        submission=submission,
        prev_status=prev_status,
        new_status=new_status,
        description=desc,
        ip_address=ip
    )

    # Notifications handling
    student_user = submission.student.user
    staff_user = submission.assigned_staff.user

    if actor_user == staff_user:
        # Staff triggered action -> Notify student
        if new_status == Submission.Status.OPENED:
            send_notification(
                recipient=student_user,
                title="Submission Opened by Staff",
                message=f"{actor_user.get_full_name() or actor_user.username} opened your submission: '{submission.title}'.",
                link=f"/student/submissions/{submission.id}/",
                notification_type=Notification.NotificationType.REVIEW
            )
        elif new_status == Submission.Status.UNDER_REVIEW:
            send_notification(
                recipient=student_user,
                title="Evaluation In Progress",
                message=f"Your submission '{submission.title}' is now actively under review.",
                link=f"/student/submissions/{submission.id}/",
                notification_type=Notification.NotificationType.REVIEW
            )
        elif new_status == Submission.Status.RESUBMISSION_REQUIRED:
            send_notification(
                recipient=student_user,
                title="Action Required: Resubmission Requested",
                message=f"Staff requested corrections for '{submission.title}'. Remarks: {description or 'Please review remarks and re-upload'}",
                link=f"/student/submissions/{submission.id}/",
                notification_type=Notification.NotificationType.RESUBMISSION
            )
        elif new_status == Submission.Status.APPROVED:
            send_notification(
                recipient=student_user,
                title="Submission Approved!",
                message=f"Congratulations! '{submission.title}' has been approved by {actor_user.get_full_name() or actor_user.username}.",
                link=f"/student/submissions/{submission.id}/",
                notification_type=Notification.NotificationType.APPROVAL
            )
    elif actor_user == student_user:
        # Student triggered action -> Notify staff
        if new_status == Submission.Status.SUBMITTED:
            send_notification(
                recipient=staff_user,
                title="New Student Submission",
                message=f"{student_user.get_full_name() or student_user.username} ({submission.student.reg_no}) submitted '{submission.title}'.",
                link=f"/staff/submissions/{submission.id}/",
                notification_type=Notification.NotificationType.SUBMISSION
            )
        elif new_status == Submission.Status.RESUBMITTED:
            send_notification(
                recipient=staff_user,
                title="Corrected Document Resubmitted",
                message=f"{student_user.get_full_name() or student_user.username} has resubmitted corrected file for '{submission.title}'.",
                link=f"/staff/submissions/{submission.id}/",
                notification_type=Notification.NotificationType.SUBMISSION
            )

    return submission


def create_digital_approval_seal(submission, staff_profile, actor_user, remarks="", request=None):
    """
    Applies the institutional digital verification seal to an approved submission.
    """
    # Ensure status is at least approved
    if submission.status != Submission.Status.SIGNED:
        submission.status = Submission.Status.SIGNED
        submission.is_urgent_action = False
        submission.save()

    seal_id = generate_seal_id(submission)

    approval, created = Approval.objects.update_or_create(
        submission=submission,
        defaults={
            'approved_by': staff_profile,
            'seal_id': seal_id,
            'status': 'OFFICIALLY RATIFIED & ENROLLED',
            'remarks': remarks,
            'approved_at': timezone.now()
        }
    )

    ip = get_client_ip(request)
    record_audit(
        user=actor_user,
        action="DIGITALLY_APPROVED_AND_SIGNED",
        submission=submission,
        prev_status=Submission.Status.APPROVED,
        new_status=Submission.Status.SIGNED,
        description=f"Digitally ratified with seal ID {seal_id} by {staff_profile.signature_title}",
        ip_address=ip
    )

    send_notification(
        recipient=submission.student.user,
        title="Submission Digitally Signed & Ratified",
        message=f"Official seal {seal_id} has been applied to '{submission.title}'.",
        link=f"/student/submissions/{submission.id}/",
        notification_type=Notification.NotificationType.APPROVAL
    )

    return approval
