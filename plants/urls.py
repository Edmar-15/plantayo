# plants/urls.py
from django.urls import path
from . import views

urlpatterns = [
    # Page views
    path('plants/', views.plant_view, name='plant_view'),
    path('my-plants/', views.myplants_view, name='myplants'),
    
    # AJAX endpoints
    path('ajax/add-plant/<int:plant_id>/', views.ajax_add_plant_to_collection, name='ajax_add_plant_to_collection'),
    path('ajax/water/<int:user_plant_id>/', views.ajax_water_plant, name='ajax_water_plant'),
    path('ajax/remove/<int:user_plant_id>/', views.ajax_remove_plant, name='ajax_remove_plant'),
    path('ajax/notes/<int:user_plant_id>/', views.ajax_update_notes, name='ajax_update_notes'),
    path('ajax/check-all/', views.ajax_check_all_plants, name='ajax_check_all_plants'),
    
    # Fallback endpoints
    path('plants/add/<int:plant_id>/', views.add_plant_to_collection, name='add_plant_to_collection'),
    path('my-plants/water/<int:user_plant_id>/', views.water_plant, name='water_plant'),
    path('my-plants/remove/<int:user_plant_id>/', views.remove_plant, name='remove_plant'),
    path('my-plants/notes/<int:user_plant_id>/', views.update_plant_notes, name='update_plant_notes'),
]