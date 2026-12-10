from django.urls import path
from . import views

urlpatterns = [
    path('', views.lista_eventos, name='lista_eventos'),
    path('comprar/', views.realizar_compra, name='realizar_compra'),
    path('compra/<int:compra_id>/', views.acompanhar_compra, name='acompanhar_compra'),
    path('api/compra/<int:compra_id>/', views.api_status_compra, name='api_status_compra'),
    path('dashboard/', views.dashboard_admin, name='dashboard_admin'),
    path('api/dashboard/', views.api_dashboard_dados, name='api_dashboard_dados'),
    path('dashboard/simular/', views.simular_demanda, name='simular_demanda'),
]