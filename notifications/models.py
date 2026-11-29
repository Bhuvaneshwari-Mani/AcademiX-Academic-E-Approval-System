from django.db import models
from django.conf import settings


class Notification(models.Model):
    class NotificationType(models.TextChoices):
        INFO = 'INFO', 'General Information'
        RESUBMISSION = 'RESUBMISSION', 'Resubmission Requested'
        APPROVAL = 'APPROVAL', 'Submission Approved & Signed'
        MARKS = 'MARKS', 'Marks Released'
        SUBMISSION = 'SUBMISSION', 'New Submission'
        REVIEW = 'REVIEW', 'Submission Under Review'

    recipient = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='notifications'
    )
    title = models.CharField(max_length=200)
    message = models.TextField()
    link = models.CharField(max_length=255, blank=True, help_text='Internal URL for easy navigation')
    notification_type = models.CharField(
        max_length=30,
        choices=NotificationType.choices,
        default=NotificationType.INFO
    )
    is_read = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f"[{self.notification_type}] {self.title} -> {self.recipient.username}"
