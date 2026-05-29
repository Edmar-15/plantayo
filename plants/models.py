# models.py
from django.db import models
from django.contrib.auth.models import User

class Plant(models.Model):
    name = models.CharField(max_length=100)
    scientific_name = models.CharField(max_length=200, blank=True)
    description = models.TextField()
    image = models.ImageField(upload_to='plants/', null=True, blank=True)
    
    watering_frequency_days = models.IntegerField(help_text="Days between watering")
    sunlight_requirement = models.CharField(max_length=50, choices=[
        ('full_sun', 'Full Sun'),
        ('partial_sun', 'Partial Sun'),
        ('shade', 'Shade'),
        ('indirect', 'Indirect Light')
    ])
    min_temperature = models.FloatField(help_text="Minimum temperature in Celsius")
    max_temperature = models.FloatField(help_text="Maximum temperature in Celsius")
    
    days_to_maturity = models.IntegerField(help_text="Days until harvest")
    planting_season = models.CharField(max_length=100, help_text="Best season to plant")
    
    created_at = models.DateTimeField(auto_now_add=True)
    
    def __str__(self):
        return self.name
    
    class Meta:
        ordering = ['name']

class UserPlant(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='user_plants')
    plant = models.ForeignKey(Plant, on_delete=models.CASCADE, related_name='user_plants')
    
    nickname = models.CharField(max_length=100, blank=True)
    planting_date = models.DateField(auto_now_add=True)
    last_watered = models.DateField(null=True, blank=True)
    next_watering = models.DateField(null=True, blank=True)
    
    notes = models.TextField(blank=True)
    is_active = models.BooleanField(default=True)
    
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    def __str__(self):
        return f"{self.user.username}'s {self.plant.name}"
    
    class Meta:
        ordering = ['-created_at']
        unique_together = ['user', 'plant']  

class WateringReminder(models.Model):
    user_plant = models.ForeignKey(UserPlant, on_delete=models.CASCADE, related_name='reminders')
    reminder_date = models.DateField()
    is_completed = models.BooleanField(default=False)
    notified = models.BooleanField(default=False)
    
    def __str__(self):
        return f"Water {self.user_plant.plant.name} on {self.reminder_date}"
