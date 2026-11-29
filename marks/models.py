from decimal import Decimal
from django.db import models
from accounts.models import StaffProfile, StudentProfile
from submissions.models import Subject, Submission


class Mark(models.Model):
    submission = models.OneToOneField(
        Submission,
        on_delete=models.CASCADE,
        related_name='marks_record'
    )
    student = models.ForeignKey(
        StudentProfile,
        on_delete=models.CASCADE,
        related_name='marks'
    )
    subject = models.ForeignKey(
        Subject,
        on_delete=models.CASCADE,
        related_name='marks'
    )
    marks_obtained = models.DecimalField(max_digits=5, decimal_places=1)
    max_marks = models.DecimalField(max_digits=5, decimal_places=1, default=10.0)
    percentage = models.DecimalField(max_digits=5, decimal_places=2, default=0.0)
    grade = models.CharField(max_length=10, blank=True)
    entered_by = models.ForeignKey(
        StaffProfile,
        on_delete=models.CASCADE,
        related_name='entered_marks'
    )
    graded_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-graded_at']

    def save(self, *args, **kwargs):
        if self.max_marks and self.max_marks > 0:
            self.percentage = round((Decimal(self.marks_obtained) / Decimal(self.max_marks)) * Decimal(100), 2)
            if self.percentage >= 90:
                self.grade = 'O'
            elif self.percentage >= 80:
                self.grade = 'A+'
            elif self.percentage >= 70:
                self.grade = 'A'
            elif self.percentage >= 60:
                self.grade = 'B+'
            elif self.percentage >= 50:
                self.grade = 'B'
            else:
                self.grade = 'RA'
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.student.reg_no} - {self.subject.code}: {self.marks_obtained}/{self.max_marks}"
