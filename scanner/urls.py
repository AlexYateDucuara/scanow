from django.urls import path
from . import views

urlpatterns = [
    path('', views.dashboard, name='dashboard'),
    path('scan/', views.scan, name='scan'),
    path('scan/status/<int:scan_id>/', views.scan_status, name='scan_status'),
    path('historial/', views.historial, name='historial'),
    path('historial/<int:scan_id>/', views.scan_detail, name='scan_detail'),
    path('historial/<int:scan_id>/delete/', views.scan_delete, name='scan_delete'),
]
