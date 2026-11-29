from notifications.models import Notification
from submissions.models import Submission


def global_context(request):
    context = {
        'unread_notifications_count': 0,
        'urgent_submission_banner': None,
        'is_student_user': False,
        'is_staff_user': False,
        'is_admin_portal_user': False,
    }

    if request.user.is_authenticated:
        # Count unread notifications
        context['unread_notifications_count'] = Notification.objects.filter(
            recipient=request.user,
            is_read=False
        ).count()

        context['is_student_user'] = request.user.is_student()
        context['is_staff_user'] = request.user.is_staff_member()
        context['is_admin_portal_user'] = request.user.is_admin_user()

        # If student, check if there is an active urgent resubmission alert
        if request.user.is_student() and hasattr(request.user, 'student_profile'):
            urgent_sub = Submission.objects.filter(
                student=request.user.student_profile,
                status=Submission.Status.RESUBMISSION_REQUIRED
            ).order_by('-updated_at').first()
            if urgent_sub:
                context['urgent_submission_banner'] = urgent_sub

    return context
