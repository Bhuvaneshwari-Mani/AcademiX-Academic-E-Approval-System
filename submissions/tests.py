import secrets
from decimal import Decimal
from django.test import TestCase, Client
from django.urls import reverse
from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.exceptions import ValidationError

from accounts.models import User, Department, Course, StudentProfile, StaffProfile
from submissions.models import Subject, Submission, SubmissionFile, Remark
from approvals.models import Approval
from marks.models import Mark
from notifications.models import Notification
from audit.models import AuditLog
from core.validators import validate_academic_file


class AcademiXWorkflowTests(TestCase):
    def setUp(self):
        self.client = Client()
        self.test_password = secrets.token_urlsafe(18)

        # Department & Course
        self.dept = Department.objects.create(name="Computer Science & Engineering", code="CSE")
        self.course = Course.objects.create(department=self.dept, name="B.Sc Computer Science", code="BCS")

        # Admin
        self.admin_user = User.objects.create_superuser(
            username='test_admin',
            email='admin@test.edu',
            password=self.test_password,
            role=User.Role.ADMIN
        )

        # Staff
        self.staff_user = User.objects.create_user(
            username='test_staff',
            email='staff@test.edu',
            password=self.test_password,
            role=User.Role.STAFF,
            first_name='K.',
            last_name='Reed'
        )
        self.staff_profile = StaffProfile.objects.create(
            user=self.staff_user,
            staff_id='STF-001',
            department=self.dept,
            designation='Associate Professor',
            signature_title='Dr. Morgan Reed'
        )

        # Student
        self.student_user = User.objects.create_user(
            username='test_student',
            email='student@test.edu',
            password=self.test_password,
            role=User.Role.STUDENT,
            first_name='Taylor',
            last_name='Morgan'
        )
        self.student_profile = StudentProfile.objects.create(
            user=self.student_user,
            reg_no='DEMO-CSE-001',
            department=self.dept,
            course=self.course,
            cgpa=Decimal('8.92')
        )

        # Subject
        self.subject = Subject.objects.create(
            code='CS602',
            name='Python Programming',
            department=self.dept,
            assigned_staff=self.staff_profile
        )

    def test_authentication_and_role_redirects(self):
        """Test login and role-based dashboard redirection"""
        # Student Login
        self.client.login(username='test_student', password=self.test_password)
        resp = self.client.get(reverse('role_redirect'), follow=True)
        self.assertEqual(resp.status_code, 200)
        self.assertTemplateUsed(resp, 'student/dashboard.html')
        self.client.logout()

        # Staff Login
        self.client.login(username='test_staff', password=self.test_password)
        resp = self.client.get(reverse('role_redirect'), follow=True)
        self.assertEqual(resp.status_code, 200)
        self.assertTemplateUsed(resp, 'staff/dashboard.html')
        self.client.logout()

        # Admin Login
        self.client.login(username='test_admin', password=self.test_password)
        resp = self.client.get(reverse('role_redirect'), follow=True)
        self.assertEqual(resp.status_code, 200)
        self.assertTemplateUsed(resp, 'admin_portal/dashboard.html')
        self.client.logout()

    def test_role_based_access_control(self):
        """Ensure students cannot access staff or admin routes"""
        self.client.login(username='test_student', password=self.test_password)
        
        # Student tries staff dashboard -> redirected
        resp = self.client.get(reverse('staff_dashboard'), follow=True)
        self.assertTemplateUsed(resp, 'student/dashboard.html')

        # Student tries admin dashboard -> redirected
        resp = self.client.get(reverse('admin_dashboard'), follow=True)
        self.assertTemplateUsed(resp, 'student/dashboard.html')
        self.client.logout()

    def test_file_security_validation(self):
        """Verify dangerous executable files are rejected, and valid files accepted"""
        bad_file = SimpleUploadedFile("malicious.exe", b"executable_content")
        with self.assertRaises(ValidationError):
            validate_academic_file(bad_file)

        good_file = SimpleUploadedFile("assignment.pdf", b"%PDF-1.4 header content")
        self.assertEqual(validate_academic_file(good_file), good_file)

    def test_end_to_end_approval_state_machine(self):
        """
        Complete Lifecycle Test:
        Student Submits -> Staff Opens -> Staff Reviews -> Staff Requests Resubmission
        -> Student Resubmits -> Staff Grades Marks -> Staff Approves & Signs
        -> Digital Seal Verified -> Audit Log & Notifications Verified
        """
        # 1. Student creates submission with file upload
        self.client.login(username='test_student', password=self.test_password)
        pdf_file = SimpleUploadedFile("lab_record_01.pdf", b"%PDF-1.4 test document content")
        
        create_resp = self.client.post(reverse('new_submission'), {
            'title': 'Operating Systems Lab 01',
            'subject': self.subject.id,
            'assigned_staff': self.staff_profile.id,
            'submission_type': Submission.SubmissionType.LAB_RECORD,
            'description': 'Process creation and fork() implementation',
            'comments': 'Initial submission for evaluation',
            'document': pdf_file
        }, follow=True)

        self.assertEqual(create_resp.status_code, 200)
        sub = Submission.objects.get(title='Operating Systems Lab 01')
        self.assertEqual(sub.status, Submission.Status.SUBMITTED)
        self.assertEqual(sub.files.count(), 1)
        self.assertEqual(sub.latest_file.version, 1)

        # Verify Audit Log & Notification for Staff
        self.assertTrue(AuditLog.objects.filter(submission=sub, action='STATUS_TRANSITION_SUBMITTED').exists())
        self.assertTrue(Notification.objects.filter(recipient=self.staff_user, notification_type=Notification.NotificationType.SUBMISSION).exists())

        self.client.logout()

        # 2. Staff logs in, views queue, opens submission
        self.client.login(username='test_staff', password=self.test_password)
        review_url = reverse('staff_review_detail', args=[sub.id])
        open_resp = self.client.get(review_url)
        self.assertEqual(open_resp.status_code, 200)

        sub.refresh_from_db()
        self.assertEqual(sub.status, Submission.Status.OPENED)

        # 3. Staff moves to Under Review
        self.client.post(review_url, {'action': 'start_review'}, follow=True)
        sub.refresh_from_db()
        self.assertEqual(sub.status, Submission.Status.UNDER_REVIEW)

        # 4. Staff requests resubmission
        self.client.post(review_url, {
            'action': 'request_resubmission',
            'resubmission_reason': 'Add error handling for fork failure in section 2.'
        }, follow=True)
        sub.refresh_from_db()
        self.assertEqual(sub.status, Submission.Status.RESUBMISSION_REQUIRED)
        self.assertTrue(sub.is_urgent_action)
        self.assertTrue(Notification.objects.filter(recipient=self.student_user, notification_type=Notification.NotificationType.RESUBMISSION).exists())

        self.client.logout()

        # 5. Student resubmits corrected document (v2)
        self.client.login(username='test_student', password=self.test_password)
        resubmit_pdf = SimpleUploadedFile("lab_record_01_v2.pdf", b"%PDF-1.4 corrected version")
        resub_url = reverse('resubmit_submission_file', args=[sub.id])
        self.client.post(resub_url, {
            'document': resubmit_pdf,
            'notes': 'Added errno check and error exit block.'
        }, follow=True)

        sub.refresh_from_db()
        self.assertEqual(sub.status, Submission.Status.RESUBMITTED)
        self.assertFalse(sub.is_urgent_action)
        self.assertEqual(sub.files.count(), 2)
        self.assertEqual(sub.latest_file.version, 2)

        self.client.logout()

        # 6. Staff evaluates marks and approves & signs
        self.client.login(username='test_staff', password=self.test_password)
        
        # Enter marks: 9.5 / 10.0
        self.client.post(review_url, {
            'action': 'enter_marks',
            'marks_obtained': '9.5',
            'max_marks': '10.0'
        }, follow=True)

        sub.refresh_from_db()
        self.assertTrue(hasattr(sub, 'marks_record'))
        self.assertEqual(sub.marks_record.marks_obtained, Decimal('9.5'))
        self.assertEqual(sub.marks_record.grade, 'O')

        # Approve and digitally sign
        self.client.post(review_url, {
            'action': 'approve_and_sign',
            'seal_remarks': 'Approved and ratified with institutional digital seal.'
        }, follow=True)

        sub.refresh_from_db()
        self.assertEqual(sub.status, Submission.Status.SIGNED)
        self.assertTrue(hasattr(sub, 'approval_record'))
        self.assertTrue(sub.approval_record.seal_id.startswith('#'))

        # 7. Verify student sees marks and seal
        self.client.logout()
        self.client.login(username='test_student', password=self.test_password)
        student_resp = self.client.get(reverse('submission_detail', args=[sub.id]))
        self.assertEqual(student_resp.status_code, 200)
        self.assertContains(student_resp, sub.approval_record.seal_id)
        self.assertContains(student_resp, '9.5')

        # Check marks ledger
        ledger_resp = self.client.get(reverse('marks_ledger'))
        self.assertEqual(ledger_resp.status_code, 200)
        self.assertContains(ledger_resp, 'Operating Systems Lab 01')
        self.assertContains(ledger_resp, '95.0')
