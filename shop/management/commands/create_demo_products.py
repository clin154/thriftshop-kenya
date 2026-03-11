import random
import base64
import io
import os
import urllib.request
from django.core.management.base import BaseCommand
from django.contrib.auth.models import User
from django.core.files.base import ContentFile
from django.db import transaction
from django.conf import settings
from shop.models import Category, Product, UserProfile

# Mapping of product titles to real image URLs (you'll need to download these)
# Replace these with actual Burst image URLs after finding good ones
IMAGE_URLS = {
    'Classic Denim Jacket': 'https://burst.shopify.com/photos/denim-jacket-1/download',
    'Leather Biker Jacket': 'https://burst.shopify.com/photos/leather-jacket/download',
    'Plain White T-shirt': 'https://burst.shopify.com/photos/white-t-shirt/download',
    'Graphic Print Tee': 'https://burst.shopify.com/photos/graphic-tee/download',
    'Checked Casual Shirt': 'https://burst.shopify.com/photos/casual-shirt/download',
    'White Low-top Sneakers': 'https://burst.shopify.com/photos/white-sneakers/download',
    # Add more as you find good images
}

def download_product_image(title):
    """Try to download a real image, fall back to generated placeholder."""
    try:
        if title in IMAGE_URLS:
            response = urllib.request.urlopen(IMAGE_URLS[title])
            return ContentFile(response.read())
    except:
        pass
    
    # Fallback to generated image
    return generate_fallback_image(title)

def generate_fallback_image(title):
    """Generate a simple colored image as fallback."""
    from PIL import Image, ImageDraw, ImageFont
    width, height = 400, 400
    bg_color = (random.randint(100, 255), random.randint(100, 255), random.randint(100, 255))
    image = Image.new('RGB', (width, height), bg_color)
    draw = ImageDraw.Draw(image)
    
    try:
        font = ImageFont.load_default()
        bbox = draw.textbbox((0, 0), title, font=font)
        text_width = bbox[2] - bbox[0]
        text_height = bbox[3] - bbox[1]
        position = ((width - text_width) // 2, (height - text_height) // 2)
        draw.text(position, title, fill="white", font=font)
    except:
        pass
    
    img_io = io.BytesIO()
    image.save(img_io, format='PNG')
    img_io.seek(0)
    return ContentFile(img_io.getvalue())

class Command(BaseCommand):
    help = 'Creates demo data with real product images'

    @transaction.atomic
    def handle(self, *args, **options):
        self.stdout.write('Creating demo data...')

        # Create demo seller (same as before)
        seller_username = 'demoseller'
        seller, created = User.objects.get_or_create(username=seller_username)
        if created:
            seller.set_password('demopass123')
            seller.email = 'seller@demo.com'
            seller.save()
            self.stdout.write(f'Created seller user: {seller_username}')

        # Ensure profile exists
        profile, _ = UserProfile.objects.get_or_create(user=seller)
        profile.user_type = 'seller'
        profile.save()

        # Create categories (same as before)
        categories_data = [
            ('clothing', 'Jackets'), ('clothing', 'T-shirts'),
            ('clothing', 'Shirts'), ('clothing', 'Dresses'),
            ('shoes', 'Sneakers'), ('shoes', 'Sandals'), ('shoes', 'Boots'),
        ]
        for cat_type, cat_name in categories_data:
            slug = cat_name.lower().replace(' ', '-')
            Category.objects.get_or_create(name=cat_name, type=cat_type, defaults={'slug': slug})

        # Create products with images
        products_data = [
            ('Jackets', 'Classic Denim Jacket', 'Classic denim jacket, perfect for casual wear', 2500, 10),
            ('Jackets', 'Leather Biker Jacket', 'Genuine leather jacket, edgy style', 5500, 15),
            ('T-shirts', 'Plain White T-shirt', '100% cotton, comfortable fit', 800, 5),
            ('T-shirts', 'Graphic Print Tee', 'Cool graphic print, various sizes', 1200, 0),
            ('Shirts', 'Checked Casual Shirt', 'Red and black check, regular fit', 1800, 10),
            ('Sneakers', 'White Low-top Sneakers', 'Classic white sneakers, unisex', 2900, 10),
            ('Sneakers', 'Running Shoes', 'Breathable mesh, cushioned sole', 3800, 15),
            ('Boots', 'Ankle Boots', 'Brown leather ankle boots', 4200, 10),
        ]

        for cat_name, title, desc, price, discount in products_data:
            category = Category.objects.get(name=cat_name)
            product, created = Product.objects.get_or_create(
                title=title,
                defaults={
                    'seller': seller,
                    'category': category,
                    'description': desc,
                    'price': price,
                    'discount_percentage': discount,
                    'stock': random.randint(5, 20)
                }
            )
            if created:
                image_content = download_product_image(title)
                filename = f"{title.replace(' ', '_')}.jpg"
                product.image.save(filename, image_content, save=True)
                self.stdout.write(f'Created product: {title} with image')
            else:
                self.stdout.write(f'Product already exists: {title}')

        self.stdout.write(self.style.SUCCESS('Demo data creation completed.'))
