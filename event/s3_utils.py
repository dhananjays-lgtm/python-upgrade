"""
Image utility functions for generating event images with text overlay using Pillow.
"""
import os
import traceback
import tempfile
from PIL import Image, ImageDraw, ImageFont
from django.conf import settings
from django.utils import timezone

print("DEBUG: image_utils.py loaded successfully")


# =========================================
# S3 Upload Helper (to avoid circular import)
# =========================================
def upload_file_to_s3(file_obj, filename, folder="campuslife/APTS/creative"):
    """
    Upload a file to S3 and return the S3 URL
    
    Args:
        file_obj: File object or file path (string)
        filename: Name to save the file as
        folder: S3 folder/prefix (default: "campuslife/APTS/creative")
    
    Returns:
        str: Full S3 URL of the uploaded file
    """
    try:
        from configure.models import S3bucketConfigure
        from rest_framework.exceptions import ValidationError
        import boto3
        
        s3_config = (
            S3bucketConfigure.objects
            .filter(is_active=True, whichapp='campuslife')
            .order_by("-id")
            .first()
        )

        if not s3_config:
            raise ValidationError("Active S3 configuration not found")

        s3 = boto3.client(
            "s3",
            aws_access_key_id=s3_config.s3_access_key_id,
            aws_secret_access_key=s3_config.s3_secret_access_key,
            region_name=s3_config.s3_region_name,
        )
        
        bucket = s3_config.s3_bucket_name
        
        # Construct S3 key
        s3_key = f"{folder}/{filename}"
        
        # Upload based on file type
        if isinstance(file_obj, str):
            # file_obj is a file path
            s3.upload_file(
                file_obj,
                bucket,
                s3_key,
                ExtraArgs={"ContentType": "image/jpeg"}
            )
        else:
            # file_obj is a file-like object
            s3.upload_fileobj(
                file_obj,
                bucket,
                s3_key,
                ExtraArgs={"ContentType": "image/jpeg"}
            )
        
        # Return permanent S3 URL
        s3_url = f"https://{bucket}.s3.amazonaws.com/{s3_key}"
        return s3_url
        
    except Exception as e:
        print(f"S3 upload error: {e}")
        raise


def get_font(size=60):
    """
    Get a font for text rendering.
    First tries bundled fonts, then system fonts.
    """
    # Get the directory where this script is located
    current_dir = os.path.dirname(os.path.abspath(__file__))
    bundled_fonts_dir = os.path.join(current_dir, 'fonts')
    
    # Priority 1: Bundled fonts (works on all platforms)
    bundled_fonts = [
        os.path.join(bundled_fonts_dir, 'arialbd.ttf'),
        os.path.join(bundled_fonts_dir, 'arial.ttf'),
    ]
    
    for font_path in bundled_fonts:
        if os.path.exists(font_path):
            try:
                font = ImageFont.truetype(font_path, size)
                print(f"DEBUG get_font: Using BUNDLED font {font_path} at size {size}")
                return font
            except Exception as e:
                print(f"DEBUG get_font: Failed to load bundled font {font_path}: {e}")
                continue
    
    # Priority 2: System fonts
    system_font_paths = [
        # Windows bold fonts
        "C:/Windows/Fonts/arialbd.ttf",
        "C:/Windows/Fonts/calibrib.ttf",
        "C:/Windows/Fonts/segoeuib.ttf",
        # Windows regular fonts
        "C:/Windows/Fonts/arial.ttf",
        "C:/Windows/Fonts/calibri.ttf",
        "C:/Windows/Fonts/segoeui.ttf",
        "C:/Windows/Fonts/tahoma.ttf",
        # Linux/Ubuntu fonts - common locations
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
        "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf",
        "/usr/share/fonts/truetype/freefont/FreeSansBold.ttf",
        "/usr/share/fonts/truetype/freefont/FreeSans.ttf",
        "/usr/share/fonts/truetype/ubuntu/Ubuntu-Bold.ttf",
        "/usr/share/fonts/truetype/ubuntu/Ubuntu-Regular.ttf",
        "/usr/share/fonts/TTF/DejaVuSans-Bold.ttf",
        "/usr/share/fonts/TTF/DejaVuSans.ttf",
        # CentOS/RHEL fonts
        "/usr/share/fonts/dejavu/DejaVuSans-Bold.ttf",
        "/usr/share/fonts/dejavu/DejaVuSans.ttf",
        "/usr/share/fonts/liberation/LiberationSans-Bold.ttf",
        "/usr/share/fonts/liberation/LiberationSans-Regular.ttf",
        # Alpine Linux
        "/usr/share/fonts/ttf-dejavu/DejaVuSans-Bold.ttf",
        "/usr/share/fonts/ttf-dejavu/DejaVuSans.ttf",
        # macOS fonts
        "/System/Library/Fonts/Helvetica.ttc",
        "/Library/Fonts/Arial.ttf",
    ]
    
    for font_path in system_font_paths:
        if os.path.exists(font_path):
            try:
                font = ImageFont.truetype(font_path, size)
                print(f"DEBUG get_font: Using SYSTEM font {font_path} at size {size}")
                return font
            except Exception as e:
                print(f"DEBUG get_font: Failed to load {font_path}: {e}")
                continue
    
    # Priority 3: Search for any TTF on Linux
    print("DEBUG get_font: No standard fonts found, searching for any TTF...")
    import subprocess
    try:
        result = subprocess.run(
            ['find', '/usr/share/fonts', '-name', '*.ttf', '-type', 'f'],
            capture_output=True, text=True, timeout=5
        )
        if result.stdout:
            for font_path in result.stdout.strip().split('\n')[:10]:
                if font_path and os.path.exists(font_path):
                    try:
                        font = ImageFont.truetype(font_path, size)
                        print(f"DEBUG get_font: Found and using font {font_path} at size {size}")
                        return font
                    except:
                        continue
    except Exception as e:
        print(f"DEBUG get_font: Font search failed: {e}")
    
    # Fallback to default font (will be tiny on Linux)
    print(f"DEBUG get_font: WARNING - Using default font, text will be small!")
    return ImageFont.load_default()


def wrap_text(text, font, max_width, draw):
    """
    Wrap text to fit within max_width. Returns list of lines.
    """
    words = text.split()
    lines = []
    current_line = []
    
    for word in words:
        test_line = ' '.join(current_line + [word])
        bbox = draw.textbbox((0, 0), test_line, font=font)
        text_width = bbox[2] - bbox[0]
        
        if text_width <= max_width:
            current_line.append(word)
        else:
            if current_line:
                lines.append(' '.join(current_line))
            current_line = [word]
    
    if current_line:
        lines.append(' '.join(current_line))
    
    return lines if lines else [text]


def calculate_optimal_font_size(text, img_width, img_height, draw, image_type='tile'):
    """
    Calculate optimal font size based on text length and image dimensions.
    Returns font and wrapped lines.
    """
    text_length = len(text)
    
    # Determine base font size based on text length
    # Shorter text = bigger font, longer text = smaller font
    if image_type == 'banner':
        # Banner is wider, can use larger fonts
        if text_length <= 10:
            start_size = 180
        elif text_length <= 20:
            start_size = 140
        elif text_length <= 30:
            start_size = 110
        elif text_length <= 50:
            start_size = 90
        else:
            start_size = 70
        min_size = 50
        max_width_ratio = 0.85
        max_height_ratio = 0.50
    else:
        # Tile is square, adjust accordingly
        if text_length <= 10:
            start_size = 120
        elif text_length <= 20:
            start_size = 100
        elif text_length <= 30:
            start_size = 80
        elif text_length <= 50:
            start_size = 65
        else:
            start_size = 55
        min_size = 40
        max_width_ratio = 0.80
        max_height_ratio = 0.45
    
    max_width = img_width * max_width_ratio
    max_height = img_height * max_height_ratio
    
    print(f"DEBUG calculate_optimal_font_size: text_length={text_length}, start_size={start_size}")
    
    # Try decreasing font sizes until text fits
    for size in range(start_size, min_size - 1, -5):
        font = get_font(size)
        lines = wrap_text(text, font, max_width, draw)
        
        # Calculate total height
        total_height = 0
        for line in lines:
            bbox = draw.textbbox((0, 0), line, font=font)
            line_height = bbox[3] - bbox[1]
            total_height += line_height + 15  # 15px line spacing
        
        if total_height <= max_height:
            print(f"DEBUG calculate_optimal_font_size: Selected size={size}, lines={len(lines)}")
            return font, lines
    
    # Return minimum size if nothing fits
    font = get_font(min_size)
    lines = wrap_text(text, font, max_width, draw)
    print(f"DEBUG calculate_optimal_font_size: Using min_size={min_size}")
    return font, lines


def generate_event_image(event_name, image_type='tile'):
    """
    Generate an event image with the event name written on it and upload to S3.
    
    Args:
        event_name: Name of the event to write on the image
        image_type: 'tile' for square image, 'banner' for wide banner
    
    Returns:
        str: Full S3 URL of the generated image
    """
    print(f"DEBUG generate_event_image: Called with event_name='{event_name}', image_type='{image_type}'")
    
    # Determine template path
    templates_dir = os.path.join(settings.MEDIA_ROOT, 'templates')
    print(f"DEBUG generate_event_image: MEDIA_ROOT = {settings.MEDIA_ROOT}")
    
    if image_type == 'tile':
        template_path = os.path.join(templates_dir, 'Tileimage.jpeg')
    else:
        template_path = os.path.join(templates_dir, 'BannerImage.jpeg')
    
    print(f"DEBUG generate_event_image: template_path = {template_path}")
    print(f"DEBUG generate_event_image: template exists = {os.path.exists(template_path)}")
    
    # Check if template exists
    if not os.path.exists(template_path):
        raise FileNotFoundError(f"Template image not found: {template_path}")
    
    # Open the template image
    img = Image.open(template_path).convert('RGB')
    draw = ImageDraw.Draw(img)
    
    # Get image dimensions
    img_width, img_height = img.size
    print(f"DEBUG generate_event_image: Image size = {img_width}x{img_height}")
    
    # Calculate optimal font size and wrap text
    font, lines = calculate_optimal_font_size(
        event_name, 
        img_width, 
        img_height, 
        draw,
        image_type
    )
    
    # Calculate total text block height
    line_heights = []
    total_height = 0
    for line in lines:
        bbox = draw.textbbox((0, 0), line, font=font)
        line_height = bbox[3] - bbox[1]
        line_heights.append(line_height)
        total_height += line_height + 15  # 15px spacing between lines
    
    total_height -= 15  # Remove last spacing
    
    # Starting Y position (centered vertically)
    y = (img_height - total_height) / 2
    
    print(f"DEBUG generate_event_image: Drawing {len(lines)} lines, total_height={total_height}")
    
    # Draw each line centered horizontally with shadow for better visibility
    for i, line in enumerate(lines):
        bbox = draw.textbbox((0, 0), line, font=font)
        text_width = bbox[2] - bbox[0]
        x = (img_width - text_width) / 2
        
        print(f"DEBUG generate_event_image: Line {i+1}: '{line}' at ({x}, {y})")
        
        # Draw shadow (dark outline for better visibility)
        shadow_offset = 3
        draw.text((x - shadow_offset, y - shadow_offset), line, font=font, fill='black')
        draw.text((x + shadow_offset, y - shadow_offset), line, font=font, fill='black')
        draw.text((x - shadow_offset, y + shadow_offset), line, font=font, fill='black')
        draw.text((x + shadow_offset, y + shadow_offset), line, font=font, fill='black')
        
        # Draw main white text
        draw.text((x, y), line, font=font, fill='white')
        
        y += line_heights[i] + 15
    
    # Generate unique filename
    timestamp = timezone.now().strftime("%y%m%d%H%M%S%f")
    filename = f"event_{image_type}_{timestamp}.jpeg"
    
    # Save to temporary file first
    with tempfile.NamedTemporaryFile(delete=False, suffix=".jpeg") as tmp:
        img.save(tmp.name, 'JPEG', quality=95)
        temp_path = tmp.name
    
    print(f"DEBUG generate_event_image: Saved to temp file {temp_path}")
    
    try:
        # Upload to S3
        s3_url = upload_file_to_s3(temp_path, filename, folder="campuslife/APTS/creative")
        print(f"DEBUG generate_event_image: Uploaded to S3: {s3_url}")
        
        # Clean up temp file
        os.unlink(temp_path)
        
        return s3_url
        
    except Exception as e:
        print(f"DEBUG generate_event_image: S3 upload failed: {e}")
        # Fallback to local storage
        output_dir = os.path.join(settings.MEDIA_ROOT, 'campuslife', 'APTS', 'creative')
        os.makedirs(output_dir, exist_ok=True)
        output_path = os.path.join(output_dir, filename)
        
        # Move temp file to local storage
        import shutil
        shutil.move(temp_path, output_path)
        
        print(f"DEBUG generate_event_image: Saved locally to {output_path}")
        return settings.BASE_URL + settings.MEDIA_URL + "campuslife/APTS/creative/" + filename


def generate_tile_image(event_name):
    """Generate a tile/card image with event name and return S3 URL."""
    print(f"DEBUG generate_tile_image: Called with event_name='{event_name}'")
    try:
        result = generate_event_image(event_name, 'tile')
        print(f"DEBUG generate_tile_image: Success, S3 URL = {result}")
        return result
    except Exception as e:
        print(f"DEBUG generate_tile_image: ERROR - {str(e)}")
        print(traceback.format_exc())
        raise


def generate_banner_image(event_name):
    """Generate a banner image with event name and return S3 URL."""
    print(f"DEBUG generate_banner_image: Called with event_name='{event_name}'")
    try:
        result = generate_event_image(event_name, 'banner')
        print(f"DEBUG generate_banner_image: Success, S3 URL = {result}")
        return result
    except Exception as e:
        print(f"DEBUG generate_banner_image: ERROR - {str(e)}")
        print(traceback.format_exc())
        raise