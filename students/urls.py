from django.urls import path
from students import views

urlpatterns = [
    path('dashboard/', views.student_dashboard, name='student_dashboard'),
    path('new-submission/', views.new_submission, name='new_submission'),
    path('submissions/', views.submissions_roster, name='submissions_roster'),
    path('submissions/<int:submission_id>/', views.submission_detail, name='submission_detail'),
    path('submissions/<int:submission_id>/resubmit/', views.resubmit_submission_file, name='resubmit_submission_file'),
    path('status-timeline/', views.approval_status_timeline, name='approval_status_timeline'),
    path('marks-ledger/', views.marks_ledger, name='marks_ledger'),
    path('transcript-audit/', views.transcript_audit, name='transcript_audit'),
    path('digital-signatures/', views.digital_signatures, name='digital_signatures'),
    path('notifications/', views.student_notifications, name='student_notifications'),
]
