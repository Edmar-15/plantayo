import torch
import torch.nn.functional as F
from torchvision import transforms, models
from PIL import Image
import time
from django.conf import settings
import os

device = torch.device("cpu")

CLASS_NAMES = [
    'Blight',
    'Healthy',
    'Leaf_Curl',
    'Mosaic',
    'Powdery_Mildew',
    'Rust',
    'Spots'
]

SOLUTIONS = {
    "Blight": "Remove infected leaves and apply fungicide. Ensure proper air circulation.",
    "Healthy": "Continue regular maintenance. Provide proper watering and sunlight.",
    "Leaf_Curl": "Check for pests, avoid overwatering, ensure proper nutrients.",
    "Mosaic": "Remove infected plants to prevent spread. Control aphid populations.",
    "Powdery_Mildew": "Apply fungicide, improve air flow, avoid overhead watering.",
    "Rust": "Remove affected leaves, apply fungicide, avoid wet foliage.",
    "Spots": "Avoid wet leaves, apply copper-based fungicide, remove infected parts."
}

transform = transforms.Compose([
    transforms.Resize((160, 160)),
    transforms.ToTensor(),
    transforms.Normalize(
        mean=[0.485, 0.456, 0.406],
        std=[0.229, 0.224, 0.225]
    )
])

def load_model():
    model_path = os.path.join(settings.BASE_DIR, 'plant_model.pth')
    
    model = models.mobilenet_v2(weights=None)
    model.classifier[1] = torch.nn.Linear(model.last_channel, len(CLASS_NAMES))
    
    model.load_state_dict(torch.load(model_path, map_location=device))
    model = model.to(device)
    model.eval()
    
    return model

try:
    plant_model = load_model()
    print("Model loaded successfully!")
except Exception as e:
    print(f"Error loading model: {e}")
    plant_model = None

def predict_disease(image_file):
    start_time = time.time()
    
    try:
        img = Image.open(image_file).convert("RGB")
        img_tensor = transform(img).unsqueeze(0).to(device)
        
        with torch.no_grad():
            outputs = plant_model(img_tensor)
        
        probs = F.softmax(outputs, dim=1)[0]
        
        top_probs, top_idxs = torch.topk(probs, 3)
        
        all_predictions = []
        for i in range(3):
            all_predictions.append({
                'disease': CLASS_NAMES[top_idxs[i].item()],
                'confidence': round(float(top_probs[i].item() * 100), 2)
            })
        
        main_prediction = all_predictions[0]
        disease_name = main_prediction['disease']
        confidence = main_prediction['confidence']
        
        processing_time = time.time() - start_time
        
        return {
            'success': True,
            'disease_name': disease_name,
            'confidence': confidence,
            'recommendation': SOLUTIONS.get(disease_name, "Consult a local plant expert."),
            'all_predictions': all_predictions,
            'processing_time': processing_time
        }
        
    except Exception as e:
        return {
            'success': False,
            'error': str(e)
        }