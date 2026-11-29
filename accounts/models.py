from django.contrib.auth.models import AbstractUser
from django.db import models


class User(AbstractUser):
    class Role(models.TextChoices):
        STUDENT = 'STUDENT', 'Student'
        STAFF = 'STAFF', 'Staff / Faculty'
        ADMIN = 'ADMIN', 'Institutional Administrator'

    role = models.CharField(
        max_length=20,
        choices=Role.choices,
        default=Role.STUDENT,
        help_text='User role in AcademiX Portal'
    )
    phone = models.CharField(max_length=20, blank=True, null=True)
    avatar = models.ImageField(upload_to='avatars/', blank=True, null=True)

    def is_student(self):
        return self.role == self.Role.STUDENT

    def is_staff_member(self):
        return self.role == self.Role.STAFF

    def is_admin_user(self):
        return self.role == self.Role.ADMIN or self.is_superuser

    def __str__(self):
        return f"{self.get_full_name() or self.username} ({self.get_role_display()})"


class Department(models.Model):
    name = models.CharField(max_length=150)
    code = models.CharField(max_length=20, unique=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.name} ({self.code})"


class Course(models.Model):
    department = models.ForeignKey(Department, on_delete=models.CASCADE, related_name='courses')
    name = models.CharField(max_length=150)
    code = models.CharField(max_length=20, unique=True)
    duration_years = models.PositiveIntegerField(default=4)

    def __str__(self):
        return f"{self.name} ({self.code})"


class StudentProfile(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='student_profile')
    reg_no = models.CharField(max_length=30, unique=True, verbose_name='Register Number')
    department = models.ForeignKey(Department, on_delete=models.SET_NULL, null=True, related_name='students')
    course = models.ForeignKey(Course, on_delete=models.SET_NULL, null=True, related_name='students')
    year = models.CharField(max_length=20, default='3rd Year')
    section = models.CharField(max_length=10, default='Sec A')
    semester = models.CharField(max_length=20, default='Semester VI')
    cgpa = models.DecimalField(max_digits=4, decimal_places=2, default=8.50)
    rank_badge = models.CharField(max_length=50, default='Top 5% Rank')
    is_active_enrollment = models.BooleanField(default=True)

    def __str__(self):
        return f"{self.user.get_full_name() or self.user.username} [{self.reg_no}]"


class StaffProfile(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='staff_profile')
    staff_id = models.CharField(max_length=30, unique=True)
    department = models.ForeignKey(Department, on_delete=models.SET_NULL, null=True, related_name='faculty')
    designation = models.CharField(max_length=100, default='Assistant Professor')
    signature_title = models.CharField(max_length=100, default='Faculty Evaluator')

    def __str__(self):
        return f"{self.signature_title} ({self.staff_id})"
