# plants/views.py
from django.shortcuts import render, get_object_or_404, redirect
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.utils import timezone
from datetime import timedelta
from django.http import JsonResponse
from django.views.decorators.http import require_POST, require_GET
from django.views.decorators.csrf import ensure_csrf_cookie
from .models import Plant, UserPlant, WateringReminder
from .utils import check_plant_watering_status
import requests

@login_required
def plant_view(request):
    storage = messages.get_messages(request)
    storage.used = True
    
    plants = Plant.objects.all()
    user_plant_ids = UserPlant.objects.filter(user=request.user).values_list('plant_id', flat=True)
    
    context = {
        'plants': plants,
        'user_plant_ids': user_plant_ids,
    }
    return render(request, 'plants/index.html', context)

@login_required
@require_POST
@ensure_csrf_cookie
def ajax_add_plant_to_collection(request, plant_id):
    try:
        plant = get_object_or_404(Plant, id=plant_id)
        
        user_plant, created = UserPlant.objects.get_or_create(
            user=request.user,
            plant=plant,
            defaults={
                'next_watering': timezone.now().date() + timedelta(days=plant.watering_frequency_days),
                'last_watered': timezone.now().date()
            }
        )
        
        if created:
            WateringReminder.objects.create(
                user_plant=user_plant,
                reminder_date=user_plant.next_watering
            )
            
            try:
                from forum.utils import send_push_notification
                send_push_notification(
                    request.user,
                    f"{plant.name} added to your garden!",
                    f"Your first watering is scheduled for {user_plant.next_watering}",
                    url='/plants/my-plants/'
                )
            except:
                pass
            
            return JsonResponse({
                'success': True,
                'message': f'{plant.name} has been added to your collection!',
                'plant_id': plant_id,
                'user_plant_id': user_plant.id,
                'next_watering': user_plant.next_watering.strftime('%b %d, %Y'),
                'planting_date': user_plant.planting_date.strftime('%b %d, %Y'),
                'plant_name': plant.name,
                'watering_frequency': plant.watering_frequency_days,
                'sunlight': plant.get_sunlight_requirement_display(),
                'min_temp': plant.min_temperature,
                'max_temp': plant.max_temperature,
                'days_to_maturity': plant.days_to_maturity
            })
        else:
            return JsonResponse({
                'success': False,
                'message': f'You already have {plant.name} in your collection.',
                'already_exists': True
            })
            
    except Exception as e:
        return JsonResponse({
            'success': False,
            'error': str(e)
        }, status=500)

@login_required
def myplants_view(request):
    user_plants = UserPlant.objects.filter(user=request.user, is_active=True)
    
    weather_data = get_weather_data(latitude=14.0683, longitude=121.3256)
    
    context = {
        'user_plants': user_plants,
        'weather': weather_data,
        'today': timezone.now().date(),
    }
    return render(request, 'plants/my_plants_view.html', context)

@login_required
@require_POST
@ensure_csrf_cookie
def ajax_water_plant(request, user_plant_id):
    try:
        user_plant = get_object_or_404(UserPlant, id=user_plant_id, user=request.user)
        
        user_plant.last_watered = timezone.now().date()
        user_plant.next_watering = timezone.now().date() + timedelta(days=user_plant.plant.watering_frequency_days)
        user_plant.save()
        
        WateringReminder.objects.create(
            user_plant=user_plant,
            reminder_date=user_plant.next_watering
        )
        
        days_since_watering = 0
        if user_plant.last_watered:
            days_since_watering = (timezone.now().date() - user_plant.last_watered).days
        water_progress_percent = min(100, int((days_since_watering / user_plant.plant.watering_frequency_days) * 100))
        
        today = timezone.now().date()
        if user_plant.next_watering <= today:
            status = 'danger'
            status_text = 'Overdue'
        elif user_plant.next_watering == today:
            status = 'warning'
            status_text = 'Today'
        else:
            status = 'good'
            status_text = 'On track'
        
        try:
            from forum.utils import send_push_notification
            send_push_notification(
                request.user,
                f"{user_plant.plant.name} Watered",
                f"Next watering scheduled for {user_plant.next_watering}",
                url='/plants/my-plants/'
            )
        except:
            pass
        
        return JsonResponse({
            'success': True,
            'message': f'{user_plant.plant.name} has been watered!',
            'data': {
                'next_watering': user_plant.next_watering.strftime('%b %d, %Y'),
                'last_watered': user_plant.last_watered.strftime('%b %d, %Y'),
                'water_progress_percent': water_progress_percent,
                'days_until_water': max(0, (user_plant.next_watering - today).days),
                'status': status,
                'status_text': status_text,
                'watering_status_class': status
            }
        })
        
    except Exception as e:
        return JsonResponse({
            'success': False,
            'error': str(e)
        }, status=500)

@login_required
@require_POST
@ensure_csrf_cookie
def ajax_remove_plant(request, user_plant_id):
    try:
        user_plant = get_object_or_404(UserPlant, id=user_plant_id, user=request.user)
        plant_name = user_plant.plant.name
        user_plant.delete()
        
        return JsonResponse({
            'success': True,
            'message': f'{plant_name} has been removed from your collection.',
            'plant_id': user_plant_id
        })
        
    except Exception as e:
        return JsonResponse({
            'success': False,
            'error': str(e)
        }, status=500)

@login_required
@require_POST
@ensure_csrf_cookie
def ajax_update_notes(request, user_plant_id):
    try:
        user_plant = get_object_or_404(UserPlant, id=user_plant_id, user=request.user)
        notes = request.POST.get('notes', '')
        user_plant.notes = notes
        user_plant.save()
        
        return JsonResponse({
            'success': True,
            'message': 'Notes saved successfully!',
            'notes': notes
        })
        
    except Exception as e:
        return JsonResponse({
            'success': False,
            'error': str(e)
        }, status=500)

@login_required
@require_GET
def ajax_check_all_plants(request):
    try:
        user_plants = UserPlant.objects.filter(user=request.user, is_active=True)
        today = timezone.now().date()
        
        plants_data = []
        for user_plant in user_plants:
            days_until = (user_plant.next_watering - today).days
            days_since_watering = (today - user_plant.last_watered).days if user_plant.last_watered else 0
            water_progress = min(100, int((days_since_watering / user_plant.plant.watering_frequency_days) * 100))
            
            if user_plant.next_watering <= today:
                status = 'danger'
                status_text = 'Overdue'
            elif user_plant.next_watering == today:
                status = 'warning'
                status_text = 'Today'
            else:
                status = 'good'
                status_text = 'On track'
            
            plants_data.append({
                'id': user_plant.id,
                'nickname': user_plant.nickname,
                'plant_name': user_plant.plant.name,
                'next_watering': user_plant.next_watering.strftime('%b %d, %Y'),
                'days_until_water': max(0, days_until),
                'water_progress_percent': water_progress,
                'watering_status': status,
                'status_text': status_text
            })
        
        weather_data = get_weather_data(latitude=14.0683, longitude=121.3256)
        
        return JsonResponse({
            'success': True,
            'plants': plants_data,
            'weather': weather_data,
            'last_updated': timezone.now().strftime('%H:%M:%S')
        })
        
    except Exception as e:
        return JsonResponse({
            'success': False,
            'error': str(e)
        }, status=500)

@login_required
def add_plant_to_collection(request, plant_id):
    plant = get_object_or_404(Plant, id=plant_id)
    
    user_plant, created = UserPlant.objects.get_or_create(
        user=request.user,
        plant=plant,
        defaults={
            'next_watering': timezone.now().date() + timedelta(days=plant.watering_frequency_days)
        }
    )
    
    if created:
        WateringReminder.objects.create(
            user_plant=user_plant,
            reminder_date=user_plant.next_watering
        )
        messages.success(request, f'{plant.name} has been added to your collection!', extra_tags='plants_app')
        
        try:
            from forum.utils import send_push_notification
            send_push_notification(
                request.user,
                f"{plant.name} added on your plants!",
                f"Your first watering is scheduled for {user_plant.next_watering}.",
                url='/plants/my-plants/'
            )
        except:
            pass
    else:
        messages.info(request, f'You already have {plant.name} in your collection.', extra_tags='plants_app')
    
    return redirect('plant_view')

@login_required
def water_plant(request, user_plant_id):
    user_plant = get_object_or_404(UserPlant, id=user_plant_id, user=request.user)
    
    user_plant.last_watered = timezone.now().date()
    user_plant.next_watering = timezone.now().date() + timedelta(days=user_plant.plant.watering_frequency_days)
    user_plant.save()
    
    WateringReminder.objects.create(
        user_plant=user_plant,
        reminder_date=user_plant.next_watering
    )
    
    messages.success(request, f'{user_plant.plant.name} has been watered!', extra_tags='plants_app')
    
    try:
        from forum.utils import send_push_notification
        send_push_notification(
            request.user,
            f"{user_plant.plant.name} Watered",
            f"Next watering scheduled for {user_plant.next_watering}",
            url='/plants/my-plants/'
        )
    except:
        pass
    
    return redirect('myplants')

@login_required
def remove_plant(request, user_plant_id):
    user_plant = get_object_or_404(UserPlant, id=user_plant_id, user=request.user)
    plant_name = user_plant.plant.name
    user_plant.delete()
    
    messages.success(request, f'{plant_name} has been removed from your collection.', extra_tags='plants_app')
    return redirect('myplants')

@login_required
def update_plant_notes(request, user_plant_id):
    if request.method == 'POST':
        user_plant = get_object_or_404(UserPlant, id=user_plant_id, user=request.user)
        notes = request.POST.get('notes', '')
        user_plant.notes = notes
        user_plant.save()
        
        messages.success(request, 'Notes updated successfully!', extra_tags='plants_app')
    
    return redirect('myplants')

def get_weather_data(latitude, longitude):
    base_url = "https://api.open-meteo.com/v1/forecast"
    
    params = {
        'latitude': latitude,
        'longitude': longitude,
        'current': ['temperature_2m', 'relative_humidity_2m', 'precipitation', 'weather_code'],
        'daily': ['temperature_2m_max', 'temperature_2m_min', 'precipitation_sum'],
        'timezone': 'auto',
        'forecast_days': 7
    }
    
    try:
        response = requests.get(base_url, params=params)
        response.raise_for_status()
        data = response.json()
        
        weather_info = {
            'current': {
                'temperature': data['current']['temperature_2m'],
                'humidity': data['current']['relative_humidity_2m'],
                'precipitation': data['current']['precipitation'],
                'weather_code': data['current']['weather_code']
            },
            'today': {
                'max_temp': data['daily']['temperature_2m_max'][0],
                'min_temp': data['daily']['temperature_2m_min'][0],
                'precipitation': data['daily']['precipitation_sum'][0]
            },
            'forecast': []
        }
        
        for i in range(min(7, len(data['daily']['temperature_2m_max']))):
            weather_info['forecast'].append({
                'day': i,
                'max_temp': data['daily']['temperature_2m_max'][i],
                'min_temp': data['daily']['temperature_2m_min'][i],
                'precipitation': data['daily']['precipitation_sum'][i]
            })
        
        return weather_info
        
    except requests.exceptions.RequestException as e:
        print(f"Error fetching weather data: {e}")
        return None