from django.urls import path
from staff import views

urlpatterns = [
    path('dashboard/', views.staff_dashboard, name='staff_dashboard'),
    path('submissions/', views.staff_submissions, name='staff_submissions'),
    path('submissions/<int:submission_id>/', views.staff_review_detail, name='staff_review_detail'),
    path('submissions/<int:submission_id>/files/<int:file_id>/open/', views.staff_submission_file, {'action': 'open'}, name='staff_submission_file_open'),
    path('submissions/<int:submission_id>/files/<int:file_id>/download/', views.staff_submission_file, {'action': 'download'}, name='staff_submission_file_download'),
]
