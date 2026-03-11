import random
import base64
import io
import os
from django.core.management.base import BaseCommand
from django.contrib.auth.models import User
from django.core.files.base import ContentFile
from django.db import transaction
from django.conf import settings
from PIL import Image, ImageDraw, ImageFont
from shop.models import Category, Product, UserProfile

# A tiny 1x1 transparent GIF as a fallback (kept just in case)
PLACEHOLDER_GIF = base64.b64decode('R0lGODlhAQABAIAAAAAAAP///yH5BAEAAAAALAAAAAABAAEAAAIBRAA7')

def generate_product_image(title, category_name):
    """Generate a colored image with the product title."""
    # Create a 400x400 image with a random pastel background
    width, height = 400, 400
    # Seed color based on category name for consistency
    random.seed(category_name)
    bg_color = (random.randint(100, 255), random.randint(100, 255), random.randint(100, 255))
    random.seed()  # reset seed

    image = Image.new('RGB', (width, height), bg_color)
    draw = ImageDraw.Draw(image)

    # Try to use a truetype font, fallback to default
    try:
        # You can place a .ttf file in static/fonts/ or use system font
        font_path = os.path.join(settings.BASE_DIR, 'static', 'fonts', 'arial.ttf')
        if os.path.exists(font_path):
            font = ImageFont.truetype(font_path, 40)
        else:
            font = ImageFont.load_default()
    except:
        font = ImageFont.load_default()

    # Draw title text in white, centered
    text = title
    bbox = draw.textbbox((0, 0), text, font=font)
    text_width = bbox[2] - bbox[0]
    text_height = bbox[3] - bbox[1]
    position = ((width - text_width) // 2, (height - text_height) // 2)
    draw.text(position, text, fill="white", font=font)

    # Save image to bytes
    img_io = io.BytesIO()
    image.save(img_io, format='PNG')
    img_io.seek(0)
    return img_io

class Command(BaseCommand):
    help = 'Creates demo categories, a demo seller, and demo products with generated images'

    @transaction.atomic
    def handle(self, *args, **options):
        self.stdout.write('Creating demo data...')

        # ----- Create demo seller -----
        seller_username = 'demoseller'
        seller, created = User.objects.get_or_create(username=seller_username)
        if created:
            seller.set_password('demopass123')
            seller.email = 'seller@demo.com'
            seller.save()
            self.stdout.write(f'Created seller user: {seller_username} (password: demopass123)')
        else:
            self.stdout.write(f'Seller user already exists: {seller_username}')

        # Ensure profile exists and is a seller
        profile, _ = UserProfile.objects.get_or_create(user=seller)
        if profile.user_type != 'seller':
            profile.user_type = 'seller'
            profile.phone_number = '0712345678'
            profile.location = 'Nakuru'
            profile.save()
            self.stdout.write('Updated existing profile to seller.')

        # ----- Create categories -----
        categories_data = [
            ('clothing', 'Jackets'),
            ('clothing', 'T-shirts'),
            ('clothing', 'Shirts'),
            ('clothing', 'Dresses'),
            ('shoes', 'Sneakers'),
            ('shoes', 'Sandals'),
            ('shoes', 'Boots'),
        ]
        for cat_type, cat_name in categories_data:
            slug = cat_name.lower().replace(' ', '-')
            cat, created = Category.objects.get_or_create(
                name=cat_name,
                type=cat_type,
                defaults={'slug': slug}
            )
            if created:
                self.stdout.write(f'Created category: {cat_name}')
            else:
                self.stdout.write(f'Category already exists: {cat_name}')

        # ----- Create demo products -----
        products_data = [
            # Clothing
            ('Jackets', 'Classic Denim Jacket', 'A stylish denim jacket for all seasons.', 2500, 10),
            ('Jackets', 'Leather Biker Jacket', 'Genuine leather jacket, perfect for cool evenings.', 5500, 15),
            ('T-shirts', 'Plain White T-shirt', '100% cotton, comfortable fit.', 800, 5),
            ('T-shirts', 'Graphic Print Tee', 'Cool graphic print, available in various sizes.', 1200, 0),
            ('Shirts', 'Checked Casual Shirt', 'Red and black check, regular fit.', 1800, 10),
            ('Shirts', 'Formal Office Shirt', 'White, slim fit, wrinkle-resistant.', 2200, 5),
            ('Dresses', 'Summer Floral Dress', 'Lightweight floral dress, knee-length.', 3200, 20),
            ('Dresses', 'Evening Gown', 'Elegant black gown, floor-length.', 7500, 0),
            # Shoes
            ('Sneakers', 'White Low-top Sneakers', 'Classic white sneakers, unisex.', 2900, 10),
            ('Sneakers', 'Running Shoes', 'Breathable mesh, cushioned sole.', 3800, 15),
            ('Sandals', 'Leather Flip-flops', 'Comfortable leather sandals for everyday wear.', 1500, 5),
            ('Sandals', 'Sports Sandals', 'Adjustable straps, ideal for hiking.', 2700, 0),
            ('Boots', 'Ankle Boots', 'Brown leather ankle boots, block heel.', 4200, 10),
            ('Boots', 'Winter Snow Boots', 'Waterproof, insulated, fur-lined.', 5900, 10),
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
                # Generate a unique image for this product
                img_io = generate_product_image(title, cat_name)
                filename = f"{title.replace(' ', '_')}.png"
                product.image.save(filename, ContentFile(img_io.getvalue()), save=True)
                self.stdout.write(f'Created product: {title}')
            else:
                self.stdout.write(f'Product already exists: {title}')

        self.stdout.write(self.style.SUCCESS('Demo data creation completed.'))