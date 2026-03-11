from datetime import datetime
from .models import Category, Cart

def categories(request):
    """Return all categories for the navigation dropdowns."""
    return {'categories': Category.objects.all().order_by('type', 'name')}

def cart_count(request):
    """Return the number of items in the current cart for the navigation badge."""
    count = 0
    if request.user.is_authenticated:
        cart = Cart.objects.filter(user=request.user).first()
        if cart:
            count = cart.items.count()
    else:
        session_id = request.session.session_key
        if session_id:
            cart = Cart.objects.filter(session_id=session_id).first()
            if cart:
                count = cart.items.count()
    return {'cart_count': count}

def flash_sale(request):
    """Return whether today is Friday (flash sale day) and the discount percentage."""
    today = datetime.today()
    is_friday = today.weekday() == 4   # Monday=0, Sunday=6 → Friday=4
    return {
        'flash_sale_active': is_friday,
        'flash_sale_percentage': 45,
    }