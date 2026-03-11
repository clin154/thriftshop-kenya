from django.contrib import admin
from django.contrib.auth.admin import UserAdmin
from django.contrib.auth.models import User
from django.utils import timezone
from .models import (
    Category, Product, Review, UserProfile,
    Cart, CartItem, Address, Order, OrderItem, Payment,
    ContactMessage  # added for contact form messages
)

# -------------------------------
# Inline classes
# -------------------------------

class UserProfileInline(admin.StackedInline):
    model = UserProfile
    can_delete = False
    verbose_name_plural = 'Profile'

class OrderItemInline(admin.TabularInline):
    model = OrderItem
    extra = 0
    readonly_fields = ('product', 'quantity', 'price', 'get_total')
    can_delete = False

    def get_total(self, obj):
        return obj.get_total()
    get_total.short_description = 'Total'

class PaymentInline(admin.StackedInline):
    model = Payment
    can_delete = False
    readonly_fields = ('method', 'amount', 'transaction_id', 'status', 'created_at', 'updated_at',
                       'pesapal_transaction_tracking_id', 'pesapal_merchant_reference', 'payment_status_description')
    extra = 0

# -------------------------------
# Custom User Admin
# -------------------------------

class CustomUserAdmin(UserAdmin):
    inlines = [UserProfileInline]
    list_display = ('username', 'email', 'first_name', 'last_name', 'is_staff', 'get_user_type')
    list_select_related = ('profile',)

    def get_user_type(self, instance):
        return instance.profile.user_type
    get_user_type.short_description = 'User Type'

admin.site.unregister(User)
admin.site.register(User, CustomUserAdmin)

# -------------------------------
# Category Admin
# -------------------------------

@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    prepopulated_fields = {'slug': ('name',)}
    list_display = ('name', 'type')
    list_filter = ('type',)
    search_fields = ('name',)

# -------------------------------
# Product Admin
# -------------------------------

@admin.register(Product)
class ProductAdmin(admin.ModelAdmin):
    list_display = ('title', 'category', 'seller', 'price', 'discount_percentage', 'stock', 'created_at')
    list_filter = ('category', 'seller', 'created_at')
    search_fields = ('title', 'description', 'seller__username')
    readonly_fields = ('discounted_price', 'created_at', 'updated_at')
    fieldsets = (
        (None, {
            'fields': ('seller', 'category', 'title', 'description', 'image')
        }),
        ('Pricing', {
            'fields': ('price', 'discount_percentage', 'discounted_price', 'stock')
        }),
        ('Timestamps', {
            'fields': ('created_at', 'updated_at'),
            'classes': ('collapse',)
        }),
    )

# -------------------------------
# Review Admin
# -------------------------------

@admin.register(Review)
class ReviewAdmin(admin.ModelAdmin):
    list_display = ('product', 'user', 'rating', 'created_at', 'admin_remark')
    list_filter = ('rating', 'created_at')
    search_fields = ('user__username', 'product__title', 'comment')
    readonly_fields = ('created_at', 'remark_created_at')
    fields = ('product', 'user', 'rating', 'comment', 'created_at', 'admin_remark', 'remark_created_at')

# -------------------------------
# Address Admin
# -------------------------------

@admin.register(Address)
class AddressAdmin(admin.ModelAdmin):
    list_display = ('user', 'full_name', 'town', 'county', 'phone_number', 'is_default')
    list_filter = ('county', 'is_default')
    search_fields = ('user__username', 'full_name', 'phone_number')

# -------------------------------
# Order Admin
# -------------------------------

@admin.register(Order)
class OrderAdmin(admin.ModelAdmin):
    list_display = ('order_number', 'user', 'total', 'order_status', 'payment_status', 'created_at')
    list_filter = ('order_status', 'payment_status', 'created_at')
    search_fields = ('order_number', 'user__username', 'user__email')
    readonly_fields = ('order_number', 'subtotal', 'delivery_fee', 'total', 'created_at', 'updated_at')
    fieldsets = (
        ('Order Information', {
            'fields': ('order_number', 'user', 'shipping_address', 'created_at', 'updated_at')
        }),
        ('Financials', {
            'fields': ('subtotal', 'delivery_fee', 'total')
        }),
        ('Status', {
            'fields': ('order_status', 'payment_status')
        }),
    )
    inlines = [OrderItemInline, PaymentInline]

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return request.user.is_superuser

# -------------------------------
# OrderItem Admin
# -------------------------------

@admin.register(OrderItem)
class OrderItemAdmin(admin.ModelAdmin):
    list_display = ('order', 'product', 'quantity', 'price', 'get_total')
    list_filter = ('order__order_status',)
    search_fields = ('order__order_number', 'product__title')
    readonly_fields = ('order', 'product', 'quantity', 'price', 'get_total')

    def get_total(self, obj):
        return obj.get_total()
    get_total.short_description = 'Total'

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False

# -------------------------------
# Payment Admin
# -------------------------------

@admin.register(Payment)
class PaymentAdmin(admin.ModelAdmin):
    list_display = ('order', 'method', 'amount', 'status', 'transaction_id', 'created_at')
    list_filter = ('method', 'status')
    search_fields = ('order__order_number', 'transaction_id')
    readonly_fields = ('order', 'method', 'amount', 'transaction_id', 'status', 'created_at', 'updated_at',
                       'pesapal_transaction_tracking_id', 'pesapal_merchant_reference', 'payment_status_description')

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False

# -------------------------------
# Cart and CartItem
# -------------------------------

@admin.register(Cart)
class CartAdmin(admin.ModelAdmin):
    list_display = ('id', 'user', 'session_id', 'created_at', 'updated_at', 'get_total_items')
    search_fields = ('user__username', 'session_id')
    readonly_fields = ('created_at', 'updated_at')

    def get_total_items(self, obj):
        return obj.get_total_items()
    get_total_items.short_description = 'Items'

@admin.register(CartItem)
class CartItemAdmin(admin.ModelAdmin):
    list_display = ('cart', 'product', 'quantity', 'added_at')
    list_filter = ('added_at',)
    search_fields = ('product__title',)

# -------------------------------
# Contact Message Admin
# -------------------------------

@admin.register(ContactMessage)
class ContactMessageAdmin(admin.ModelAdmin):
    list_display = ('name', 'email', 'subject', 'created_at', 'is_read')
    list_filter = ('is_read', 'created_at')
    search_fields = ('name', 'email', 'subject', 'message')
    readonly_fields = ('created_at', 'response_created_at')
    fieldsets = (
        ('Message Details', {
            'fields': ('name', 'email', 'subject', 'message', 'created_at')
        }),
        ('Admin Response', {
            'fields': ('is_read', 'admin_response', 'response_created_at'),
            'classes': ('wide',)
        }),
    )
    actions = ['mark_as_read']

    def mark_as_read(self, request, queryset):
        queryset.update(is_read=True)
    mark_as_read.short_description = "Mark selected messages as read"