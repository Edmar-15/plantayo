from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from .models import PredictionHistory
from .utils import predict_disease
from django.core.files.storage import default_storage
from django.core.files.base import ContentFile
import uuid
import os

@login_required
def predictor_view(request):
    
    history = PredictionHistory.objects.filter(
        user=request.user
    ).order_by('-created_at')[:5]
    
    total_history = PredictionHistory.objects.filter(
        user=request.user
    ).order_by('-created_at')
    
    prediction_result = None
    
    if request.method == 'POST' and request.FILES.get('plant_image'):
        uploaded_image = request.FILES['plant_image']
        
        if uploaded_image.content_type not in ['image/jpeg', 'image/png', 'image/jpg']:
            messages.error(request, 'Please upload a valid image file (JPG or PNG)', extra_tags='predictor_app')
        elif uploaded_image.size > 10 * 1024 * 1024:
            messages.error(request, 'File too large. Maximum size is 10MB', extra_tags='predictor_app')
        else:
            temp_filename = f"temp_{uuid.uuid4().hex}_{uploaded_image.name}"
            temp_path = default_storage.save(f'temp/{temp_filename}', ContentFile(uploaded_image.read()))
            temp_file_path = default_storage.path(temp_path)
            
            try:
                result = predict_disease(temp_file_path)
                
                if result['success']:
                    uploaded_image.seek(0)
                    
                    PredictionHistory.objects.create(
                        user=request.user,
                        image=uploaded_image,
                        disease_name=result['disease_name'],
                        confidence=result['confidence'],
                        top_predictions=result['all_predictions'],
                        processing_time=result['processing_time']
                    )
                    
                    prediction_result = result
                    messages.success(request, f'Prediction: {result["disease_name"]} ({result["confidence"]:.1f}% confidence)', extra_tags='predictor_app')
                else:
                    messages.error(request, f'Prediction failed: {result.get("error", "Unknown error")}', extra_tags='predictor_app')
                    
            except Exception as e:
                messages.error(request, f'Error: {str(e)}', extra_tags='predictor_app')
                
            finally:
                if os.path.exists(temp_file_path):
                    default_storage.delete(temp_path)
    
    context = {
        'prediction': prediction_result,
        'history': history,
        'total_predictions': total_history.count(),
    }
    
    return render(request, 'predictor/index.html', context)

@login_required
def prediction_detail(request, prediction_id):
    prediction = get_object_or_404(PredictionHistory, id=prediction_id, user=request.user)
    return render(request, 'prediction_detail.html', {'prediction': prediction})

@login_required
def delete_prediction(request, prediction_id):
    if request.method == 'POST':
        prediction = get_object_or_404(PredictionHistory, id=prediction_id, user=request.user)
        prediction.delete()
        messages.success(request, 'Prediction deleted successfully', extra_tags='predictor_app')
    
    return redirect('predictor_view')