from django.shortcuts import render, get_object_or_404, redirect
from django.contrib.auth.decorators import login_required
from django.contrib.auth.mixins import LoginRequiredMixin
from django.views.generic import ListView, DetailView
from django.urls import reverse_lazy, reverse
from django.contrib import messages
from django.utils import timezone
from django.utils.text import slugify
from django.views.decorators.http import require_POST
from django.views.decorators.csrf import csrf_exempt
from django.db.models import Sum, F
from django.conf import settings
from django.http import HttpResponseBadRequest, HttpResponse
import requests
import base64
import json
import logging
from datetime import datetime

logger = logging.getLogger(__name__)

from .models import (
    Product, Category, Review, UserProfile,
    Cart, CartItem, Address, Order, OrderItem, Payment,
    ContactMessage  # added for contact form
)
from .forms import (
    ReviewForm, UserRegistrationForm, ProductForm,
    CartItemForm, AddressForm, CheckoutForm,
    ContactForm  # added for contact form
)

# -------------------------------
# Helper Functions
# -------------------------------

def get_or_create_cart(request):
    """Get or create a cart for the current user/session."""
    if request.user.is_authenticated:
        cart, created = Cart.objects.get_or_create(user=request.user)
    else:
        session_id = request.session.session_key
        if not session_id:
            request.session.create()
            session_id = request.session.session_key
        cart, created = Cart.objects.get_or_create(session_id=session_id)
    return cart

def seller_forbidden(user):
    """Return True if the user is a seller (should be blocked from buyer actions)."""
    return user.is_authenticated and user.profile.user_type == 'seller'

def is_flash_sale_day():
    """Return True if today is Friday (flash sale day)."""
    return datetime.today().weekday() == 4  # Monday=0, Sunday=6 → Friday=4

# -------------------------------
# Home and Product Views
# -------------------------------

class HomeView(ListView):
    model = Product
    template_name = 'shop/home.html'
    context_object_name = 'products'
    paginate_by = 12

    def get_queryset(self):
        queryset = Product.objects.all().order_by('-created_at')
        # Search
        q = self.request.GET.get('q')
        if q:
            queryset = queryset.filter(title__icontains=q) | queryset.filter(description__icontains=q)
        # Category filter
        cat = self.request.GET.get('category')
        if cat:
            queryset = queryset.filter(category__slug=cat)
        # Price range
        min_price = self.request.GET.get('min_price')
        max_price = self.request.GET.get('max_price')
        if min_price:
            queryset = queryset.filter(price__gte=min_price)
        if max_price:
            queryset = queryset.filter(price__lte=max_price)
        return queryset

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['categories'] = Category.objects.all()
        context['search_query'] = self.request.GET.get('q', '')
        return context

class ProductByCategoryView(ListView):
    model = Product
    template_name = 'shop/product_list.html'
    context_object_name = 'products'
    paginate_by = 12

    def get_queryset(self):
        self.category = get_object_or_404(Category, slug=self.kwargs['slug'])
        return Product.objects.filter(category=self.category).order_by('-created_at')

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['category'] = self.category
        return context

class ProductDetailView(DetailView):
    model = Product
    template_name = 'shop/product_detail.html'
    context_object_name = 'product'

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        product = self.get_object()
        context['reviews'] = product.reviews.all().order_by('-created_at')
        if self.request.user.is_authenticated:
            existing_review = product.reviews.filter(user=self.request.user).first()
            if existing_review:
                context['user_review'] = existing_review
            else:
                context['review_form'] = ReviewForm()
        return context

    def post(self, request, *args, **kwargs):
        if not request.user.is_authenticated:
            return redirect('login')
        product = self.get_object()
        if product.reviews.filter(user=request.user).exists():
            messages.error(request, "You have already reviewed this product.")
            return redirect('product_detail', pk=product.pk, slug=slugify(product.title))
        form = ReviewForm(request.POST)
        if form.is_valid():
            review = form.save(commit=False)
            review.product = product
            review.user = request.user
            review.save()
            messages.success(request, "Your review has been added.")
        else:
            messages.error(request, "There was an error with your review.")
        return redirect('product_detail', pk=product.pk, slug=slugify(product.title))

# -------------------------------
# Authentication
# -------------------------------

def register(request):
    if request.method == 'POST':
        form = UserRegistrationForm(request.POST)
        if form.is_valid():
            form.save()
            messages.success(request, "Account created! You can now log in.")
            return redirect('login')
    else:
        form = UserRegistrationForm()
    return render(request, 'registration/register.html', {'form': form})

# -------------------------------
# Contact View (updated to handle form)
# -------------------------------

def contact(request):
    if request.method == 'POST':
        form = ContactForm(request.POST)
        if form.is_valid():
            form.save()
            messages.success(request, "Your message has been sent. We'll get back to you soon.")
            return redirect('contact')
    else:
        form = ContactForm()
    return render(request, 'shop/contact.html', {'form': form})

# -------------------------------
# Buyer Dashboard (Enhanced)
# -------------------------------

@login_required
def buyer_dashboard(request):
    if request.user.profile.user_type != 'buyer':
        messages.error(request, "Access denied. This page is for buyers only.")
        return redirect('home')
    orders = Order.objects.filter(user=request.user).order_by('-created_at')[:5]
    reviews = Review.objects.filter(user=request.user).order_by('-created_at')[:5]
    recommended = Product.objects.filter(stock__gt=0).order_by('-created_at')[:4]
    context = {
        'orders': orders,
        'reviews': reviews,
        'recommended': recommended,
    }
    return render(request, 'shop/buyer_dashboard.html', context)

# -------------------------------
# Seller Dashboard (Enhanced)
# -------------------------------

@login_required
def seller_dashboard(request):
    if request.user.profile.user_type != 'seller':
        messages.error(request, "Access denied. This page is for sellers only.")
        return redirect('home')
    products = Product.objects.filter(seller=request.user).order_by('-created_at')
    order_items = OrderItem.objects.filter(product__seller=request.user).select_related('order', 'product').order_by('-order__created_at')[:10]
    # Group by order
    orders_dict = {}
    for item in order_items:
        order = item.order
        if order.id not in orders_dict:
            orders_dict[order.id] = {
                'order': order,
                'items': [],
                'customer': order.user
            }
        orders_dict[order.id]['items'].append(item)
    recent_orders = list(orders_dict.values())
    total_sales = OrderItem.objects.filter(
        product__seller=request.user,
        order__payment_status='paid'
    ).aggregate(total=Sum(F('quantity') * F('price')))['total'] or 0
    total_orders = Order.objects.filter(
        items__product__seller=request.user,
        payment_status='paid'
    ).distinct().count()
    low_stock = products.filter(stock__lt=5).count()
    context = {
        'products': products,
        'recent_orders': recent_orders,
        'total_sales': total_sales,
        'total_orders': total_orders,
        'low_stock': low_stock,
    }
    return render(request, 'shop/seller_dashboard.html', context)

# -------------------------------
# Seller Product Management
# -------------------------------

@login_required
def product_create(request):
    if request.user.profile.user_type != 'seller':
        messages.error(request, "Only sellers can add products.")
        return redirect('home')
    if request.method == 'POST':
        form = ProductForm(request.POST, request.FILES)
        if form.is_valid():
            product = form.save(commit=False)
            product.seller = request.user
            product.save()
            messages.success(request, "Product added successfully.")
            return redirect('seller_dashboard')
    else:
        form = ProductForm()
    return render(request, 'shop/product_form.html', {'form': form, 'title': 'Add Product'})

@login_required
def product_edit(request, pk):
    product = get_object_or_404(Product, pk=pk, seller=request.user)
    if request.method == 'POST':
        form = ProductForm(request.POST, request.FILES, instance=product)
        if form.is_valid():
            form.save()
            messages.success(request, "Product updated successfully.")
            return redirect('seller_dashboard')
    else:
        form = ProductForm(instance=product)
    return render(request, 'shop/product_form.html', {'form': form, 'title': 'Edit Product'})

@login_required
def product_delete(request, pk):
    product = get_object_or_404(Product, pk=pk, seller=request.user)
    if request.method == 'POST':
        product.delete()
        messages.success(request, "Product deleted successfully.")
        return redirect('seller_dashboard')
    return render(request, 'shop/product_confirm_delete.html', {'product': product})

# -------------------------------
# Cart Views (with seller block and flash sale)
# -------------------------------

@require_POST
def add_to_cart(request, product_id):
    if seller_forbidden(request.user):
        messages.error(request, "Sellers cannot add items to cart.")
        return redirect('seller_dashboard')
    product = get_object_or_404(Product, id=product_id)
    cart = get_or_create_cart(request)
    cart_item, created = CartItem.objects.get_or_create(cart=cart, product=product)
    if not created:
        cart_item.quantity += 1
        cart_item.save()
    messages.success(request, f"{product.title} added to cart.")
    return redirect('product_detail', pk=product.id, slug=slugify(product.title))

def cart_detail(request):
    if seller_forbidden(request.user):
        messages.error(request, "Sellers cannot view cart.")
        return redirect('seller_dashboard')
    cart = get_or_create_cart(request)
    cart_items = cart.items.all()
    flash_sale_active = is_flash_sale_day()
    cart_total = 0
    for item in cart_items:
        if flash_sale_active:
            item.current_price = item.product.flash_sale_price()
        else:
            item.current_price = item.product.discounted_price()
        item.total_price = item.quantity * item.current_price
        cart_total += item.total_price
    return render(request, 'shop/cart.html', {
        'cart': cart,
        'cart_items': cart_items,
        'cart_total': cart_total,
        'flash_sale_active': flash_sale_active,
    })

@require_POST
def update_cart_item(request, item_id):
    if seller_forbidden(request.user):
        messages.error(request, "Sellers cannot modify cart.")
        return redirect('seller_dashboard')
    cart_item = get_object_or_404(CartItem, id=item_id)
    cart = get_or_create_cart(request)
    if cart_item.cart != cart:
        messages.error(request, "You cannot modify this item.")
        return redirect('cart_detail')
    form = CartItemForm(request.POST, instance=cart_item)
    if form.is_valid():
        if form.cleaned_data['quantity'] > 0:
            form.save()
        else:
            cart_item.delete()
    return redirect('cart_detail')

@require_POST
def remove_from_cart(request, item_id):
    if seller_forbidden(request.user):
        messages.error(request, "Sellers cannot remove items from cart.")
        return redirect('seller_dashboard')
    cart_item = get_object_or_404(CartItem, id=item_id)
    cart = get_or_create_cart(request)
    if cart_item.cart == cart:
        cart_item.delete()
        messages.success(request, "Item removed from cart.")
    return redirect('cart_detail')

# -------------------------------
# Checkout & Address Views (with seller block and flash sale)
# -------------------------------

@login_required
def checkout(request):
    if seller_forbidden(request.user):
        messages.error(request, "Sellers cannot proceed to checkout.")
        return redirect('seller_dashboard')
    cart = get_or_create_cart(request)
    if cart.items.count() == 0:
        messages.warning(request, "Your cart is empty.")
        return redirect('cart_detail')

    if request.method == 'POST':
        form = CheckoutForm(request.POST, user=request.user)
        if form.is_valid():
            address = form.cleaned_data['shipping_address']
            payment_method = form.cleaned_data['payment_method']
            flash_sale_active = is_flash_sale_day()
            subtotal = 0
            delivery_fee = 150  # Fixed fee

            # Create order (temporary values, will update after calculating subtotal)
            order = Order.objects.create(
                user=request.user,
                shipping_address=address,
                subtotal=0,
                delivery_fee=delivery_fee,
                total=0
            )

            # Transfer cart items to order items and reduce stock
            for item in cart.items.all():
                product = item.product
                if product.stock >= item.quantity:
                    if flash_sale_active:
                        item_price = product.flash_sale_price()
                    else:
                        item_price = product.discounted_price()
                    OrderItem.objects.create(
                        order=order,
                        product=product,
                        quantity=item.quantity,
                        price=item_price
                    )
                    product.stock -= item.quantity
                    product.save()
                    subtotal += item_price * item.quantity
                else:
                    messages.error(request, f"Insufficient stock for {product.title}")
                    order.delete()
                    return redirect('cart_detail')

            # Update order with correct totals
            order.subtotal = subtotal
            order.total = subtotal + delivery_fee
            order.save()

            # Clear cart
            cart.items.all().delete()

            # Create payment record
            Payment.objects.create(order=order, method=payment_method, amount=order.total)

            return redirect('process_payment', order_id=order.id)
    else:
        form = CheckoutForm(user=request.user)

    if not Address.objects.filter(user=request.user).exists():
        messages.info(request, "Please add a shipping address first.")
        return redirect('add_address')

    return render(request, 'shop/checkout.html', {'form': form, 'cart': cart})

@login_required
def add_address(request):
    if seller_forbidden(request.user):
        messages.error(request, "Sellers cannot add addresses.")
        return redirect('seller_dashboard')
    if request.method == 'POST':
        form = AddressForm(request.POST)
        if form.is_valid():
            address = form.save(commit=False)
            address.user = request.user
            address.save()
            messages.success(request, "Address added successfully.")
            next_url = request.GET.get('next', 'checkout')
            return redirect(next_url)
    else:
        form = AddressForm()
    return render(request, 'shop/address_form.html', {'form': form})

# -------------------------------
# Payment Processing (with seller block)
# -------------------------------

@login_required
def process_payment(request, order_id):
    if seller_forbidden(request.user):
        messages.error(request, "Sellers cannot process payments.")
        return redirect('seller_dashboard')
    order = get_object_or_404(Order, id=order_id, user=request.user)
    payment = order.payment

    if payment.method == 'mpesa':
        # Redirect to PesaPal initiation
        return redirect('pesapal_payment', order_id=order.id)
    elif payment.method == 'cash_on_delivery':
        # Directly mark as pending (cash on delivery)
        payment.status = 'pending'
        payment.save()
        messages.success(request, f"Order placed! You'll pay on delivery. Order number: {order.order_number}")
        return redirect('order_detail', order_id=order.id)
    else:
        messages.error(request, "Unsupported payment method.")
        return redirect('order_detail', order_id=order.id)

@login_required
def pesapal_payment(request, order_id):
    if seller_forbidden(request.user):
        messages.error(request, "Sellers cannot make payments.")
        return redirect('seller_dashboard')
    order = get_object_or_404(Order, id=order_id, user=request.user)
    payment = order.payment

    consumer_key = settings.PESAPAL_CONSUMER_KEY
    consumer_secret = settings.PESAPAL_CONSUMER_SECRET
    test = settings.PESAPAL_TEST

    if test:
        token_url = "https://cybqa.pesapal.com/pesapalv3/api/Auth/RequestToken"
        submit_url = "https://cybqa.pesapal.com/pesapalv3/api/Transactions/SubmitOrderRequest"
    else:
        token_url = "https://pay.pesapal.com/v3/api/Auth/RequestToken"
        submit_url = "https://pay.pesapal.com/v3/api/Transactions/SubmitOrderRequest"

    # Step 1: Get access token
    auth = base64.b64encode(f"{consumer_key}:{consumer_secret}".encode()).decode()
    headers = {
        'Accept': 'application/json',
        'Content-Type': 'application/json',
        'Authorization': f'Basic {auth}'
    }
    try:
        token_response = requests.get(token_url, headers=headers)
        token_data = token_response.json()
        logger.info(f"PesaPal token response: {token_data}")  # Debug log
        if 'token' not in token_data:
            messages.error(request, f"PesaPal auth failed: {token_data}")
            return redirect('order_detail', order_id=order.id)
        access_token = token_data['token']
    except Exception as e:
        messages.error(request, f"PesaPal authentication error: {str(e)}")
        return redirect('order_detail', order_id=order.id)

    # Step 2: Build callback URL (user will return here after payment)
    callback_url = request.build_absolute_uri(reverse('pesapal_callback')) + f"?order_id={order.id}"

    # Step 3: Submit order
    order_data = {
        "id": f"ORDER-{order.order_number}",
        "currency": settings.PESAPAL_CURRENCY,
        "amount": float(order.total),
        "description": f"Payment for order {order.order_number}",
        "callback_url": callback_url,
        "notification_id": "",  # We're not using IPN, leave empty
        "billing_address": {
            "email_address": request.user.email,
            "phone_number": order.shipping_address.phone_number if order.shipping_address else "",
            "country_code": "KE",
            "first_name": request.user.first_name or request.user.username,
            "middle_name": "",
            "last_name": "",
            "line_1": order.shipping_address.address_line if order.shipping_address else "",
            "line_2": "",
            "city": order.shipping_address.town if order.shipping_address else "",
            "state": order.shipping_address.county if order.shipping_address else "",
            "postal_code": "",
            "zip_code": ""
        }
    }

    headers = {
        'Accept': 'application/json',
        'Content-Type': 'application/json',
        'Authorization': f'Bearer {access_token}'
    }
    try:
        submit_response = requests.post(submit_url, json=order_data, headers=headers)
        submit_data = submit_response.json()
        logger.info(f"PesaPal submit response: {submit_data}")
        if submit_data.get('status') == '200' and submit_data.get('redirect_url'):
            # Save merchant reference and tracking ID
            payment.pesapal_merchant_reference = submit_data.get('merchant_reference')
            payment.pesapal_transaction_tracking_id = submit_data.get('tracking_id')
            payment.save()
            # Redirect user to PesaPal payment page
            return redirect(submit_data['redirect_url'])
        else:
            error_msg = submit_data.get('error', {}).get('message', 'Unknown error')
            messages.error(request, f"PesaPal order submission failed: {error_msg}")
            return redirect('order_detail', order_id=order.id)
    except Exception as e:
        messages.error(request, f"PesaPal communication error: {str(e)}")
        return redirect('order_detail', order_id=order.id)

@csrf_exempt
def pesapal_callback(request):
    """Handle user return from PesaPal and IPN notifications."""
    # This endpoint does not need seller check because it's called by PesaPal, not by a logged-in user necessarily.
    if request.method == 'POST':
        # IPN notification from PesaPal
        try:
            data = json.loads(request.body)
            logger.info(f"IPN received: {data}")
            order_tracking_id = data.get('OrderTrackingId')
            order_merchant_reference = data.get('OrderMerchantReference')
            payment_status = data.get('PaymentStatusDescription')

            # Find payment by tracking ID
            try:
                payment = Payment.objects.get(pesapal_transaction_tracking_id=order_tracking_id)
                payment.payment_status_description = payment_status
                if payment_status and payment_status.lower() == 'completed':
                    payment.status = 'completed'
                    payment.order.payment_status = 'paid'
                    payment.order.order_status = 'processing'
                    payment.order.save()
                else:
                    payment.status = 'failed'
                payment.save()
                return HttpResponse("OK", status=200)
            except Payment.DoesNotExist:
                logger.error(f"Payment not found for tracking ID: {order_tracking_id}")
                return HttpResponse("Not Found", status=404)
        except Exception as e:
            logger.error(f"IPN processing error: {str(e)}")
            return HttpResponseBadRequest("Invalid request")

    elif request.method == 'GET':
        # User redirected back after payment
        order_id = request.GET.get('order_id')
        order_tracking_id = request.GET.get('OrderTrackingId')
        order_merchant_reference = request.GET.get('OrderMerchantReference')

        if not order_id or not order_tracking_id:
            messages.error(request, "Invalid payment callback.")
            return redirect('home')

        try:
            order = Order.objects.get(id=order_id, user=request.user)
            payment = order.payment
        except Order.DoesNotExist:
            messages.error(request, "Order not found.")
            return redirect('home')

        # Query PesaPal transaction status
        consumer_key = settings.PESAPAL_CONSUMER_KEY
        consumer_secret = settings.PESAPAL_CONSUMER_SECRET
        test = settings.PESAPAL_TEST

        if test:
            token_url = "https://cybqa.pesapal.com/pesapalv3/api/Auth/RequestToken"
            status_url = "https://cybqa.pesapal.com/pesapalv3/api/Transactions/GetTransactionStatus"
        else:
            token_url = "https://pay.pesapal.com/v3/api/Auth/RequestToken"
            status_url = "https://pay.pesapal.com/v3/api/Transactions/GetTransactionStatus"

        # Get token
        auth = base64.b64encode(f"{consumer_key}:{consumer_secret}".encode()).decode()
        headers = {
            'Accept': 'application/json',
            'Content-Type': 'application/json',
            'Authorization': f'Basic {auth}'
        }
        try:
            token_response = requests.get(token_url, headers=headers)
            token_data = token_response.json()
            if 'token' not in token_data:
                messages.error(request, f"Could not verify payment: {token_data}")
                return redirect('order_detail', order_id=order.id)
            access_token = token_data['token']
        except Exception as e:
            messages.error(request, f"Could not verify payment status: {str(e)}")
            return redirect('order_detail', order_id=order.id)

        # Query status
        status_payload = {
            "orderTrackingId": order_tracking_id
        }
        headers = {
            'Accept': 'application/json',
            'Content-Type': 'application/json',
            'Authorization': f'Bearer {access_token}'
        }
        try:
            status_response = requests.post(status_url, json=status_payload, headers=headers)
            status_data = status_response.json()
            logger.info(f"Status query response: {status_data}")
            payment_status = status_data.get('payment_status_description', '').lower()
            if payment_status == 'completed':
                payment.status = 'completed'
                payment.transaction_id = order_tracking_id
                payment.payment_status_description = status_data.get('payment_status_description')
                payment.save()
                order.payment_status = 'paid'
                order.order_status = 'processing'
                order.save()
                messages.success(request, f"Payment successful! Your order number is {order.order_number}")
            else:
                payment.status = 'failed'
                payment.payment_status_description = status_data.get('payment_status_description')
                payment.save()
                messages.error(request, f"Payment failed: {status_data.get('payment_status_description')}")
        except Exception as e:
            messages.error(request, f"Error verifying payment: {str(e)}")

        return redirect('order_detail', order_id=order.id)

    return HttpResponseBadRequest("Invalid request method")

# -------------------------------
# Order Views (with seller block)
# -------------------------------

@login_required
def order_history(request):
    if seller_forbidden(request.user):
        messages.error(request, "Sellers cannot view order history.")
        return redirect('seller_dashboard')
    orders = Order.objects.filter(user=request.user).order_by('-created_at')
    return render(request, 'shop/order_history.html', {'orders': orders})

@login_required
def order_detail(request, order_id):
    if seller_forbidden(request.user):
        messages.error(request, "Sellers cannot view order details.")
        return redirect('seller_dashboard')
    order = get_object_or_404(Order, id=order_id, user=request.user)
    return render(request, 'shop/order_detail.html', {'order': order})

# -------------------------------
# Seller Order Management
# -------------------------------

@login_required
def seller_orders(request):
    if request.user.profile.user_type != 'seller':
        messages.error(request, "Access denied.")
        return redirect('home')
    order_items = OrderItem.objects.filter(product__seller=request.user).select_related('order', 'product').order_by('-order__created_at')
    orders_dict = {}
    for item in order_items:
        order = item.order
        if order.id not in orders_dict:
            orders_dict[order.id] = {
                'order': order,
                'items': [],
                'customer': order.user
            }
        orders_dict[order.id]['items'].append(item)
    orders = orders_dict.values()
    return render(request, 'shop/seller_orders.html', {'orders': orders})