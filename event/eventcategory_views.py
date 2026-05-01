from event.models import EventCategory
from event.serializers import EventCategorySerializer
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status, permissions
from math import ceil
import pandas as pd
from rest_framework_simplejwt.authentication import JWTAuthentication
from rest_framework.permissions import IsAuthenticated
from django.db.models import Q
from accounts.utils.audit_logs import create_audit_log

# ============================================================
# 1️⃣ CREATE APP TILE CATEGORY (POST)
# ============================================================
class EventCategoryCreateAPIView(APIView):
    authentication_classes = [JWTAuthentication] 
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request):
        category_name = request.data.get('category_name').strip().title()
        event_type = request.data.get('event_type')
        reward_points = request.data.get('reward_points')
        activity_min_hours = request.data.get('activity_min_hours')
        activity_max_hours = request.data.get('activity_max_hours')
       
        if not category_name:
            return Response(
                {'status': 'error', 'message': 'Category Name is required'},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        if not event_type:
            return Response(
                {'status': 'error', 'message': 'Event Type is required'},
                status=status.HTTP_400_BAD_REQUEST
            )
  

        if EventCategory.objects.filter(category_name__iexact=category_name).exists():
            return Response(
                {'status': 'error', 'message': 'Category Name already exists'},
                status=status.HTTP_400_BAD_REQUEST
            )

        data = {
            'category_name': category_name,
            'event_type': event_type,
            'reward_points':reward_points,
            'activity_min_hours':activity_min_hours,  
            'activity_max_hours':activity_max_hours,  
             'reward_points':reward_points, 
            'is_active': 1
        }

        serializer = EventCategorySerializer(data=data)
        if serializer.is_valid():
            category = serializer.save()
             # ---------------- AUDIT LOG ----------------
            create_audit_log(
                admin_user=request.user if request.user.is_authenticated else None,
                action="CATEGORY_CREATE",
                details=f"Category created: {category_name} (ID: {category.id})",
                whichapp="apts"
            )

            return Response(
                {
                    'status': 'success',
                    'message': 'App Tile Category added successfully',
                    'data': serializer.data
                },
                status=status.HTTP_201_CREATED
            )

        return Response(
            {'status': 'error', 'errors': serializer.errors},
            status=status.HTTP_400_BAD_REQUEST
        )


# ============================================================
# 2️⃣ UPDATE APP TILE CATEGORY (PUT)
# ============================================================
class EventCategoryUpdateAPIView(APIView):
    authentication_classes = [JWTAuthentication] 
    permission_classes = [permissions.IsAuthenticated]

    def put(self, request, pk):
        category_name = request.data.get('category_name').strip().title()
        event_type = request.data.get('event_type')
        reward_points = request.data.get('reward_points')
        activity_min_hours = request.data.get('activity_min_hours')
        activity_max_hours = request.data.get('activity_max_hours')
        if not event_type:
            return Response(
                {'status': 'error', 'message': 'Event Type is required'},
                status=status.HTTP_400_BAD_REQUEST
            )

        if not category_name:
            return Response(
                {'status': 'error', 'message': 'App Tile Category Name is required'},
                status=status.HTTP_400_BAD_REQUEST
            )

        # if not id_college:
        #     return Response(
        #         {'status': 'error', 'message': 'College is required'},
        #         status=status.HTTP_400_BAD_REQUEST
        #     )
        
        if EventCategory.objects.filter(category_name__iexact=category_name).exclude(
                id=pk).exists():
            return Response(
                {'status': 'error', 'message': 'App Tile Category Name already exists'},
                status=status.HTTP_400_BAD_REQUEST
            )

        try:
            category = EventCategory.objects.get(id=pk)
        except EventCategory.DoesNotExist:
            return Response(
                {'status': 'error', 'message': 'App Tile Category not found'},
                status=status.HTTP_404_NOT_FOUND
            )

        data = {'category_name': category_name,'event_type': event_type,'activity_min_hours':activity_min_hours,  
            'activity_max_hours':activity_max_hours,  
             'reward_points':reward_points}

        serializer = EventCategorySerializer(category, data=data, partial=True)
        if serializer.is_valid():
            updated_category = serializer.save()

            # ---------------- AUDIT LOG ----------------
            create_audit_log(
                admin_user=request.user if request.user.is_authenticated else None,
                action="CATEGORY_UPDATE",
                details=f"Category updated: {category_name} (ID: {updated_category.id})",
                whichapp="apts"
            )
            return Response(
                {
                    'status': 'success',
                    'message': 'App Tile Category updated successfully',
                    'data': serializer.data
                },
                status=status.HTTP_200_OK
            )

        return Response(
            {'status': 'error', 'errors': serializer.errors},
            status=status.HTTP_400_BAD_REQUEST
        )


# ============================================================
# 3️⃣ GET CATEGORY BY ID (GET)
# ============================================================
class EventCategoryDetailAPIView(APIView):
    authentication_classes = [JWTAuthentication] 
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request, pk):
        try:
            category = EventCategory.objects.get(id=pk)
        except EventCategory.DoesNotExist:
            return Response(
                {'status': 'error', 'message': 'App Tile Category not found'},
                status=status.HTTP_404_NOT_FOUND
            )

        serializer = EventCategorySerializer(category)
        return Response({'status': 'success', 'data': serializer.data})


# ============================================================
# 4️⃣ GET ALL CATEGORIES (GET)
# ============================================================
class EventCategoryListAPIView(APIView):
    authentication_classes = [JWTAuthentication] 
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        categories = EventCategory.objects.filter(is_active=1).order_by("category_name")
        serializer = EventCategorySerializer(categories, many=True)

        return Response({
            'status': 'success',
            'message': 'Active App Tile Categories fetched successfully',
            'data': serializer.data
        }, status=status.HTTP_200_OK)


# ============================================================
# 5️⃣ DATATABLE API (POST)
# ============================================================
class EventCategoryDataTableAPIView(APIView):
    authentication_classes = [JWTAuthentication] 
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request):
        page = int(request.data.get('page', 1))
        length = int(request.data.get('length', 10))
        id_university = request.data.get("id_university", "")
        # id_college = request.data.get("id_college", "")
        search = request.data.get('search', '')
        is_active = request.data.get('is_active', None)

        categories = EventCategory.objects.filter(is_deleted=0).order_by('-id')

        if id_university:
           categories = categories.filter(id_college__university_id=id_university)

 
        # if id_college:
        #    categories = categories.filter(id_college=id_college)


        if search:
            categories = categories.filter(
                Q(category_name__icontains=search) |
                Q(event_type__icontains=search)
            )

        if is_active is not None:
            categories = categories.filter(is_active=is_active)

        total_records = categories.count()

        start = (page - 1) * length
        end = start + length

        categories_page = categories[start:end]

        serializer = EventCategorySerializer(categories_page, many=True)

        return Response({
            'status': 'success',
            'page': page,
            'length': length,
            'total_records': total_records,
            'total_pages': ceil(total_records / length),
            'data': serializer.data
        })


# ============================================================
# 6️⃣ DELETE CATEGORY (DELETE)
# ============================================================
class EventCategoryDeleteAPIView(APIView):
    authentication_classes = [JWTAuthentication] 
    permission_classes = [permissions.IsAuthenticated]

    def delete(self, request, pk):
        try:
            category = EventCategory.objects.get(id=pk)
        except EventCategory.DoesNotExist:
            return Response(
                {'status': 'error', 'message': 'App Tile Category not found'},
                status=status.HTTP_404_NOT_FOUND
            )

        category.is_deleted=1
        category.save()

        # ---------------- AUDIT LOG ----------------
        create_audit_log(
            admin_user=request.user if request.user.is_authenticated else None,
            action="CATEGORY_DELETE",
            details=f"Category deleted: {category.category_name} (ID: {category.id})",
            whichapp="apts"
        )
        return Response(
            {'status': 'success', 'message': 'App Tile Category deleted successfully'},
            status=status.HTTP_200_OK
        )

# ============================================================
# 7️⃣ EventCategoryCollegeListAPIView
# ============================================================
class EventCategoryCollegeListAPIView(APIView):
    authentication_classes = [JWTAuthentication] 
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        categories = EventCategory.objects.filter(is_active=1, is_deleted=False).order_by('-id')
        serializer = EventCategorySerializer(categories, many=True)
        return Response({
            'status': 'success',
            'message': 'Categories fetched successfully',
            'data': serializer.data
        }, status=status.HTTP_200_OK)



# ============================================================
# 7️⃣ TOGGLE ACTIVE / INACTIVE (PATCH)
# ============================================================
class EventCategoryToggleActiveAPIView(APIView):
    authentication_classes = [JWTAuthentication] 
    permission_classes = [permissions.IsAuthenticated]

    def patch(self, request, pk):
        try:
            category = EventCategory.objects.get(id=pk)
        except EventCategory.DoesNotExist:
            return Response(
                {'status': 'error', 'message': 'App Tile Category not found'},
                status=status.HTTP_404_NOT_FOUND
            )

        category.is_active = not category.is_active
        category.save()

        status_text = 'activated' if category.is_active else 'deactivated'

           # ---------------- AUDIT LOG ----------------
        create_audit_log(
            admin_user=request.user if request.user.is_authenticated else None,
            action="CATEGORY_TOGGLE_ACTIVE",
            details=f"Category {status_text}: {category.category_name} (ID: {category.id})",
            whichapp="apts"
        )

        return Response({
            'status': 'success',
            'message': f'App Tile Category {status_text} successfully',
            'data': {'is_active': category.is_active}
        }, status=status.HTTP_200_OK)


class EventCategoryImportListAPIView(APIView):
    authentication_classes = [JWTAuthentication]   
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request):
        file = request.FILES.get('file')
        if not file:
            return Response({'status': 'error', 'message': 'File is required'}, status=400)

        try:
            # Detect file type
            if file.name.endswith('.csv'):
                df = pd.read_csv(file)
            elif file.name.endswith(('.xls', '.xlsx')):
                df = pd.read_excel(file)
            else:
                return Response({'status': 'error', 'message': 'Invalid file format'}, status=400)

            created = 0
            skipped = 0
            errors = []

            required_columns = [
                "CategoryName",
                "EventType",
            ]
            df.columns = (
                df.columns
                .astype(str)
                .str.strip()
                .str.replace(" ", "")
            )

            normalized_required = [
                col.replace(" ", "") for col in required_columns
            ]

            excel_columns = list(df.columns)

            missing_columns = [
                col for col in normalized_required if col not in excel_columns
            ]
            extra_columns = [
                col for col in excel_columns if col not in normalized_required
            ]

            if missing_columns or extra_columns:
                return Response({
                    "status": "error",
                    "message": "Excel column mismatch",
                    "details": {
                        "missing_columns": missing_columns,
                        "extra_columns": extra_columns,
                        "expected_columns": normalized_required,
                        "received_columns": excel_columns
                    }
                }, status=400)

            for idx, row in df.iterrows():
                category_name = str(row.get('CategoryName', '')).strip().title()
                event_type = str(row.get('EventType', '')).strip()

                if not category_name:
                    errors.append(f"Row {idx + 2}: Category Name is empty")
                    continue
                if not event_type:
                    errors.append(f"Row {idx + 2}: Event Type is empty")
                    continue

                # ------------------------------------
                # CHECK IF CATEGORY ALREADY EXISTS
                # ------------------------------------
                if EventCategory.objects.filter(category_name__iexact=category_name).exists():
                    skipped += 1
                    continue

                # ------------------------------------
                # CREATE NEW CATEGORY
                # ------------------------------------
                EventCategory.objects.create(
                    category_name=category_name,
                    event_type=event_type
                )
                created += 1

            return Response({
                'status': 'success',
                'message': f'Imported {created} new event categories',
                'skipped': skipped,
                'errors': errors
            })

        except Exception as e:
            return Response({'status': 'error', 'message': str(e)}, status=500)
