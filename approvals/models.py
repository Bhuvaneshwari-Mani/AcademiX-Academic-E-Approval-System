from django.db import models
from django.utils import timezone
from accounts.models import StaffProfile


class Approval(models.Model):
    submission = models.OneToOneField(
        'submissions.Submission',
        on_delete=models.CASCADE,
        related_name='approval_record'
    )
    approved_by = models.ForeignKey(
        StaffProfile,
        on_delete=models.CASCADE,
        related_name='issued_approvals'
    )
    seal_id = models.CharField(
        max_length=50,
        unique=True,
        help_text='Digital Seal ID reference, e.g., #DEMO-8F99'
    )
    status = models.CharField(max_length=40, default='APPROVED_AND_SIGNED')
    ratified_label = models.CharField(max_length=100, default='OFFICIALLY RATIFIED & ENROLLED')
    remarks = models.TextField(blank=True)
    approved_at = models.DateTimeField(default=timezone.now)

    class Meta:
        ordering = ['-approved_at']

    def __str__(self):
        return f"Seal {self.seal_id} for {self.submission.title}"
