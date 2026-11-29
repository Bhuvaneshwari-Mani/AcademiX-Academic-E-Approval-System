import os
from django.db import models
from django.conf import settings
from accounts.models import Department, StaffProfile, StudentProfile


class Subject(models.Model):
    code = models.CharField(max_length=20, unique=True, verbose_name='Subject Code')
    name = models.CharField(max_length=150, verbose_name='Subject Name')
    department = models.ForeignKey(Department, on_delete=models.CASCADE, related_name='subjects')
    semester = models.CharField(max_length=30, default='Semester VI')
    assigned_staff = models.ForeignKey(
        StaffProfile,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='assigned_subjects'
    )

    def __str__(self):
        return f"{self.code} - {self.name}"


class Submission(models.Model):
    class Status(models.TextChoices):
        DRAFT = 'DRAFT', 'Draft'
        SUBMITTED = 'SUBMITTED', 'Submitted'
        OPENED = 'OPENED', 'Opened'
        UNDER_REVIEW = 'UNDER_REVIEW', 'Under Review'
        APPROVED = 'APPROVED', 'Approved'
        REJECTED = 'REJECTED', 'Rejected'
        RESUBMISSION_REQUIRED = 'RESUBMISSION_REQUIRED', 'Resubmission Required'
        RESUBMITTED = 'RESUBMITTED', 'Resubmitted'
        SIGNED = 'SIGNED', 'Signed'

    class SubmissionType(models.TextChoices):
        ASSIGNMENT = 'ASSIGNMENT', 'Theory Assignment'
        LAB_RECORD = 'LAB_RECORD', 'Laboratory Record'
        SEMINAR = 'SEMINAR', 'Seminar Paper'
        PROJECT = 'PROJECT', 'Project Milestone Portfolio'
        MINI_PROJECT = 'MINI_PROJECT', 'Mini Project'
        RECORD = 'RECORD', 'Course Record'
        OTHER = 'OTHER', 'Other Academic Work'

    student = models.ForeignKey(StudentProfile, on_delete=models.CASCADE, related_name='submissions')
    subject = models.ForeignKey(Subject, on_delete=models.CASCADE, related_name='submissions')
    assigned_staff = models.ForeignKey(StaffProfile, on_delete=models.CASCADE, related_name='submissions_to_review')
    title = models.CharField(max_length=255)
    submission_type = models.CharField(max_length=30, choices=SubmissionType.choices, default=SubmissionType.ASSIGNMENT)
    description = models.TextField(blank=True)
    due_date = models.DateField(null=True, blank=True)
    status = models.CharField(max_length=30, choices=Status.choices, default=Status.SUBMITTED)
    is_urgent_action = models.BooleanField(default=False, help_text='Highlights in student urgent action banner')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-updated_at']

    def __str__(self):
        return f"{self.title} ({self.get_status_display()}) - {self.student.reg_no}"

    @property
    def latest_file(self):
        return self.files.order_by('-version', '-uploaded_at').first()

    @property
    def is_signed_or_approved(self):
        return self.status in [self.Status.APPROVED, self.Status.SIGNED]


class SubmissionFile(models.Model):
    submission = models.ForeignKey(Submission, on_delete=models.CASCADE, related_name='files')
    file = models.FileField(upload_to='submissions/%Y/%m/')
    file_name = models.CharField(max_length=255, blank=True)
    file_size = models.PositiveIntegerField(default=0, help_text='Size in bytes')
    version = models.PositiveIntegerField(default=1)
    uploaded_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-version', '-uploaded_at']

    def save(self, *args, **kwargs):
        if self.file and not self.file_name:
            self.file_name = os.path.basename(self.file.name)
        if self.file and hasattr(self.file, 'size') and not self.file_size:
            self.file_size = self.file.size
        super().save(*args, **kwargs)

    def __str__(self):
        return f"v{self.version} - {self.file_name or self.file.name}"


class Remark(models.Model):
    submission = models.ForeignKey(Submission, on_delete=models.CASCADE, related_name='remarks')
    author = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='submission_remarks')
    text = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['created_at']

    def __str__(self):
        return f"Remark by {self.author.username} on {self.created_at:%d %b %Y %H:%M}"
