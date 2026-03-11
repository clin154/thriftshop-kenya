from django import forms
from django.contrib.auth.forms import UserCreationForm
from django.contrib.auth.models import User
from .models import Review, UserProfile, Product, CartItem, Address, Payment, ContactMessage

class ReviewForm(forms.ModelForm):
    class Meta:
        model = Review
        fields = ['rating', 'comment']
        widgets = {
            'rating': forms.Select(choices=[(i, i) for i in range(1, 6)]),
            'comment': forms.Textarea(attrs={'rows': 4}),
        }

class UserRegistrationForm(UserCreationForm):
    # user_type field removed – all new users become buyers
    phone_number = forms.CharField(max_length=15, required=False)
    location = forms.CharField(max_length=100, required=False)

    class Meta:
        model = User
        fields = ['username', 'email', 'password1', 'password2']

    def save(self, commit=True):
        user = super().save(commit=False)
        if commit:
            user.save()
            # Update the user's profile – always set user_type to 'buyer'
            profile = user.profile
            profile.user_type = 'buyer'  # default to buyer
            profile.phone_number = self.cleaned_data['phone_number']
            profile.location = self.cleaned_data['location']
            profile.save()
        return user

class ProductForm(forms.ModelForm):
    class Meta:
        model = Product
        fields = ['category', 'title', 'description', 'price', 'discount_percentage', 'image', 'stock']
        widgets = {
            'description': forms.Textarea(attrs={'rows': 4}),
        }

class CartItemForm(forms.ModelForm):
    class Meta:
        model = CartItem
        fields = ['quantity']
        widgets = {
            'quantity': forms.NumberInput(attrs={'min': 1, 'class': 'form-control'}),
        }

class AddressForm(forms.ModelForm):
    class Meta:
        model = Address
        exclude = ['user', 'is_default']
        widgets = {
            'full_name': forms.TextInput(attrs={'class': 'form-control'}),
            'phone_number': forms.TextInput(attrs={'class': 'form-control'}),
            'county': forms.TextInput(attrs={'class': 'form-control'}),
            'town': forms.TextInput(attrs={'class': 'form-control'}),
            'address_line': forms.Textarea(attrs={'class': 'form-control', 'rows': 3}),
        }

class CheckoutForm(forms.Form):
    """Used during checkout to select shipping address and payment method."""
    shipping_address = forms.ModelChoiceField(
        queryset=Address.objects.none(),
        empty_label=None,
        widget=forms.RadioSelect
    )
    payment_method = forms.ChoiceField(
        choices=Payment.PAYMENT_METHODS,
        widget=forms.RadioSelect
    )
    confirmed_by_call = forms.BooleanField(
        required=True,
        label="I have called to confirm that the items are still available",
        error_messages={'required': 'You must confirm by calling before placing your order.'}
    )

    def __init__(self, *args, **kwargs):
        user = kwargs.pop('user', None)
        super().__init__(*args, **kwargs)
        if user:
            self.fields['shipping_address'].queryset = Address.objects.filter(user=user)

# -------------------------------
# Contact Form (for the contact page)
# -------------------------------

class ContactForm(forms.ModelForm):
    class Meta:
        model = ContactMessage
        fields = ['name', 'email', 'subject', 'message']
        widgets = {
            'name': forms.TextInput(attrs={'class': 'form-control form-control-lg rounded-4', 'placeholder': 'Your full name'}),
            'email': forms.EmailInput(attrs={'class': 'form-control form-control-lg rounded-4', 'placeholder': 'you@example.com'}),
            'subject': forms.TextInput(attrs={'class': 'form-control form-control-lg rounded-4', 'placeholder': 'What is your question?'}),
            'message': forms.Textarea(attrs={'class': 'form-control form-control-lg rounded-4', 'rows': 4, 'placeholder': 'Write your message...'}),
        }