from django import forms

class PredictionForm(forms.Form):
    plant_image = forms.ImageField(
        label='Plant Image',
        help_text='Upload a clear photo of the plant leaf',
        widget=forms.FileInput(attrs={
            'accept': 'image/*',
            'class': 'file-input'
        })
    )
    
    def clean_plant_image(self):
        image = self.cleaned_data.get('plant_image')
        
        if image.size > 10 * 1024 * 1024:
            raise forms.ValidationError('Image file too large (max 10MB)')
        
        allowed_types = ['image/jpeg', 'image/png', 'image/jpg']
        if image.content_type not in allowed_types:
            raise forms.ValidationError('Only JPEG and PNG images are allowed')
        
        return image