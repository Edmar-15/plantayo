from django.contrib import admin

# Register your models here.
from django.contrib import admin
from .models import Plant, UserPlant, WateringReminder

@admin.register(Plant)
class PlantAdmin(admin.ModelAdmin):
    list_display = ('name', 'scientific_name', 'watering_frequency_days')
    search_fields = ('name', 'scientific_name')
    list_filter = ('sunlight_requirement',)