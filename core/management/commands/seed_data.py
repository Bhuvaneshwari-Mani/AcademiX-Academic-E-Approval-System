import secrets
from decimal import Decimal
from django.core.management.base import BaseCommand
from django.core.files.base import ContentFile
from django.utils import timezone
from datetime import timedelta

from accounts.models import User, Department, Course, StudentProfile, StaffProfile
from submissions.models import Subject, Submission, SubmissionFile, Remark
from approvals.models import Approval
from marks.models import Mark
from notifications.models import Notification
from audit.models import AuditLog


class Command(BaseCommand):
    help = 'Seeds realistic sample data for AcademiX Portal'

    def handle(self, *args, **options):
        self.stdout.write(self.style.WARNING("Flushing and seeding AcademiX database..."))
        demo_password = secrets.token_urlsafe(18)

        # Clean existing test data safely
        Notification.objects.all().delete()
        AuditLog.objects.all().delete()
        Approval.objects.all().delete()
        Mark.objects.all().delete()
        Remark.objects.all().delete()
        SubmissionFile.objects.all().delete()
        Submission.objects.all().delete()
        Subject.objects.all().delete()
        StudentProfile.objects.all().delete()
        StaffProfile.objects.all().delete()
        Course.objects.all().delete()
        Department.objects.all().delete()
        User.objects.all().delete()

        # 1. Departments & Courses
        dept_cse = Department.objects.create(
            name="Computer Science & Engineering",
            code="CSE"
        )
        dept_it = Department.objects.create(
            name="Information Technology",
            code="IT"
        )

        course_bcs = Course.objects.create(
            department=dept_cse,
            name="B.Sc Computer Science",
            code="BCS",
            duration_years=3
        )

        # 2. Users & Profiles
        # Admin
        admin_user = User.objects.create_superuser(
            username='demo_admin',
            email='admin@example.test',
            password=demo_password,
            first_name='Registrar',
            last_name='Office',
            role=User.Role.ADMIN
        )

        # Staff 1: fictional demo account
        staff_user1 = User.objects.create_user(
            username='demo_staff_one',
            email='staff.one@example.test',
            password=demo_password,
            first_name='Morgan',
            last_name='Reed',
            role=User.Role.STAFF
        )
        staff1 = StaffProfile.objects.create(
            user=staff_user1,
            staff_id='STF-CSE-001',
            department=dept_cse,
            designation='Associate Professor & Lab Coordinator',
            signature_title='Dr. Morgan Reed'
        )

        # Staff 2: fictional demo account
        staff_user2 = User.objects.create_user(
            username='demo_staff_two',
            email='staff.two@example.test',
            password=demo_password,
            first_name='Jordan',
            last_name='Blake',
            role=User.Role.STAFF
        )
        staff2 = StaffProfile.objects.create(
            user=staff_user2,
            staff_id='STF-CSE-002',
            department=dept_cse,
            designation='Assistant Professor',
            signature_title='Prof. Jordan Blake'
        )

        # Primary fictional demo student
        student_user1 = User.objects.create_user(
            username='demo_student',
            email='student.one@example.test',
            password=demo_password,
            first_name='Taylor',
            last_name='Morgan',
            role=User.Role.STUDENT
        )
        student1 = StudentProfile.objects.create(
            user=student_user1,
            reg_no='DEMO-CSE-001',
            department=dept_cse,
            course=course_bcs,
            year='3rd Year',
            section='Sec A',
            semester='Semester VI',
            cgpa=Decimal('8.92'),
            rank_badge='Top 5% Rank',
            is_active_enrollment=True
        )

        # Additional 4 Students
        other_students_data = [
            ('demo_student_02', 'Alex', 'Rivera', 'DEMO-CSE-002', Decimal('8.45')),
            ('demo_student_03', 'Casey', 'Parker', 'DEMO-CSE-003', Decimal('9.10')),
            ('demo_student_04', 'Riley', 'Quinn', 'DEMO-CSE-004', Decimal('7.80')),
            ('demo_student_05', 'Avery', 'Hayden', 'DEMO-CSE-005', Decimal('8.65')),
        ]
        other_students = []
        for uname, fname, lname, reg, gpa in other_students_data:
            s_user = User.objects.create_user(
                username=uname,
                email=f"{uname}@example.test",
                password=demo_password,
                first_name=fname,
                last_name=lname,
                role=User.Role.STUDENT
            )
            s_prof = StudentProfile.objects.create(
                user=s_user,
                reg_no=reg,
                department=dept_cse,
                course=course_bcs,
                year='3rd Year',
                section='Sec A',
                semester='Semester VI',
                cgpa=gpa,
                rank_badge='First Class with Distinction' if gpa >= 8.5 else 'First Class',
                is_active_enrollment=True
            )
            other_students.append(s_prof)

        # 3. Subjects
        sub_cs602 = Subject.objects.create(
            code='CS602',
            name='Python Programming',
            department=dept_cse,
            semester='Semester VI',
            assigned_staff=staff1
        )
        sub_cs604 = Subject.objects.create(
            code='CS604',
            name='Computer Networks',
            department=dept_cse,
            semester='Semester VI',
            assigned_staff=staff2
        )
        sub_cs608 = Subject.objects.create(
            code='CS608',
            name='AI Innovative Component: Vision Core',
            department=dept_cse,
            semester='Semester VI',
            assigned_staff=staff1
        )
        sub_cs609 = Subject.objects.create(
            code='CS609',
            name='Cloud Architecture Lab',
            department=dept_cse,
            semester='Semester VI',
            assigned_staff=staff2
        )

        now = timezone.now()

        # Helper to create sample file
        def attach_dummy_file(submission, fname="document.pdf", version=1):
            file_content = f"%PDF-1.4\n1 0 obj\n<< /Title ({submission.title}) /Author ({submission.student.user.username}) >>\nendobj\ntrailer\n<< /Root 1 0 R >>\n%%EOF"
            sf = SubmissionFile(
                submission=submission,
                file_name=fname,
                file_size=len(file_content.encode('utf-8')),
                version=version
            )
            sf.file.save(fname, ContentFile(file_content.encode('utf-8')), save=True)
            return sf

        # 4. Sample submissions for the primary demo student
        # Card 1: Approved & Signed: Python Programming Assignment 01
        sub1 = Submission.objects.create(
            student=student1,
            subject=sub_cs602,
            assigned_staff=staff1,
            title='Python Programming Assignment 01',
            submission_type=Submission.SubmissionType.ASSIGNMENT,
            description='Implementation of functional programming, closures, and custom decorators in Python.',
            due_date=(now - timedelta(days=20)).date(),
            status=Submission.Status.SIGNED,
            created_at=now - timedelta(days=22),
            updated_at=now - timedelta(days=19)
        )
        attach_dummy_file(sub1, "CS602_Assignment01_DEMO-CSE-001.pdf", 1)
        Remark.objects.create(
            submission=sub1,
            author=staff_user1,
            text='Clean code structure and excellent unit test coverage.',
            created_at=now - timedelta(days=19, hours=2)
        )
        Approval.objects.create(
            submission=sub1,
            approved_by=staff1,
            seal_id='#DEMO-8F99',
            status='OFFICIALLY RATIFIED & ENROLLED',
            remarks='Ratified with institutional electronic verification marker.',
            approved_at=now - timedelta(days=19)
        )
        Mark.objects.create(
            submission=sub1,
            student=student1,
            subject=sub_cs602,
            marks_obtained=Decimal('9.0'),
            max_marks=Decimal('10.0'),
            entered_by=staff1
        )
        AuditLog.objects.create(
            user=staff_user1,
            action="DIGITALLY_APPROVED_AND_SIGNED",
            submission=sub1,
            previous_status="APPROVED",
            new_status="SIGNED",
            description="Digitally ratified with seal ID #DEMO-8F99 by Dr. Morgan Reed",
            ip_address="192.168.1.10",
            timestamp=now - timedelta(days=19)
        )

        # Card 2: Under Review: Computer Networks Seminar Paper
        sub2 = Submission.objects.create(
            student=student1,
            subject=sub_cs604,
            assigned_staff=staff2,
            title='Computer Networks Seminar Paper',
            submission_type=Submission.SubmissionType.SEMINAR,
            description='Comparative study on BGP routing anomalies and software defined wide-area networking.',
            due_date=(now + timedelta(days=2)).date(),
            status=Submission.Status.UNDER_REVIEW,
            created_at=now - timedelta(days=2),
            updated_at=now - timedelta(days=1)
        )
        attach_dummy_file(sub2, "CS604_Seminar_SDWAN_DEMO-CSE-001.pdf", 1)
        Remark.objects.create(
            submission=sub2,
            author=staff_user2,
            text='Reviewing empirical performance graphs in section 3.',
            created_at=now - timedelta(hours=14)
        )
        AuditLog.objects.create(
            user=staff_user2,
            action="STATUS_TRANSITION_UNDER_REVIEW",
            submission=sub2,
            previous_status="OPENED",
            new_status="UNDER_REVIEW",
            description="Staff initiated deep evaluation",
            ip_address="192.168.1.12",
            timestamp=now - timedelta(days=1)
        )

        # Card 3: Submitted / Waiting: AI Innovative Component: Vision Core
        sub3 = Submission.objects.create(
            student=student1,
            subject=sub_cs608,
            assigned_staff=staff1,
            title='AI Innovative Component: Vision Core',
            submission_type=Submission.SubmissionType.PROJECT,
            description='Convolutional neural network pipeline for real-time edge defect detection.',
            due_date=(now + timedelta(days=5)).date(),
            status=Submission.Status.SUBMITTED,
            created_at=now - timedelta(hours=6),
            updated_at=now - timedelta(hours=6)
        )
        attach_dummy_file(sub3, "CS608_VisionCore_Milestone1.pdf", 1)
        AuditLog.objects.create(
            user=student_user1,
            action="STATUS_TRANSITION_SUBMITTED",
            submission=sub3,
            previous_status="DRAFT",
            new_status="SUBMITTED",
            description="Student submitted project documentation",
            ip_address="192.168.1.45",
            timestamp=now - timedelta(hours=6)
        )

        # Card 4: Urgent Action Banner: Lab Record 03
        sub4 = Submission.objects.create(
            student=student1,
            subject=sub_cs602,
            assigned_staff=staff1,
            title='Lab Record 03',
            submission_type=Submission.SubmissionType.LAB_RECORD,
            description='Implementation of B-Tree indexing and multi-threading concurrency tests.',
            due_date=now.date(),
            status=Submission.Status.RESUBMISSION_REQUIRED,
            is_urgent_action=True,
            created_at=now - timedelta(days=3),
            updated_at=now - timedelta(minutes=18)
        )
        attach_dummy_file(sub4, "CS602_LabRecord03_Draft1.pdf", 1)
        Remark.objects.create(
            submission=sub4,
            author=staff_user1,
            text='Staff Dr. Morgan Reed flagged Lab Record 03 for correction in section 2.1 (Index logic). Deadline: Today 5:00 PM.',
            created_at=now - timedelta(minutes=18)
        )
        AuditLog.objects.create(
            user=staff_user1,
            action="STATUS_TRANSITION_RESUBMISSION_REQUIRED",
            submission=sub4,
            previous_status="UNDER_REVIEW",
            new_status="RESUBMISSION_REQUIRED",
            description="Staff requested index logic correction in section 2.1",
            ip_address="192.168.1.10",
            timestamp=now - timedelta(minutes=18)
        )

        # Additional 8 submissions to complete total 12 folders (matching prototype: 7 approved, 3 in review, 2 action needed)
        # 6 more Approved & Signed (total = 1 + 6 = 7)
        extra_approved = [
            ("Theory Assignment 02: Socket Programming", sub_cs604, staff2, Submission.SubmissionType.ASSIGNMENT, Decimal('8.5'), '#DEMO-4A21'),
            ("Theory Assignment 03: Distributed Concurrency", sub_cs602, staff1, Submission.SubmissionType.ASSIGNMENT, Decimal('9.5'), '#DEMO-7B88'),
            ("Theory Assignment 04: Neural Architecture", sub_cs608, staff1, Submission.SubmissionType.ASSIGNMENT, Decimal('8.0'), '#DEMO-9E12'),
            ("Theory Assignment 05: Microservices Orchestration", sub_cs609, staff2, Submission.SubmissionType.ASSIGNMENT, Decimal('8.5'), '#DEMO-3C55'),
            ("Lab Record 01: Socket Communication & IPC", sub_cs604, staff2, Submission.SubmissionType.LAB_RECORD, Decimal('9.0'), '#DEMO-1F67'),
            ("Lab Record 02: TCP Congestion Control Simulation", sub_cs604, staff2, Submission.SubmissionType.LAB_RECORD, Decimal('8.0'), '#DEMO-2A90'),
        ]
        for title, subj, stf, stype, score, seal in extra_approved:
            s = Submission.objects.create(
                student=student1,
                subject=subj,
                assigned_staff=stf,
                title=title,
                submission_type=stype,
                description=f"Coursework evaluation for {title}",
                due_date=(now - timedelta(days=15)).date(),
                status=Submission.Status.SIGNED,
                created_at=now - timedelta(days=25),
                updated_at=now - timedelta(days=14)
            )
            attach_dummy_file(s, f"{subj.code}_eval.pdf", 1)
            Approval.objects.create(
                submission=s,
                approved_by=stf,
                seal_id=seal,
                status='OFFICIALLY RATIFIED & ENROLLED',
                remarks='Coursework ratified.',
                approved_at=now - timedelta(days=14)
            )
            Mark.objects.create(
                submission=s,
                student=student1,
                subject=subj,
                marks_obtained=score,
                max_marks=Decimal('10.0'),
                entered_by=stf
            )

        # 2 more In Review (total in review: sub2 + 2 = 3)
        for title, subj, stf in [
            ("Project Milestone 02: CNN Backbone Training", sub_cs608, staff1),
            ("Cloud Deployment Spec Sheet", sub_cs609, staff2),
        ]:
            s = Submission.objects.create(
                student=student1,
                subject=subj,
                assigned_staff=stf,
                title=title,
                submission_type=Submission.SubmissionType.PROJECT,
                description=f"Evaluation draft for {title}",
                due_date=(now + timedelta(days=7)).date(),
                status=Submission.Status.UNDER_REVIEW,
                created_at=now - timedelta(days=3),
                updated_at=now - timedelta(hours=8)
            )
            attach_dummy_file(s, f"{subj.code}_draft.pdf", 1)

        # 1 more Action Needed / Resubmission (total action needed: sub4 + 1 = 2)
        s_resub2 = Submission.objects.create(
            student=student1,
            subject=sub_cs609,
            assigned_staff=staff2,
            title='Cloud Infrastructure Terraform Spec',
            submission_type=Submission.SubmissionType.RECORD,
            description='Terraform IaC deployment configuration files for AWS VPC.',
            due_date=(now + timedelta(days=1)).date(),
            status=Submission.Status.RESUBMISSION_REQUIRED,
            is_urgent_action=False,
            created_at=now - timedelta(days=4),
            updated_at=now - timedelta(hours=5)
        )
        attach_dummy_file(s_resub2, "terraform_spec.pdf", 1)
        Remark.objects.create(
            submission=s_resub2,
            author=staff_user2,
            text='Security group rules allow 0.0.0.0/0 on SSH. Please restrict CIDR block.',
            created_at=now - timedelta(hours=5)
        )

        # 5. Notifications for the primary demo student
        Notification.objects.create(
            recipient=student_user1,
            title="Correction Requested",
            message="Dr. Morgan Reed flagged Lab Record 03 for correction in section 2.1 (Index logic).",
            link=f"/student/submissions/{sub4.id}/",
            notification_type=Notification.NotificationType.RESUBMISSION,
            is_read=False,
            created_at=now - timedelta(minutes=18)
        )
        Notification.objects.create(
            recipient=student_user1,
            title="Marks Released with Seal",
            message="Marks released for Python Programming: 9/10 with digital seal signature ratifying submission.",
            link=f"/student/submissions/{sub1.id}/",
            notification_type=Notification.NotificationType.MARKS,
            is_read=False,
            created_at=now - timedelta(hours=2)
        )
        Notification.objects.create(
            recipient=student_user1,
            title="File Opened",
            message="Prof. Jordan Blake opened Computer Networks Seminar draft.",
            link=f"/student/submissions/{sub2.id}/",
            notification_type=Notification.NotificationType.REVIEW,
            is_read=True,
            created_at=now - timedelta(days=1, hours=7)
        )

        # Add submissions for other students so staff and admin portals have realistic queues
        for st in other_students:
            s_oth = Submission.objects.create(
                student=st,
                subject=sub_cs602,
                assigned_staff=staff1,
                title=f'Python Lab 01 - {st.reg_no}',
                submission_type=Submission.SubmissionType.LAB_RECORD,
                description='Python lab submission',
                due_date=(now + timedelta(days=3)).date(),
                status=Submission.Status.SUBMITTED,
                created_at=now - timedelta(hours=12),
                updated_at=now - timedelta(hours=12)
            )
            attach_dummy_file(s_oth, f"Lab01_{st.reg_no}.pdf", 1)

        self.stdout.write(self.style.SUCCESS("Database successfully seeded with realistic AcademiX data!"))
        self.stdout.write(self.style.SUCCESS("Demo accounts (all use the generated password below):"))
        self.stdout.write(" - Admin: demo_admin")
        self.stdout.write(" - Staff: demo_staff_one, demo_staff_two")
        self.stdout.write(" - Students: demo_student, demo_student_02 through demo_student_05")
        self.stdout.write(f" - Generated demo password: {demo_password}")
