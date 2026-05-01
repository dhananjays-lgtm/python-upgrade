from rest_framework import permissions, status
from rest_framework.views import APIView
from rest_framework.response import Response
from .models import University
from .serializers import UniversitySerializer
import pandas as pd  # <-- Add this
from rest_framework_simplejwt.authentication import JWTAuthentication
from rest_framework.permissions import IsAuthenticated
from accounts.utils.audit_logs import create_audit_log
# ------------------------
# 1. Add University
# ------------------------
class UniversityCreateUpdateAPIView(APIView):
    # permission_classes = [permissions.IsAuthenticated]
    authentication_classes = [JWTAuthentication]   # ✅ Ignore all authentication
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request):
        data = request.data

        # --- Validations ---
        name = data.get('name').strip().title()
        if not name:
            return Response({'status': 'error', 'message': 'Name is required'}, status=400)
        if len(name) > 150:
            return Response({'status': 'error', 'message': 'Name must not exceed 150 characters'}, status=400)

       
        # --- Create ---
        serializer_data = {
            'name': name,
            'whichapp' : "campuslife"
            }
        
        serializer = UniversitySerializer(data=serializer_data)
        if serializer.is_valid():
            uni_obj = serializer.save()

            # --- Audit Log ---
            create_audit_log(
                admin_user=request.user if request.user.is_authenticated else None,
                action="CREATE_UNIVERSITY",
                details=f"University created: {uni_obj.name} (ID: {uni_obj.id_university})",
                whichapp="apts"
            )

            return Response({'status': 'success', 'message': 'University added successfully', 'data': serializer.data})
        return Response({'status': 'error', 'errors': serializer.errors}, status=400)

# ------------------------
# 2. Update University
# ------------------------
class UniversityUpdateAPIView(APIView):
    # permission_classes = [permissions.IsAuthenticated]
    authentication_classes = [JWTAuthentication]   # ✅ Ignore all authentication
    permission_classes = [permissions.IsAuthenticated]

    def put(self, request, pk):
        data = request.data
        try:
            uni_obj = University.objects.get(id_university=pk)
        except University.DoesNotExist:
            return Response({'status': 'error', 'message': 'University not found'}, status=404)

        serializer_data = {}

        # Name
        if 'name' in data:
            if len(data['name']) > 150:
                return Response({'status': 'error', 'message': 'Name must not exceed 150 characters'}, status=400)
            serializer_data['name'] = data['name'].strip().title()


        serializer = UniversitySerializer(instance=uni_obj, data=serializer_data, partial=True)
        if serializer.is_valid():
            uni_obj = serializer.save()

            # --- Audit Log ---
            create_audit_log(
                admin_user=request.user if request.user.is_authenticated else None,
                action="UPDATE_UNIVERSITY",
                details=f"University updated: {uni_obj.name} (ID: {uni_obj.id_university})",
                whichapp="apts"
            )
            return Response({'status': 'success', 'message': 'University updated successfully', 'data': serializer.data})
        return Response({'status': 'error', 'errors': serializer.errors}, status=400)

# ------------------------
# 3. Get University By ID
# ------------------------
class UniversityDetailAPIView(APIView):
    # permission_classes = [permissions.IsAuthenticated]
    authentication_classes = [JWTAuthentication]   # ✅ Ignore all authentication
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request, pk):
        try:
            uni_obj = University.objects.get(id_university=pk)
        except University.DoesNotExist:
            return Response({'status': 'error', 'message': 'University not found'}, status=404)
        serializer = UniversitySerializer(uni_obj)
        return Response({'status': 'success', 'data': serializer.data})

# ------------------------
# 4. Get All University List
# ------------------------
class UniversityListAPIView(APIView):
    # permission_classes = [permissions.IsAuthenticated]
    authentication_classes = [JWTAuthentication]   # ✅ Ignore all authentication
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        universities = University.objects.filter(is_deleted=False)
        serializer = UniversitySerializer(universities, many=True)
        return Response({'status': 'success', 'data': serializer.data})

# ------------------------
# 5. University Data Table (pagination + search)
# ------------------------
class UniversityDataTableAPIView(APIView):
    # permission_classes = [permissions.IsAuthenticated]
    authentication_classes = [JWTAuthentication]  
    permission_classes = [permissions.IsAuthenticated]
    def post(self, request):
        data = request.data
        page = data.get('page', 1)
        length = data.get('length', 10)
        search = data.get('search', '').strip()
        is_active = data.get('is_active', True)
        from_date = request.data.get('from_date', '').strip()
        to_date = request.data.get('to_date', '').strip()    
        # Date filter
        if from_date:
            queryset = queryset.filter(created_at__date__gte=from_date)
        if to_date:
            queryset = queryset.filter(created_at__date__lte=to_date)
    
        queryset = University.objects.filter(is_deleted=False).order_by("-id_university")
        if search:
            queryset = queryset.filter(name__icontains=search)

        start = (page - 1) * length
        end = start + length
        serializer = UniversitySerializer(queryset[start:end], many=True)
        return Response({'status': 'success', 'data': serializer.data, 'total': queryset.count()})

# ------------------------
# 6. Delete University
# ------------------------
class UniversityDeleteAPIView(APIView):
    # permission_classes = [permissions.IsAuthenticated]
    authentication_classes = [JWTAuthentication]  
    permission_classes = [permissions.IsAuthenticated]

    def delete(self, request, pk):
        try:
            uni_obj = University.objects.get(id_university=pk)
        except University.DoesNotExist:
            return Response({'status': 'error', 'message': 'University not found'}, status=404)
        uni_obj.is_deleted = True
        uni_obj.save()

        # --- Audit Log ---
        create_audit_log(
            admin_user=request.user if request.user.is_authenticated else None,
            action="DELETE_UNIVERSITY",
            details=f"University deleted: {uni_obj.name} (ID: {uni_obj.id_university})",
            whichapp="apts"
        )
        return Response({'status': 'success', 'message': 'University deleted successfully'})

# ------------------------
# 7. Toggle Active / Deactive
# ------------------------
class UniversityToggleActiveAPIView(APIView):
    # permission_classes = [permissions.IsAuthenticated]
    authentication_classes = [JWTAuthentication]   # ✅ Ignore all authentication
    permission_classes = [permissions.IsAuthenticated]

    def patch(self, request, pk):
        try:
            uni_obj = University.objects.get(id_university=pk)
        except University.DoesNotExist:
            return Response({'status': 'error', 'message': 'University not found'}, status=404)
        uni_obj.is_active = not uni_obj.is_active
        uni_obj.save()
         # --- Audit Log ---
        create_audit_log(
            admin_user=request.user if request.user.is_authenticated else None,
            action="TOGGLE_UNIVERSITY_STATUS",
            details=f"University {'activated' if uni_obj.is_active else 'deactivated'}: {uni_obj.name} (ID: {uni_obj.id_university})",
            whichapp="apts"
        )

        return Response({'status': 'success', 'message': f'University {"activated" if uni_obj.is_active else "deactivated"} successfully'})


class UniversityImportListAPIView(APIView):
    authentication_classes = [JWTAuthentication]   # No authentication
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
            updated = 0
            errors = []

            required_columns = [
                "Sno",
                "Name"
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

            # Loop through rows
            for idx, row in df.iterrows():
                name = str(row.get('Name', '')).strip().title()

                if not name:
                    errors.append(f"Row {idx + 2}: Name is empty")
                    continue
                if len(name) > 255:
                    errors.append(f"Row {idx + 2}: Name exceeds 255 characters")
                    continue

                # Check existing university
                uni_obj, exists = University.objects.get_or_create(
                    name=name,
                    whichapp= "campuslife",
                    defaults={"name": name}
                )

                if exists:
                    # Inserted new
                    created += 1
                else:
                    # Update existing - add fields if needed
                    # Example: uni_obj.some_field = value_from_excel
                    uni_obj.save()
                    updated += 1

            return Response({
                'status': 'success',
                'message': f'Imported successfully: {created} inserted, {updated} updated',
                'errors': errors
            })

        except Exception as e:
            return Response({'status': 'error', 'message': str(e)}, status=500)

