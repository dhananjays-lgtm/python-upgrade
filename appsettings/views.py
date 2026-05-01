from tabnanny import check
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status, permissions
from rest_framework_simplejwt.authentication import JWTAuthentication
from math import ceil
from configure.models import S3bucketConfigure, GeneralConfigure
from rest_framework.exceptions import ValidationError
from accounts.models import Challenges150, Departments, One50Activites, Registrations, TileAccess
from accounts.serializers import Challenges150Serializer,DepartmentsSerializer, One50ActivitiesSerializer
from django.utils import timezone
import uuid
import boto3
from django.core.files.storage import default_storage
from django.core.files.base import ContentFile
import os
from django.db import connection
from django.db.models import Q
from django.db import connection
import pandas as pd
from django.http import JsonResponse
from django.db.models import Q
import json
import os
from django.conf import settings
from datetime import datetime

class getLeaguemainlistAPIView(APIView):
    authentication_classes = [JWTAuthentication]
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request):
        page = int(request.data.get("page", 1))
        length = int(request.data.get("length", 10))
        whichapp = request.data.get("whichapp")
        search_filter = request.data.get("search_filter")
        status_filter = request.data.get("is_active")  # 1 or 0
        challengeid = request.data.get("challengeid")
        filters = {}

      
        if search_filter:
            filters["ridename__icontains"] = search_filter

        if whichapp:
            filters["whichapp"] = whichapp

        if challengeid:
            filters["masterleague"] = challengeid


        if status_filter is not None:
            filters["status"] = int(status_filter)
  
        filters["activitycategory"] = 'multiple'
        # if challengeid == None:
        #     filters["masterleague__in"] = [
        #         "CAMPUSLIFESTATIONSMASTER",
        #         "CAMPUSLIFEMASTER2024",
        #         "CAMPUSLIFESTATIONSMASTER2024",
        #     ]


        
        queryset = Challenges150.objects.filter(**filters).order_by("-date")

        total_records = queryset.count()

        start = (page - 1) * length
        end = start + length

        serializer = Challenges150Serializer(
            queryset[start:end], many=True
        )
        ridername = ""
        if challengeid:
            leaguelist= Challenges150.objects.filter(challengeid=challengeid).first()
            ridername = leaguelist.ridename if leaguelist else "N/A"
        return Response({
            "status": "success",
            "page": page,
            "length": length,
            "total_records": total_records,
            "total_pages": ceil(total_records / length),
            "data": serializer.data,
            "ridename": ridername
        })


class getLeagueDepartmentlistAPIView(APIView):
    authentication_classes = [JWTAuthentication]
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request):
        page = int(request.data.get("page", 1))
        length = int(request.data.get("length", 10))
        departmentid = request.data.get("departmentid")  # 👈 from React    
        eventID = request.data.get("eventID")  # 👈 from React
        search_filter = request.data.get("search_filter")
        status_filter = request.data.get("is_active")  # 1 / 2 / None

        filters = {}

        # 🔍 Search
        if search_filter:
            filters["name__icontains"] = search_filter


        # 🏢 Department filter
        if departmentid:
            filters["eventid"] = departmentid  # ✅ FIXED

          # 🏢 Event filter
        if departmentid == '' and eventID:
            filters["eventid"] = eventID  # ✅ FIXED
        

        # 🔄 Status filter
        if status_filter is not None:
            filters["status"] = int(status_filter)

        print("Applied Filters:", filters)

        queryset = Departments.objects.filter(**filters).order_by("listorder")

        total_records = queryset.count()

        start = (page - 1) * length
        end = start + length

        serializer = DepartmentsSerializer(queryset[start:end], many=True)

        if departmentid == '' and eventID:
            leaguelist= Challenges150.objects.filter(challengeid=eventID).first()
            ridername = leaguelist.ridename if leaguelist else "N/A"

        else:
            leaguelist= Departments.objects.filter(departmentid=departmentid).first()
            ridername = leaguelist.name if leaguelist else "N/A"

        return Response({
            "status": "success",
            "page": page,
            "length": length,
            "total_records": total_records,
            "total_pages": ceil(total_records / length) if length else 0,
            "data": serializer.data,
            "ridername": ridername
        })
    
     
# =========================
# Update Menu - PUT
# =========================
class updateLeaguemainlistAPIView(APIView):
    authentication_classes = [JWTAuthentication]
    permission_classes = [permissions.IsAuthenticated]

    def put(self, request, pk):
        # pk = challengeid (string)
        try:
            league = Challenges150.objects.get(challengeid=pk)
        except Challenges150.DoesNotExist:
            return Response(
                {"status": "error", "message": "League not found"},
                status=status.HTTP_404_NOT_FOUND
            )

        if not request.data.get("ridename"):
            return Response(
                {"status": "error", "message": "Ride name is required"},
                status=status.HTTP_400_BAD_REQUEST
            )

        # Duplicate check
        if Challenges150.objects.filter(
            ridename__iexact=request.data.get("ridename")
        ).exclude(challengeid=pk).exists():
            return Response(
                {"status": "error", "message": "Ride name already exists"},
                status=status.HTTP_400_BAD_REQUEST
            )

        serializer = Challenges150Serializer(
            league,
            data=request.data,
            partial=True
        )

        if serializer.is_valid():
            serializer.save()
            return Response({
                "status": "success",
                "message": "League updated successfully",
                "data": serializer.data
            })

        return Response(
            {"status": "error", "errors": serializer.errors},
            status=status.HTTP_400_BAD_REQUEST
        )



# ------------------------
# Toggle Active / Deactive Challenges150
# ------------------------
class LeagueToggleActiveAPIView(APIView):
    authentication_classes = [JWTAuthentication]
    permission_classes = [permissions.IsAuthenticated]

    def patch(self, request, id):
        try:
            challenge = Challenges150.objects.get(challengeid=id)

            # Toggle status
            challenge.status = 2 if challenge.status == 1 else 1
            challenge.save()

            return Response(
                {
                    "status": "success",
                    "new_status": challenge.status,
                    "message": f"League status changed to {'Active' if challenge.status == 1 else 'Inactive'}"
                },
                status=status.HTTP_200_OK
            )

        except Challenges150.DoesNotExist:
            return Response(
                {
                    "status": "error",
                    "message": "League not found"
                },
                status=status.HTTP_404_NOT_FOUND
            )
        


# ------------------------
# Toggle Active / Deactive Department
# ------------------------
class DepartmentToggleActiveAPIView(APIView):
    authentication_classes = [JWTAuthentication]
    permission_classes = [permissions.IsAuthenticated]

    def patch(self, request, id):
        try:
            department = Departments.objects.get(id=id)

            # Toggle status
            department.status = 2 if department.status == 1 else 1
            department.save()

            return Response(
                {
                    "status": "success",
                    "new_status": department.status,
                    "message": f"League status changed to {'Active' if department.status == 1 else 'Inactive'}"
                },
                status=status.HTTP_200_OK
            )

        except Departments.DoesNotExist:
            return Response(
                {
                    "status": "error",
                    "message": "Departments not found"
                },
                status=status.HTTP_404_NOT_FOUND
            )
        


class ChallengeCategoryListAPIView(APIView):
    authentication_classes = [JWTAuthentication]
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        categories = (
            Challenges150.objects
            .values_list('category', flat=True)
            .distinct()
            .order_by('category')
        )

        return Response({
            "status": "success",
            "message": "Challenge categories fetched successfully",
            "data": list(categories)
        }, status=status.HTTP_200_OK)
    

class getLeagueMasterList(APIView):
    authentication_classes = [JWTAuthentication]
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        categories = (
            Challenges150.objects
            .values_list('masterleague', flat=True)
            .distinct()
            .order_by('masterleague')
        )

        return Response({
            "status": "success",
            "message": "Challenge categories fetched successfully",
            "data": list(categories)
        }, status=status.HTTP_200_OK)
    
class CreateLeagueTileAPIView(APIView):
    authentication_classes = [JWTAuthentication]
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request):
        now = timezone.now()

        ridename = request.data.get("ridename", "").strip()

        if not ridename:
            return Response(
                {"status": "error", "message": "Ride name is required"},
                status=status.HTTP_400_BAD_REQUEST
            )

        # ✅ Check duplicate ride name
        if Challenges150.objects.filter(ridename__iexact=ridename).exists():
            return Response(
                {"status": "error", "message": "Ride name already exists"},
                status=status.HTTP_400_BAD_REQUEST
            )

        # ✅ Create short code from ridename
        short_code = "".join(word[0] for word in ridename.split()).upper()

        # ✅ Current time (H:i:s)
        time_str = timezone.now().strftime("%Y%m%d%H%M%S")

        # ✅ Final challenge ID
        challenge_id = f"{short_code}CAMPUSMASTER{time_str}"
        masterleague = "CAMPUSLIFESTATIONSMASTER"


        # ✅ Explicit defaults
        default_data = {
            "challengeid": challenge_id,
            "masterleague": masterleague,
            # ---- Amount & finance ----
            "totalamount": "0 K",
            "amountrised": "0 K",
            "amount": "150",

            # ---- Flags & toggles ----
            "filter": "1",
            "popup": "no",
            "teamsize": "0",
            "subtile": 0,
            "juryenable": 0,
            "whichapp": "campuslife",
            "searchable": 1,
            "enableexitleague": 1,
            "privatemode": 1,
            "title": 0,

            # ---- Timeline ----
            "date": now,
            "starteddate": now.strftime("%Y-%m-%d"),
            "enddate": now.strftime("%Y-%m-%d"),

            # ---- Status ----
            "status": 1,
            "fotolityontimeline": 1,
            "videofeedontimeline": 1,

            # ---- System ----
            "assignchalleges": 0,
            "finished": 0,
        }

        # ✅ Merge frontend + defaults
        payload = {**request.data, **default_data}

        serializer = Challenges150Serializer(data=payload)

        if serializer.is_valid():
            serializer.save()
            return Response({
                "status": "success",
                "message": "League tile created successfully"
            }, status=status.HTTP_201_CREATED)

        return Response({
            "status": "error",
            "errors": serializer.errors
        }, status=status.HTTP_400_BAD_REQUEST)
    


class CreateSubLeagueTileAPIView(APIView):
    authentication_classes = [JWTAuthentication]
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request):
        now = timezone.now()

        ridename = request.data.get("ridename", "").strip()
        eventID = request.data.get("eventID", "").strip()
        category = request.data.get("category", "").strip()
        masterleague = request.data.get("masterleague", "").strip()

        categorytype = request.data.get("categorytype", "")
        activitycategory = request.data.get("activitycategory", "")
        sporttype = request.data.get("sporttype", "")
        tabsorder = int(request.data.get("tabsorder", 0) or 0)
        tileorder = int(request.data.get("tileorder", 0) or 0)

        challengeinfo = request.data.get("challengeinfo", None)
        rewards = request.data.get("rewards", "")
        eventtype = request.data.get("eventtype", "")
        ridelogo = request.data.get("ridelogo", "")
        ridebanner = request.data.get("ridebanner", "")

        
        # if not ridename:
        #     return Response({"status": "error", "message": "Ride name is required"},
        #                     status=status.HTTP_400_BAD_REQUEST)

        if not masterleague:
            return Response({"status": "error", "message": "masterleague is required"},
                            status=status.HTTP_400_BAD_REQUEST)

        parent_league = Challenges150.objects.filter(challengeid=masterleague).first()
        if not parent_league:
            return Response({"status": "error", "message": "Invalid masterleague"},
                            status=status.HTTP_400_BAD_REQUEST)
        
   

       

        # ===============================
        # CASE 1: Sub League under Master
        # ===============================
        if parent_league.category == "masterleague":

            # if Challenges150.objects.filter(ridename__iexact=ridename).exists():
            #     return Response(
            #         {"status": "error", "message": "Ride name already exists"},
            #         status=status.HTTP_400_BAD_REQUEST
            #     )

            short_code = "".join(w[0] for w in ridename.split()).upper()
            time_str = now.strftime("%Y%m%d_%H%M%S")
            challenge_id = f"{short_code}LEAGUE{time_str}"

            payload = {
                "ridename": ridename,
                "category": category,
                "challengeid": challenge_id,
                "masterleague": masterleague,
                "categorytype": categorytype,
                "activitycategory": activitycategory,
                "sporttype": sporttype,
                "tabsorder": tabsorder,
                "tileorder": tileorder,
                "ridelogo": ridelogo,
                "ridebanner": ridebanner,
                "challengeinfo": challengeinfo,
                "rewards": rewards,
                "eventtype": eventtype,

                # defaults
                "totalamount": "0 K",
                "amountrised": "0 K",
                "amount": "150",
                "filter": "1",
                "popup": "no",
                "teamsize": "0",
                "subtile": 0,
                "juryenable": 0,
                "whichapp": "campuslife",
                "searchable": 1,
                "enableexitleague": 1,
                "privatemode": 1,
                "title": 0,
                "date": now,
                "starteddate": now.strftime("%Y-%m-%d"),
                "enddate": now.strftime("%Y-%m-%d"),
                "status": 1,
                "fotolityontimeline": 1,
                "videofeedontimeline": 1,
                "assignchalleges": 0,
                "finished": 0,
            }

            serializer = Challenges150Serializer(data=payload)
            if serializer.is_valid():
                serializer.save()
                return Response({"status": "success", "message": "Sub League created"},
                                status=status.HTTP_201_CREATED)

            return Response({"status": "error", "errors": serializer.errors},
                            status=status.HTTP_400_BAD_REQUEST)

        # ===============================
        # CASE 2: Department under League
        # ===============================
        else:
            if Departments.objects.filter(name__iexact=ridename).exists():
                return Response(
                    {"status": "error", "message": "Department name already exists"},
                    status=status.HTTP_400_BAD_REQUEST
                )

            short_code = "".join(w[0] for w in ridename.split()).upper()
            time_str = now.strftime("%Y%m%d_%H%M%S")
            departmentid = f"{short_code}SUBTILE{time_str}"

            payload = {
                "eventid": masterleague,
                "departmentid": departmentid,
                "name": ridename,
                "category": category,
                "weburl": challengeinfo,
                "imageurl": ridelogo,
                "statedate": now.strftime("%Y-%m-%d"),
                "enddate": now.strftime("%Y-%m-%d"),
                "listorder": tileorder,
                "enabledtime": now,   # ✅ FIX
                "disabledtime": now,   # ✅ FIX
                "status": 1,
                "dateFilter": 1,
                "visibilityType": 0,
            }

            serializer = DepartmentsSerializer(data=payload)
            if serializer.is_valid():
                serializer.save()
                return Response({"status": "success", "message": "Department created"},
                                status=status.HTTP_201_CREATED)

            return Response({"status": "error", "errors": serializer.errors},
                            status=status.HTTP_400_BAD_REQUEST)


def upload_file(file, upload_type, upload_dir):
    INSTANCE_BASE_URL = "https://cykul.in"
    INSTANCE_BASE_PATH = "/var/www/html"

    filename = f"{timezone.now().strftime('%Y%m%d%H%M%S')}_{file.name}"
    relative_path = f"{upload_dir}/{filename}"

    # ---------------- INSTANCE ----------------
    if upload_type == 1:
        full_path = os.path.join(INSTANCE_BASE_PATH, relative_path)
        os.makedirs(os.path.dirname(full_path), exist_ok=True)

        with open(full_path, "wb+") as destination:
            for chunk in file.chunks():
                destination.write(chunk)

        return f"{INSTANCE_BASE_URL}/{relative_path}"

    # ---------------- S3 ----------------
    s3, s3_config = get_s3_client_from_db()
    bucket = s3_config.s3_bucket_name

    s3.upload_fileobj(
        file,
        bucket,
        relative_path,
        ExtraArgs={"ContentType": file.content_type}
    )

    return f"https://{bucket}.s3.amazonaws.com/{relative_path}"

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

def generate_read_url(s3, bucket, key, expiry=3600):
    return s3.generate_presigned_url(
        ClientMethod="get_object",
        Params={
            "Bucket": bucket,
            "Key": key
        },
        ExpiresIn=expiry  # seconds (3600 = 1 hour)
    )

class UploadLeagueLogoAPIView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request):
        file = request.FILES.get("image")
        upload_type = int(request.data.get("upload_type", 2))  # 1-instance, 2-s3

        if not file:
            return Response(
                {"status": "error", "message": "Image is required"},
                status=400
            )

        UPLOAD_DIR = "dashboard/leagueAutomation/departments"
        # INSTANCE_BASE_URL = "https://cykul.in"
        # INSTANCE_BASE_PATH = "/var/www/html"
        filename = f"{timezone.now().strftime('%Y%m%d%H%M%S')}{file.name}"
        relative_path = f"{UPLOAD_DIR}/{filename}"

        # # ---------------- INSTANCE UPLOAD ----------------
        # if upload_type == 1:
        #     full_path = os.path.join(INSTANCE_BASE_PATH, relative_path)
        #     os.makedirs(os.path.dirname(full_path), exist_ok=True)

        #     with open(full_path, "wb+") as destination:
        #         for chunk in file.chunks():
        #             destination.write(chunk)

        #     logo_url = f"{INSTANCE_BASE_URL}/{relative_path}"

        #     return Response({
        #         "status": "success",
        #         "logo_url": logo_url,
        #         "read_logo_url": logo_url
        #     })

        # ---------------- S3 UPLOAD ----------------
        s3, s3_config = get_s3_client_from_db()
        bucket = s3_config.s3_bucket_name

        s3.upload_fileobj(
            file,
            bucket,
            relative_path,
            ExtraArgs={"ContentType": file.content_type}
        )

        logo_url = f"https://{bucket}.s3.amazonaws.com/{relative_path}"
        read_logo_url = generate_read_url(s3, bucket, relative_path)

        return Response({
            "status": "success",
            "logo_url": logo_url,
            "read_logo_url": read_logo_url
        })
class UploadLeagueBannerAPIView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request):
        files = request.FILES.getlist("images")
        upload_type = int(request.data.get("upload_type", 2))  # 1-instance, 2-s3

        if not files:
            return Response(
                {"status": "error", "message": "Images are required"},
                status=400
            )

        banner_urls = []
        read_banner_urls = []
        UPLOAD_DIR = "dashboard/leagueAutomation/departments"
        INSTANCE_BASE_URL = "https://cykul.in"
        INSTANCE_BASE_PATH = "/var/www/html"
        for file in files:
            filename = f"{timezone.now().strftime('%Y%m%d%H%M%S')}{file.name}"
            relative_path = f"{UPLOAD_DIR}/{filename}"

            # ---------- INSTANCE ----------
            if upload_type == 1:
                full_path = os.path.join(INSTANCE_BASE_PATH, relative_path)
                os.makedirs(os.path.dirname(full_path), exist_ok=True)

                with open(full_path, "wb+") as destination:
                    for chunk in file.chunks():
                        destination.write(chunk)

                url = f"{INSTANCE_BASE_URL}/{relative_path}"
                banner_urls.append(url)
                read_banner_urls.append(url)

            # ---------- S3 ----------
            else:
                s3, s3_config = get_s3_client_from_db()
                bucket = s3_config.s3_bucket_name

                s3.upload_fileobj(
                    file,
                    bucket,
                    relative_path,
                    ExtraArgs={"ContentType": file.content_type}
                )

                banner_urls.append(f"https://{bucket}.s3.amazonaws.com/{relative_path}")
                read_banner_urls.append(generate_read_url(s3, bucket, relative_path))

        return Response({
            "status": "success",
            "banner_urls": banner_urls,
            "read_banner_urls": read_banner_urls
        })

class RemoveImageAPIView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request):
        image_url = request.data.get("url")

        if not image_url:
            return Response(
                {"status": "error", "message": "image_url is required"},
                status=400
            )
        # UPLOAD_SUB_DIR = "dashboard/leagueAutomation/timelinePOSTS"

        # INSTANCE_BASE_PATH = "/var/www/html"
        # INSTANCE_BASE_URL = "https://cykul.in"    
        # # =====================================================
        # # ✅ INSTANCE IMAGE DELETE
        # # =====================================================
        # if image_url.startswith(INSTANCE_BASE_URL):
        #     # Convert URL → file path
        #     relative_path = image_url.replace(INSTANCE_BASE_URL, "")
        #     file_path = os.path.join(INSTANCE_BASE_PATH, relative_path.lstrip("/"))

        #     if os.path.exists(file_path):
        #         os.remove(file_path)
        #         return Response({
        #             "status": "success",
        #             "storage": "instance",
        #             "message": "Image removed successfully"
        #         })
        #     else:
        #         return Response({
        #             "status": "error",
        #             "message": "File not found on server"
        #         }, status=404)

        # =====================================================
        # ✅ S3 IMAGE DELETE
        # =====================================================
        if "s3.amazonaws.com" in image_url:
            s3, s3_config = get_s3_client_from_db()
            bucket = s3_config.s3_bucket_name

            key = image_url.split(f"{bucket}.s3.amazonaws.com/")[-1]

            s3.delete_object(Bucket=bucket, Key=key)

            return Response({
                "status": "success",
                "storage": "s3",
                "message": "Image removed successfully"
            })

        # =====================================================
        # ❌ INVALID URL
        # =====================================================
        return Response({
            "status": "error",
            "message": "Invalid image URL"
        }, status=400)

# ------------------------
# 6. Delete College
# ------------------------
class LeagueDeleteAPIView(APIView):
    authentication_classes = [JWTAuthentication]
    permission_classes = [permissions.IsAuthenticated]

    def delete(self, request, challengeid, category):
        if category == 'masterleague':
            try:
                league = Challenges150.objects.get(challengeid=challengeid)
                league.status = 0   # soft delete
                league.save()

                return Response({
                    'status': 'success',
                    'message': 'League deleted successfully'
                })
            except Challenges150.DoesNotExist:
                return Response({
                    'status': 'error',
                    'message': 'League not found'
                }, status=404)
        else:
            try:
                department = Departments.objects.get(departmentid=challengeid)
                department.status = 0   # soft delete
                department.save()

                return Response({
                    'status': 'success',
                    'message': 'Department Tile deleted successfully'
                })
            except Departments.DoesNotExist:
                return Response({
                    'status': 'error',
                    'message': 'Department Tile not found'
                }, status=404)
            

class LeagueMainMoveListAPIView(APIView):
    """
    Returns paginated list of leagues or departments based on category.
    """
    authentication_classes = [JWTAuthentication]
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request):
        page = int(request.data.get("page", 1))
        length = int(request.data.get("length", 100))
        is_active = int(request.data.get("is_active", 1))
        challengeid = request.data.get("challengeid")
        category = request.data.get("category", "")

        start_index = (page - 1) * length
        end_index = start_index + length

        response_data = []

        qs = Challenges150.objects.filter(status=is_active)
        if challengeid:
            qs = qs.filter(challengeid=challengeid)

        total = qs.count()
        leagues = qs[start_index:end_index]

        for l in leagues:
            response_data.append({
                "challengeid": l.challengeid,
                "ridename": l.ridename,
                "ridelogo": l.ridelogo,
                "category": l.category,
                "eventID": l.masterleague,
                "starteddate": l.starteddate,
                "enddate": l.enddate,
            })

      
        return Response({
            "status": "success",
            "page": page,
            "length": length,
            "total": total,
            "category": category,
            "data": response_data
        })


class LeagueSubMoveListAPIView(APIView):
    """
    Returns paginated list of leagues or departments based on category.
    """
    authentication_classes = [JWTAuthentication]
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request):
        page = int(request.data.get("page", 1))
        length = int(request.data.get("length", 100))
        is_active = int(request.data.get("is_active", 1))
        challengeid = request.data.get("challengeid")
        category = request.data.get("category", "")

        start_index = (page - 1) * length
        end_index = start_index + length

        response_data = []

        # ------------------- Master League -------------------
        if category.lower() == "masterleague":
            qs = Challenges150.objects.filter(status=is_active)
            if challengeid:
                qs = qs.filter(masterleague=challengeid)

            total = qs.count()
            leagues = qs[start_index:end_index]

            for l in leagues:
                response_data.append({
                    "challengeid": l.challengeid,
                    "ridename": l.ridename,
                    "ridelogo": l.ridelogo,
                    "category": l.category,
                    "eventID": l.masterleague,
                    "starteddate": l.starteddate,
                    "enddate": l.enddate,
                })

        # ------------------- Departments -------------------
        else:
            qs = Departments.objects.filter(status=is_active)
            if challengeid:
                qs = qs.filter(eventid=challengeid)

            total = qs.count()
            departments = qs[start_index:end_index]

            for d in departments:
                response_data.append({
                    "challengeid": d.departmentid,
                    "ridename": d.name,
                    "ridelogo": d.imageurl,
                    "category": d.category,
                    "eventID": d.eventid,
                    "starteddate": d.statedate,
                    "enddate": d.enddate,
                })

        return Response({
            "status": "success",
            "page": page,
            "length": length,
            "total": total,
            "category": category,
            "data": response_data
        })


class CreateTimelineAPIView(APIView):
    authentication_classes = [JWTAuthentication]
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request):
        try:
            # -----------------------------
            # Required Fields
            # -----------------------------
            challenge_id = request.data.get("challengeid")
            activity_mode = request.data.get("activitymode")
            activity_name = request.data.get("activityname", "")
            description = request.data.get("description", "")
            web_url = request.data.get("weburl", "")
            activity_date = request.data.get("activitydate")
            application = request.data.get("application")
            started_date = request.data.get("starteddate")   # ✅ FROM FORM
            end_date = request.data.get("enddate")           # ✅ FROM FORM

            activityimage = request.data.get("activityimage_url")

            if not challenge_id :
                return Response(
                    {"status": "error", "message": "Required fields missing"},
                    status=status.HTTP_400_BAD_REQUEST
                )

            # -----------------------------
            # Validate challenge
            # -----------------------------
            challenge = Challenges150.objects.filter(
                challengeid=challenge_id,
                status=1
            ).first()

            if not challenge:
                return Response(
                    {"status": "error", "message": "Invalid event / league"},
                    status=status.HTTP_400_BAD_REQUEST
                )

 
            # -----------------------------
            # Auto Activity ID
            # -----------------------------
            last_activity = One50Activites.objects.order_by("-activityid").first()
            next_activity_id = (last_activity.activityid + 1) if last_activity else 1

            # -----------------------------
            # Defaults (same as PHP logic)
            # -----------------------------

       
            RIDER_ID_MAP = {
                    "youthforseva": 1307471,
                    "campuslife": 1474692,
                    "ontropi": 1311668,
                    "carelon": 1318191,
                    "swagraam": 1327395
                }

            rider_id = RIDER_ID_MAP.get(application, 1307471)

            # -----------------------------
            # Create Timeline Activity
            # -----------------------------
            One50Activites.objects.create(
            challengeid=challenge_id,
            rider_id=rider_id,
            oppriderid=0,          # ✅ REQUIRED FIX
            activityid=next_activity_id,
            timelinecardtype=activity_mode,
            activitymode=activity_mode,
            activityname=activity_name,
            description=description,
            activityimage=activityimage,
            accesstype=challenge_id,
            visibilitytype=challenge_id,
            matchresult=application,
            weburl=web_url if hasattr(One50Activites, "weburl") else "",
            status=1,
            teamid=0,
            aiflag=0,
            mavgspeed=0,
            cadence=0,
            matchid=0,
            deviceriderid=0,
            avgcadence=0,
            claimed=0,
            starteddate=started_date,
            enddate=end_date,
            activitydate=activity_date,
            actualdate=timezone.now(),
        )


            return Response(
                {
                    "status": "success",
                    "message": "Timeline card created successfully"
                },
                status=status.HTTP_201_CREATED
            )

        except Exception as e:
            return Response(
                {"status": "error", "message": str(e)},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )


class UpdateTimelineAPIView(APIView):
    authentication_classes = [JWTAuthentication]
    permission_classes = [permissions.IsAuthenticated]


    def put(self, request, pk):
        try:
            timeline = One50Activites.objects.get(pk=pk)
        except One50Activites.DoesNotExist:
            return Response({"error": "Timeline not found"}, status=404)

        timeline.activityname = request.data.get("activityname", timeline.activityname)
        timeline.activitymode = request.data.get("activitymode", timeline.activitymode)
        timeline.weburl = request.data.get("weburl", timeline.weburl)
        timeline.status = 1

        timeline.accesstype = request.data.get("accesstype", timeline.accesstype)
        timeline.visibilitytype = request.data.get("challenge_id", timeline.challengeid)
        timeline.matchresult = request.data.get("application", timeline.matchresult)



        if request.data.get("activitydate"):
            timeline.activitydate = request.data.get("activitydate")

        if request.data.get("starteddate"):
            timeline.starteddate = request.data.get("starteddate")

        if request.data.get("enddate"):
            timeline.enddate = request.data.get("enddate")

        timeline.save()

        return Response({
            "status": "success",
            "message": "Timeline updated successfully"
        })

class getTimeLineListAPIView(APIView):
    authentication_classes = [JWTAuthentication]
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request):
        # ✅ Pagination
        page = int(request.data.get("page", 1))
        length = int(request.data.get("length", 10))
        start = (page - 1) * length

        # ✅ Filters
        search = request.data.get("search", "").strip()
        status_filter = request.data.get("status")
        activity_mode = request.data.get("activity_mode")
        from_date = request.data.get("from_date")
        to_date = request.data.get("to_date")
        challenge_id = request.data.get("challenge_id")
        timeline_card_type = request.data.get("timeline_card_type")
        application = request.data.get("application")

        queryset = One50Activites.objects.filter(
            activitymode__in=[
                "advertisement",
                "event",
                "certificate",
                "league",
                "promotion",
                "welcome",
                "youtube",
                "document",
                "winner",
            ],
            activitydate__gte="2021-01-01",
            status__in=[1, 2] 
        )

        # 🔍 SEARCH
        if search:
            queryset = queryset.filter(
                Q(activityname__icontains=search) |
                Q(activitymode__icontains=search) |
                Q(weburl__icontains=search)
            )

        # 📅 DATE FILTER
        if from_date:
            queryset = queryset.filter(activitydate__gte=from_date)
        if to_date:
            queryset = queryset.filter(activitydate__lte=to_date)

        # 🎯 CHALLENGE FILTER
        if challenge_id:
            queryset = queryset.filter(challengeid=challenge_id)

        # ⚙️ ACTIVITY MODE FILTER
        if activity_mode:
            queryset = queryset.filter(activitymode=activity_mode)

        # 🃏 TIMELINE CARD TYPE FILTER
        if timeline_card_type:
            queryset = queryset.filter(timelinecardtype=timeline_card_type)

        # ✅ STATUS FILTER
        if status_filter in ["0", "1"]:
            queryset = queryset.filter(status=int(status_filter))

        total_records = queryset.count()

        # Pagination
        queryset = queryset.order_by("-id")[start:start + length]

        # 🔗 Fetch riderName from Registrations in one query
        rider_ids = [obj.rider_id for obj in queryset]
        registrations_map = {
            r.rider_id: r.displayname
            for r in Registrations.objects.filter(rider_id__in=rider_ids)
        }

        # 🔗 Fetch challengeName from Challenges150 in one query
        challenge_ids = [obj.challengeid for obj in queryset]
        challenges_map = {
            c.challengeid: c.challengeid  # Assuming `challengename` column exists
            for c in Challenges150.objects.filter(challengeid__in=challenge_ids, status=1)
        }

        # Serialize
        serializer = One50ActivitiesSerializer(queryset, many=True)
        data = serializer.data

        # Inject riderName and challengeName directly
        for item in data:
            rider_id = item.get("rider_id")
            challengeid = item.get("challengeid")
            item["riderName"] = registrations_map.get(rider_id)
            item["challengeName"] = challenges_map.get(challengeid)

        return Response({
            "status": "success",
            "page": page,
            "total_records": total_records,
            "data": data,
        })
class ChallengeEentListAPIView(APIView):
    authentication_classes = [JWTAuthentication]
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request):
        application = request.data.get("application")

        qs = Challenges150.objects.filter(
            status=1,
            date__gte="2021-01-01"
        )

        # ✅ optional application filter
        if application and application != "":
            qs = qs.filter(whichapp=application)

        qs = (
            qs.exclude(ridename__isnull=True)
              .exclude(ridename="")
              .order_by("ridename")
        )

        return Response({
            "status": "success",
            "data": [
                {
                    "challengeID": q.challengeid,
                    "rideName": q.ridename
                }
                for q in qs
            ]
        })


# ------------------------
# 7. Toggle Active / Deactive College
# ------------------------
class ChallengeToggleActiveAPIView(APIView):
    authentication_classes = [JWTAuthentication] 
    permission_classes = [permissions.IsAuthenticated]

    def patch(self, request, id):
        try:
            activites = One50Activites.objects.get(id=id)
            if activites.status == 1:
                activites.status = 2
                activites.save()
            else:
                activites.status = 1
                activites.save()
            return Response({'status': 'success', 'message': f'College status changed to {One50Activites.status}'})
        except One50Activites.DoesNotExist:
            return Response({'status': 'error', 'message': 'College not found'}, status=404)
        
class UploadTimelineImageAPIView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request):
        file = request.FILES.get("image")
        upload_type = str(request.data.get("upload_type", "1"))  # "1" instance, "2" s3

        if not file:
            return Response(
                {"status": "error", "message": "Image is required"},
                status=400
            )

        if upload_type not in ["1", "2"]:
            return Response(
                {"status": "error", "message": "Invalid upload_type"},
                status=400
            )

        filename = f"{timezone.now().strftime('%Y%m%d%H%M%S')}{file.name}"
        UPLOAD_SUB_DIR = "dashboard/leagueAutomation/timelinePOSTS"

        INSTANCE_BASE_PATH = "/var/www/html"
        INSTANCE_BASE_URL = "https://cykul.in"
        # =====================================================
        # ✅ 1️⃣ INSTANCE UPLOAD
        # =====================================================
        if upload_type == "1":
            local_dir = os.path.join(INSTANCE_BASE_PATH, UPLOAD_SUB_DIR)
            os.makedirs(local_dir, exist_ok=True)

            file_path = os.path.join(local_dir, filename)

            with open(file_path, "wb+") as destination:
                for chunk in file.chunks():
                    destination.write(chunk)

            image_url = f"{INSTANCE_BASE_URL}/{UPLOAD_SUB_DIR}/{filename}"

            return Response({
                "status": "success",
                "upload_type": "instance",
                "image_url": image_url,
                "read_image_url": image_url
            })

        # =====================================================
        # ✅ 2️⃣ S3 UPLOAD
        # =====================================================
        s3, s3_config = get_s3_client_from_db()
        bucket = s3_config.s3_bucket_name

        s3_key = f"{UPLOAD_SUB_DIR}/{filename}"

        s3.upload_fileobj(
            file,
            bucket,
            s3_key,
            ExtraArgs={"ContentType": file.content_type}
        )

        image_url = f"https://{bucket}.s3.amazonaws.com/{s3_key}"
        read_image_url = generate_read_url(s3, bucket, s3_key)

        return Response({
            "status": "success",
            "upload_type": "s3",
            "image_url": image_url,
            "read_image_url": read_image_url
        })
    

class timelineDeleteAPIView(APIView):
    authentication_classes = [JWTAuthentication]
    permission_classes = [permissions.IsAuthenticated]

    def delete(self, request, id):
        updated = One50Activites.objects.filter(id=id).update(status=0)

        if updated == 0:
            return Response({
                'status': 'error',
                'message': 'Timeline not found'
            }, status=404)

        return Response({
            'status': 'success',
            'message': 'Timeline deleted successfully'
        })





class DepartmentActivityListAPIView(APIView):
    authentication_classes = [JWTAuthentication]
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        activities = (
            Departments.objects
            .exclude(activity="")
            .values_list("activity", flat=True)
            .distinct()
            .order_by("activity")
        )

        return Response({
            "status": "success",
            "data": list(activities)
        })


class DepartmentCategoryListAPIView(APIView):
    authentication_classes = [JWTAuthentication]
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        categories = (
            Departments.objects
            .exclude(category="")
            .values_list("category", flat=True)
            .distinct()
            .order_by("category")
        )

        return Response({
            "status": "success",
            "data": list(categories)
        })
    
class CreateDepartmentAPIView(APIView):
    authentication_classes = [JWTAuthentication]
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request):
        now = timezone.now()

        ridename = request.data.get("ridename", "").strip()
        category = request.data.get("category", "").strip()
        masterleague = request.data.get("masterleague", "").strip()
        tileorder = int(request.data.get("tileorder", 0) or 0)
        imageurl = request.data.get("imageurl", "").strip()
        weburl = request.data.get("weburl", 'dddd').strip()
        rewards = request.data.get("rewards", "").strip()

        if Departments.objects.filter(name__iexact=ridename).exists():
                return Response(
                    {"status": "error", "message": "Department name already exists"},
                    status=status.HTTP_400_BAD_REQUEST
                )

        short_code = "".join(w[0] for w in ridename.split()).upper()
        time_str = now.strftime("%Y%m%d_%H%M%S")
        departmentid = f"{short_code}SUBTILE{time_str}"
        now = timezone.now()
        payload = {
            "eventid": masterleague,
            "departmentid": departmentid,
            "name": ridename,
            "category": category,
            "weburl": weburl,
            "imageurl": imageurl,
            "statedate": now.strftime("%Y-%m-%d"),
            "enddate": now.strftime("%Y-%m-%d"),
            "listorder": tileorder,
            "status": 1,
            "statedate": now,
            "enddate": now,
            "enabledtime": now,
            "disabledtime": now,
            "title": ridename,
            "status": 1,
            "visibilitytype": 0,
            "datefilter": 1,
        }

        serializer = DepartmentsSerializer(data=payload)
        if serializer.is_valid():
            serializer.save()
            return Response({"status": "success", "message": "Department created"},
                            status=status.HTTP_201_CREATED)

        return Response({"status": "error", "errors": serializer.errors},
                        status=status.HTTP_400_BAD_REQUEST)

class UpdateDepartmentAPIView(APIView):
    authentication_classes = [JWTAuthentication]
    permission_classes = [permissions.IsAuthenticated]

    def put(self, request, pk):
        try:
            department = Departments.objects.get(departmentid=pk)
        except Departments.DoesNotExist:
            return Response(
                {"status": "error", "message": "Department not found"},
                status=status.HTTP_404_NOT_FOUND
            )

        data = request.data.copy()

        # 🔥 REMOVE empty string values
        for field in list(data.keys()):
            if data[field] in ["", None]:
                data.pop(field)

        name = data.get("name", "").strip()

        # 🔴 Validation
        if "name" in data and not name:
            return Response(
                {"status": "error", "message": "Department name is required"},
                status=status.HTTP_400_BAD_REQUEST
            )

        # 🔁 Duplicate check
        if "name" in data and Departments.objects.filter(
            name__iexact=name,
            departmentid=department.departmentid
        ).exclude(id=department.id).exists():
            return Response(
                {"status": "error", "message": "Department name already exists"},
                status=status.HTTP_400_BAD_REQUEST
            )

        serializer = DepartmentsSerializer(
            department,
            data=data,
            partial=True
        )

        if serializer.is_valid():
            serializer.save()
            return Response({
                "status": "success",
                "message": "Department updated successfully",
                "data": serializer.data
            })

        return Response({
            "status": "error",
            "errors": serializer.errors
        }, status=status.HTTP_400_BAD_REQUEST)
    

    
class CreateOrUpdateAccessTileAPIView(APIView):
    def post(self, request):
        eventID = request.data.get("eventID")
        departmentID = request.data.get("departmentID")
        riderID = request.data.get("riderID")

        try:
            with connection.cursor() as cursor:
                
                # ✅ CHECK EXISTING
                cursor.execute("""
                    SELECT id FROM tileAccess
                    WHERE riderID = %s AND eventID = %s AND departmentID = %s
                """, [riderID, eventID, departmentID])

                row = cursor.fetchone()

                if row:
                    # ✅ UPDATE
                    cursor.execute("""
                        UPDATE tileAccess
                        SET status = %s, createdDate = %s
                        WHERE id = %s
                    """, [1, timezone.now(), row[0]])

                    return Response({
                        "status": "success",
                        "message": "Access updated"
                    })

                else:
                    # ✅ INSERT
                    cursor.execute("""
                        INSERT INTO tileAccess (riderID, eventID, departmentID, status, createdDate)
                        VALUES (%s, %s, %s, %s, %s)
                    """, [riderID, eventID, departmentID, 1, timezone.now()])

                    return Response({
                        "status": "success",
                        "message": "Access created"
                    })

        except Exception as e:
            return Response({"status": "error", "message": str(e)})
        
class ImportUserAccessTileAPIView(APIView):

    def post(self, request):
        file = request.FILES.get("file")
        eventID = request.data.get("eventID")
        departmentID = request.data.get("departmentID")

        if not file:
            return Response({
                "status": "error",
                "message": "File is required"
            })

        try:
            # ✅ SAVE FILE TO MEDIA FOLDER
            folder_path = os.path.join(settings.MEDIA_ROOT, "excel_update")
            os.makedirs(folder_path, exist_ok=True)

            file_name = f"{datetime.now().strftime('%Y%m%d%H%M%S')}_{file.name}"
            file_path = os.path.join(folder_path, file_name)

            with open(file_path, 'wb+') as destination:
                for chunk in file.chunks():
                    destination.write(chunk)

            # ✅ READ EXCEL
            df = pd.read_excel(file_path)
            df.columns = df.columns.str.strip()

            with connection.cursor() as cursor:
                for _, row in df.iterrows():

                    email = str(row.get("email")).strip()
                    mobile = str(row.get("mobile")).strip()

                    if (not email or email == 'nan') and (not mobile or mobile == 'nan'):
                        continue

                    # ✅ GET riderID (EMAIL FIRST, THEN MOBILE)
                    cursor.execute("""
                        SELECT rider_id 
                        FROM registrations
                        WHERE (emailID = %s OR mobileNumber = %s) AND status = 1
                        LIMIT 1
                    """, [email, mobile])

                    reg_row = cursor.fetchone()

                    if not reg_row:
                        continue

                    riderID = reg_row[0]

                    # ✅ CHECK EXIST
                    cursor.execute("""
                        SELECT id 
                        FROM tileAccess
                        WHERE riderID=%s AND eventID=%s AND departmentID=%s
                    """, [riderID, eventID, departmentID])

                    existing = cursor.fetchone()

                    # ✅ INSERT / UPDATE
                    if existing:
                        cursor.execute("""
                            UPDATE tileAccess
                            SET status=1, createdDate=NOW()
                            WHERE id=%s
                        """, [existing[0]])
                    else:
                        cursor.execute("""
                            INSERT INTO tileAccess (riderID, eventID, departmentID, status, createdDate)
                            VALUES (%s, %s, %s, 1, NOW())
                        """, [riderID, eventID, departmentID])

            return Response({
                "status": "success",
                "message": "Bulk upload done + file saved",
                "file_path": f"{settings.MEDIA_URL}excel_update/{file_name}"
            })

        except Exception as e:
            return Response({
                "status": "error",
                "message": str(e)
            })
class SearchRiderAPIView(APIView):
    def post(self, request):
        mobile = request.data.get("mobile")
        whichapp = request.data.get("whichapp")
        try:
            user = Registrations.objects.filter(mobilenumber=mobile,whichapp=whichapp,status=1).first()

            if not user:
                return Response({"status": "error", "message": "User not found"})

            return Response({
                "status": "success",
                "data": {
                    "rider_id": user.rider_id,
                    "displayname": user.displayname,
                    "whichApp":user.whichapp
                }
            })

        except Exception as e:
            return Response({"status": "error", "message": str(e)})
        
class AccessTileDataTableAPIView(APIView):

    def post(self, request):
        try:
            body = json.loads(request.body)

            page = int(body.get("page", 1))
            length = int(body.get("length", 10))
            search = body.get("search", "")
            eventID = body.get("eventID", "")
            departmentID = body.get("departmentID", "")

            offset = (page - 1) * length

            # 🔥 BASE QUERY
            queryset = TileAccess.objects.filter(
                eventID=eventID,
                departmentID=departmentID
            )

            # 🔥 SEARCH
            if search:
                rider_ids = Registrations.objects.filter(
                    Q(firstname__icontains=search) |
                    Q(mobilenumber__icontains=search)
                ).values_list('rider_id', flat=True)

                queryset = queryset.filter(
                    Q(riderID__icontains=search) |
                    Q(riderID__in=rider_ids)
                )

            total_records = queryset.count()

            # 🔥 PAGINATION
            tiles = list(
                queryset.order_by('-id')[offset:offset + length]
                .values()
            )

            # 🔥 COLLECT IDS (FOR BULK FETCH)
            rider_ids = [t["riderID"] for t in tiles]
            dept_ids = [t["departmentID"] for t in tiles]

            # 🔥 FETCH RELATED DATA IN ONE QUERY
            registrations = Registrations.objects.filter(
                rider_id__in=rider_ids
            ).values("rider_id", "firstname","whichapp", "lastname", "mobilenumber")

            departments = Departments.objects.filter(
                departmentid__in=dept_ids,
                eventid=eventID
            ).values("departmentid", "name")

            # 🔥 CONVERT TO DICT (FAST LOOKUP)
            reg_map = {r["rider_id"]: r for r in registrations}
            dept_map = {d["departmentid"]: d for d in departments}

            # 🔥 FINAL DATA
            data = []
            for item in tiles:
                reg = reg_map.get(item["riderID"])
                dept = dept_map.get(item["departmentID"])

                data.append({
                    "id": item["id"],
                    "riderID": item["riderID"],
                    "riderName": reg["firstname"]+' '+reg["lastname"] if reg else "",
                    "mobileNumber": reg["mobilenumber"] if reg else "",
                    "departmentName": dept["name"] if dept else "",
                    "eventID": item["eventID"],
                    "departmentID": item["departmentID"],
                    "status": item["status"],
                    "whichapp": reg["whichapp"],
                    "createdDate": item["createdDate"],
                })

            return JsonResponse({
                "status": "success",
                "page": page,
                "length": length,
                "total_records": total_records,
                "total_pages": (total_records + length - 1) // length,
                "data": data
            })

        except Exception as e:
            return JsonResponse({
                "status": "error",
                "message": str(e)
            })
        
class DeleteAccessTile(APIView):        
    def delete(self, request, id):
        try:
            tile_id =id

            if not tile_id:
                return JsonResponse({
                    "status": False,
                    "message": "ID required"
                })

            deleted, _ = TileAccess.objects.filter(id=tile_id).delete()

            if deleted == 0:
                return JsonResponse({
                    "status": False,
                    "message": "Record not found"
                })

            return JsonResponse({
                "status": "success",
                "message": "Access Tile deleted successfully"
            })

        except Exception as e:
            return JsonResponse({
                "status": "error",
                "message": str(e)
            })