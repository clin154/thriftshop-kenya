from django.urls import path
from django.contrib.auth import views as auth_views
from . import views

urlpatterns = [
    # Home and browsing
    path('', views.HomeView.as_view(), name='home'),
    path('category/<slug:slug>/', views.ProductByCategoryView.as_view(), name='category_products'),
    path('product/<int:pk>-<slug:slug>/', views.ProductDetailView.as_view(), name='product_detail'),
    path('contact/', views.contact, name='contact'),

    # Authentication
    path('register/', views.register, name='register'),
    path('login/', auth_views.LoginView.as_view(template_name='registration/login.html'), name='login'),
    path('logout/', auth_views.LogoutView.as_view(), name='logout'),

    # Dashboards
    path('dashboard/buyer/', views.buyer_dashboard, name='buyer_dashboard'),
    path('dashboard/seller/', views.seller_dashboard, name='seller_dashboard'),

    # Seller product management
    path('product/add/', views.product_create, name='product_create'),
    path('product/<int:pk>/edit/', views.product_edit, name='product_edit'),
    path('product/<int:pk>/delete/', views.product_delete, name='product_delete'),

    # Cart
    path('cart/', views.cart_detail, name='cart_detail'),
    path('cart/add/<int:product_id>/', views.add_to_cart, name='add_to_cart'),
    path('cart/update/<int:item_id>/', views.update_cart_item, name='update_cart_item'),
    path('cart/remove/<int:item_id>/', views.remove_from_cart, name='remove_from_cart'),

    # Checkout & Address
    path('checkout/', views.checkout, name='checkout'),
    path('address/add/', views.add_address, name='add_address'),
    path('payment/<int:order_id>/', views.process_payment, name='process_payment'),

    # Orders
    path('orders/', views.order_history, name='order_history'),
    path('order/<int:order_id>/', views.order_detail, name='order_detail'),

    # Seller orders
    path('seller/orders/', views.seller_orders, name='seller_orders'),

    # PesaPal payment routes
    path('payment/pesapal/<int:order_id>/', views.pesapal_payment, name='pesapal_payment'),
    path('payment/pesapal/callback/', views.pesapal_callback, name='pesapal_callback'),
]