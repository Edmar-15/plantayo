from django.urls import path
from . import views

urlpatterns = [
    path('predictor/', views.predictor_view, name='predictor_view'),
    path('prediction/<int:prediction_id>/', views.prediction_detail, name='prediction_detail'),
    path('prediction/<int:prediction_id>/delete/', views.delete_prediction, name='delete_prediction'),
]