# plants/utils.py
from django.utils import timezone
from forum.utils import send_push_notification
from .models import UserPlant, WateringReminder

def send_watering_reminder(user, plant_name, days_overdue=0):
    if days_overdue > 0:
        title = f"Urgent: {plant_name} needs water!"
        body = f"Your {plant_name} is {days_overdue} day(s) overdue for watering."
    elif days_overdue == 0:
        title = f"Watering Reminder: {plant_name}"
        body = f"Today is watering day for your {plant_name}!"
    else:
        title = f"Upcoming Watering: {plant_name}"
        body = f"Your {plant_name} will need water in {abs(days_overdue)} day(s)."
    
    return send_push_notification(user, title, body, url='/plants/my-plants/')

def check_plant_watering_status(user_plant):
    if not user_plant.next_watering:
        return False
    
    today = timezone.now().date()
    days_until_watering = (user_plant.next_watering - today).days
    
    if days_until_watering <= 0:
        return send_watering_reminder(
            user_plant.user, 
            user_plant.plant.name, 
            abs(days_until_watering)
        )
    
    return False