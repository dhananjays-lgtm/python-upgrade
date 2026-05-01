import os
import tempfile
from urllib.parse import urlparse
from rest_framework.views import APIView
from PIL import Image, ImageDraw, ImageFont
from rest_framework.response import Response
from django.core.paginator import Paginator
from django.conf import settings
from django.shortcuts import get_object_or_404
from django.db.models import Q
from django.db import transaction
import pandas as pd
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.exceptions import ValidationError
from rest_framework import permissions
import boto3
from botocore.exceptions import ClientError
from .serializers import CollegeCertificateSerializer, CollegeSerializer
from configure.serializers import GeneralConfigureSerializer
from .models import College, CollegeCertificate
from configure.models import S3bucketConfigure, GeneralConfigure
from rest_framework_simplejwt.authentication import JWTAuthentication
from rest_framework.permissions import IsAuthenticated
from accounts.utils.audit_logs import create_audit_log


def get_s3_client_from_db():
    s3_config = (
        S3bucketConfigure.objects
        .filter(is_active=True,whichapp='campuslife')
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

    return s3, s3_config


def extract_s3_key(value):
    """
    Converts full S3 URL to key if needed
    """
    if not value:
        return None

    if value.startswith("http"):
        return urlparse(value).path.lstrip("/")

    return value

def remove_white_bg(img):
    datas = img.getdata()
    new_data = []
    for item in datas:
        # Remove near-white pixels
        if item[0] > 240 and item[1] > 240 and item[2] > 240:
            new_data.append((255, 255, 255, 0))
        else:
            new_data.append(item)
    img.putdata(new_data)
    return img

class GenerateCollegeCertificateAPIView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):

        # ------------------ VALIDATION ------------------
        college_id = request.data.get("college_id")
        if not college_id:
            raise ValidationError("college_id is required")

        college = get_object_or_404(College, id=college_id)

        is_active = request.data.get("is_active", True)
        if isinstance(is_active, str):
            is_active = is_active.lower() == "true"

        # ------------------ S3 ------------------
        s3, s3_config = get_s3_client_from_db()
        bucket = s3_config.s3_bucket_name

        # ------------------ CERT RECORD ------------------
        cert_obj, _ = CollegeCertificate.objects.get_or_create(
            id_college=college
        )

        principal_name = request.data.get("principal_name", "")
        coordinator_name = request.data.get("coordinator_name", "")

        # ------------------ UPLOAD FILES ------------------
        upload_map = {
            "logo": "logo",
            "principal_signature": "principal_signature",
            "coordinator_signature": "coordinator_signature",
        }

        for req_key, model_field in upload_map.items():
            file_obj = request.FILES.get(req_key)
            if file_obj:
                s3_key = f"collegecertificate/{college.id}/{file_obj.name}"

                s3.upload_fileobj(
                    file_obj,
                    bucket,
                    s3_key,
                    ExtraArgs={"ContentType": file_obj.content_type},
                )

                if model_field == "logo":
                    college.logo = s3_key
                else:
                    setattr(cert_obj, model_field, s3_key)

        college.save()
        cert_obj.is_active = 1
        cert_obj.save()

        # ------------------ TEMPLATE (FROM S3) ------------------
        config = GeneralConfigure.objects.order_by("-id").first()

        if not config or not config.certificate:
            raise ValidationError("Certificate template not configured")

        template_key = config.certificate  # S3 KEY

        with tempfile.NamedTemporaryFile(delete=False, suffix=".png") as tmp:
            s3.download_fileobj(bucket, template_key, tmp)
            template_path = tmp.name

        # ✅ OPEN ONLY ONCE
        image = Image.open(template_path).convert("RGBA")
        draw = ImageDraw.Draw(image)
        img_width, img_height = image.size

        # ------------------ FONT ------------------
        font_path = os.path.join(settings.BASE_DIR, "static/fonts/arial.ttf")
        font = ImageFont.truetype(font_path, 48)

        # ------------------ COLLEGE NAME ------------------
        text = college.college_name
        text_width = draw.textbbox((0, 0), text, font=font)[2]

        draw.text(
            ((img_width - text_width) / 2, 300),
            text,
            fill="black",
            font=font,
        )

        # ------------------ LOGO ------------------
        if college.logo:
            logo_key = extract_s3_key(college.logo)

            with tempfile.NamedTemporaryFile(delete=False) as tmp:
                s3.download_fileobj(bucket, logo_key, tmp)
                logo_path = tmp.name

            logo = Image.open(logo_path).convert("RGBA").resize((160, 160))
            logo = remove_white_bg(logo)
            image.paste(logo, (650, img_height - 250), logo)
            os.unlink(logo_path)

        # ------------------ PRINCIPAL SIGN ------------------
        if cert_obj.principal_signature:
            sign_key = extract_s3_key(cert_obj.principal_signature)

            with tempfile.NamedTemporaryFile(delete=False) as tmp:
                s3.download_fileobj(bucket, sign_key, tmp)
                sign_path = tmp.name

            sign = Image.open(sign_path).convert("RGBA").resize((220, 90))
            sign = remove_white_bg(sign)
            image.paste(sign, (250, img_height - 300), sign)
            os.unlink(sign_path)

        # ------------------ COORDINATOR SIGN ------------------
        if cert_obj.coordinator_signature:
            sign_key = extract_s3_key(cert_obj.coordinator_signature)

            with tempfile.NamedTemporaryFile(delete=False) as tmp:
                s3.download_fileobj(bucket, sign_key, tmp)
                sign_path = tmp.name

            sign = Image.open(sign_path).convert("RGBA").resize((220, 90))
            sign = remove_white_bg(sign)
            image.paste(sign, (img_width - 450, img_height - 300), sign)
            os.unlink(sign_path)

            name_font = ImageFont.truetype(font_path, 26)

            # Principal name
            if principal_name:
                draw.text(
                    (250, img_height - 200),
                    principal_name,
                    fill="black",
                    font=name_font
                )

            # Coordinator name
            if coordinator_name:
                draw.text(
                    (img_width - 450, img_height -200),
                    coordinator_name,
                    fill="black",
                    font=name_font
    )


        # ------------------ SAVE FINAL CERT ------------------
        with tempfile.NamedTemporaryFile(suffix=".png", delete=False) as tmp:
            image.save(tmp.name, "PNG")
            final_path = tmp.name

        final_key = f"campuslife/APTS/collegecertificate/{college.id}/certificate_{college.id}.png"

        s3.upload_file(
            final_path,
            bucket,
            final_key,
            ExtraArgs={"ContentType": "image/png"},
        )
        os.unlink(final_path)

        cert_obj.certificate = final_key
        cert_obj.save()

        # ------------------ PRESIGNED URL ------------------
        presigned_url = s3.generate_presigned_url(
            "get_object",
            Params={"Bucket": bucket, "Key": final_key},
            ExpiresIn=3600,
        )
        create_audit_log(
            admin_user=request.user,
            action="COLLEGE_CERTIFICATE_GENERATE",
            details=f"Certificate generated for college: {college.college_name} ({college.id})",
            whichapp="apts"
        )

        return Response({
            "status": "success",
            "certificate_path": final_key,
            "certificate_url": presigned_url,
        })



class CollegeCertificateDataTableAPIView(APIView):
    """
    Returns paginated CollegeCertificate data with search and filter support.
    """
    authentication_classes = [JWTAuthentication]
    permission_classes = [IsAuthenticated]

    def post(self, request):
        # ------------------ INPUT ------------------
        search = request.data.get('search', '').strip()
        page = int(request.data.get('page', 1))
        length = int(request.data.get('length', 10))
        id_college = request.data.get('filter_college', '').strip()
        from_date = request.data.get('from_date', '').strip()
        to_date = request.data.get('to_date', '').strip()

        # ------------------ BASE QUERY ------------------
        qs = CollegeCertificate.objects.filter(is_active=True, is_deleted=False).order_by('-id')

        # ------------------ SEARCH ------------------
        if search:
            qs = qs.filter(
                Q(id_college__college_name__icontains=search)
            )

        # ------------------ FILTER BY COLLEGE ------------------
        if id_college:
            qs = qs.filter(id_college_id=id_college)

        # ------------------ FILTER BY DATE RANGE ------------------
        if from_date:
            qs = qs.filter(created_at__date__gte=from_date)
        if to_date:
            qs = qs.filter(created_at__date__lte=to_date)

        # ------------------ PAGINATION ------------------
        paginator = Paginator(qs, length)
        page_obj = paginator.get_page(page)

        # ------------------ SERIALIZER ------------------
        serializer = CollegeSerializer(page_obj, many=True)

        return Response({
            'status': 'success',
            'page': page,
            'total_records': paginator.count,
            'total_pages': paginator.num_pages,
            'data': serializer.data
        })
    

class GetCollegeCertificateAPIView(APIView):
    authentication_classes = [JWTAuthentication] 
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request):
        id_college = request.data.get('college_id', '').strip()
        if not id_college:
            return Response({'status': 'error', 'message': 'college_id is required'}, status=400)

        s3, s3_config = get_s3_client_from_db()
        bucket = s3_config.s3_bucket_name

        # ---------- College-specific certificate ----------
        college_cert = CollegeCertificate.objects.filter(
            id_college=id_college, is_active=True, is_deleted=False
        ).order_by('-id').first()

        if college_cert and college_cert.certificate:
            key = extract_s3_key(college_cert.certificate)
            try:
                presigned_url = s3.generate_presigned_url(
                    "get_object",
                    Params={"Bucket": bucket, "Key": key},
                    ExpiresIn=3600,
                )
            except ClientError:
                presigned_url = None

            serializer = CollegeCertificateSerializer(college_cert)
            data = serializer.data
            data['certificate_url'] = presigned_url
            return Response({'status': 'success', 'certificate': data})

        # ---------- Fallback to general certificate ----------
        general_config = GeneralConfigure.objects.order_by('-id').first()
        if not general_config or not general_config.certificate:
            return Response({'status': 'error', 'message': 'No certificate found for the given college ID.'}, status=404)

        key = extract_s3_key(general_config.certificate)
        try:
            presigned_url = s3.generate_presigned_url(
                "get_object",
                Params={"Bucket": bucket, "Key": key},
                ExpiresIn=3600,
            )
        except ClientError:
            presigned_url = None

        serializer = GeneralConfigureSerializer(general_config)
        data = serializer.data
        data['certificate_url'] = presigned_url

        return Response({'status': 'success', 'certificate': data})
