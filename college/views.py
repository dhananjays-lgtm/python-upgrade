from rest_framework import permissions
from django.db import transaction, connection
from rest_framework.views import APIView
from rest_framework.response import Response
from django.core.paginator import Paginator
from django.db.models import Q
from django.db import transaction
import pandas as pd
from accounts.models import AdminUsers, Departments, Registrations, StudentProfile
from department.models import Department
from setting.model import Role
from .models import College, CollegeCertificate
from .serializers import CollegeSerializer
from university.models import University
from college.collegetiles_view import insert_challenges_structure,update_challenges_structure
from rest_framework_simplejwt.authentication import JWTAuthentication
from rest_framework.permissions import IsAuthenticated
from accounts.utils.audit_logs import create_audit_log
from rest_framework import permissions, status
# ------------------------
# 1. Create College
# ------------------------
class CollegeCreateAPIView(APIView):
    authentication_classes = [JWTAuthentication] 
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request):
        data = request.data

        # Required fields validation
        for field in ['college_name', 'university_id']:
            if not data.get(field):
                return Response({'status': 'error', 'message': f'{field} is required'}, status=400)

        college_name = data['college_name'].strip().title()
        
        if College.objects.filter(college_name__iexact=college_name,
                                  university_id=data['university_id']).exists():
            return Response({
                'status': 'error',
                'message': f"College '{college_name}' already exists in this university."
            }, status=400)

        try:
            university = University.objects.get(id_university=data['university_id'])
        except University.DoesNotExist:
            return Response({'status': 'error', 'message': 'Invalid university ID'}, status=400)

        data['whichapp'] = "campuslife"
        data['is_active'] = 1

        serializer = CollegeSerializer(data=data)
        if serializer.is_valid():
            college_obj = serializer.save()

            # Run AFTER main save commits
            transaction.on_commit(
                lambda: insert_challenges_structure(college_obj, college_obj.college_name)
            )
             # ✅ AUDIT LOG
            create_audit_log(
                admin_user=request.user if request.user.is_authenticated else None,
                action="CREATE_COLLEGE",
                details=f"College created: {college_obj.college_name} (University ID: {college_obj.university_id})",
                whichapp="apts"
            )
            return Response({
                'status': 'success',
                'message': 'College added successfully',
                'data': CollegeSerializer(college_obj).data
            })

        return Response({'status': 'error', 'errors': serializer.errors}, status=400)
    

# ------------------------
# 2. Update College
# ------------------------
class CollegeUpdateAPIView(APIView):
    authentication_classes = [JWTAuthentication] 
    permission_classes = [permissions.IsAuthenticated]

    def put(self, request, id):
        try:
            college = College.objects.get(id=id, is_deleted=False)
        except College.DoesNotExist:
            return Response({'status': 'error', 'message': 'College not found'}, status=404)

        data = request.data

        # Validate university if updating
        if 'university_id' in data and not University.objects.filter(id_university=data['university_id']).exists():
            return Response({'status': 'error', 'message': 'Invalid university ID'}, status=400)

        serializer = CollegeSerializer(college, data=data, partial=True)
        if serializer.is_valid():
            updated_college = serializer.save()
                 # Run AFTER main save commits
            # Run AFTER DB commit
            transaction.on_commit(
                lambda: update_challenges_structure(updated_college, updated_college.college_name)
            )

               # ✅ AUDIT LOG
            create_audit_log(
                admin_user=request.user if request.user.is_authenticated else None,
                action="UPDATE_COLLEGE",
                details=f"College updated: {updated_college.college_name} (ID: {updated_college.id})",
                whichapp="apts"
            )

            return Response({'status': 'success', 'message': 'College updated successfully', 'data': serializer.data})
        return Response({'status': 'error', 'errors': serializer.errors}, status=400)


# ------------------------
# 3. Get College By ID
# ------------------------
class CollegeDetailAPIView(APIView):
    authentication_classes = [JWTAuthentication] 
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request, id):
        try:
            college = College.objects.get(id=id, is_deleted=False)
            serializer = CollegeSerializer(college)
            return Response({'status': 'success', 'data': serializer.data})
        except College.DoesNotExist:
            return Response({'status': 'error', 'message': 'College not found'}, status=404)


# ------------------------
# 4. Get All Colleges by University
# ------------------------
class CollegeByUniversityAPIView(APIView):
    authentication_classes = [JWTAuthentication] 
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request, university_id):
        colleges = College.objects.filter(is_deleted=False, university_id=university_id).values('id', 'college_name').order_by("college_name")
        return Response({'status': 'success', 'data': list(colleges)})


# ------------------------
# 5. College Data Table (Pagination + Search)
# ------------------------
class CollegeDataTableAPIView(APIView):
    authentication_classes = [JWTAuthentication]
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request):
        search = request.data.get('search', '').strip()
        page = int(request.data.get('page', 1))
        length = int(request.data.get('length', 10))
        from_date = request.data.get('from_date', '').strip()
        to_date = request.data.get('to_date', '').strip()
        university_id = request.data.get('university_id', '').strip()

        colleges = College.objects.filter(
            is_active=True,
            is_deleted=False
        ).order_by("-id")

        if search:
            colleges = colleges.filter(
                Q(college_name__icontains=search) |
                Q(university_id__name__icontains=search)
            )

        if from_date:
            colleges = colleges.filter(created_at__date__gte=from_date)
        if to_date:
            colleges = colleges.filter(created_at__date__lte=to_date)

        if university_id:
            colleges = colleges.filter(university_id_id=university_id)

        paginator = Paginator(colleges, length)
        page_obj = paginator.get_page(page)

        serializer = CollegeSerializer(page_obj, many=True)
        data = serializer.data

        coordinator_college_ids = set(
            AdminUsers.objects.filter(
                id_role_id=6,
                status=1,
                is_active=True,
                is_deleted=False,
                id_college__isnull=False
            ).values_list('id_college_id', flat=True)
        )

        for row in data:
            row['college_coordinator'] = (
                "Yes" if row['id'] in coordinator_college_ids else "No"
            )

        return Response({
            'status': 'success',
            'page': page,
            'total_records': paginator.count,
            'total_pages': paginator.num_pages,
            'data': data
        })


# ------------------------
# 6. Delete College
# ------------------------
class CollegeDeleteAPIView(APIView):
    authentication_classes = [JWTAuthentication] 
    permission_classes = [permissions.IsAuthenticated]

    def delete(self, request, id):
        try:
            college = College.objects.get(id=id)
            college.is_deleted = True
            college.save()
             # ✅ AUDIT LOG
            create_audit_log(
                admin_user=request.user if request.user.is_authenticated else None,
                action="DELETE_COLLEGE",
                details=f"College deleted: {college.college_name} (ID: {college.id})",
                whichapp="apts"
            )
            return Response({'status': 'success', 'message': 'College deleted successfully'})
        except College.DoesNotExist:
            return Response({'status': 'error', 'message': 'College not found'}, status=404)


# ------------------------
# 7. Toggle Active / Deactive College
# ------------------------
class CollegeToggleActiveAPIView(APIView):
    authentication_classes = [JWTAuthentication] 
    permission_classes = [permissions.IsAuthenticated]

    def patch(self, request, id):
        try:
            college = College.objects.get(id=id)
            college.is_active = not college.is_active
            college.save()
            # ✅ AUDIT LOG
            create_audit_log(
                admin_user=request.user if request.user.is_authenticated else None,
                action="TOGGLE_COLLEGE_STATUS",
                details=(
                    f"College status changed: {college.college_name} "
                    f"(ID: {college.id}) → "
                    f"{'Active' if college.is_active else 'Inactive'}"
                ),
                whichapp="apts"
            )
            return Response({'status': 'success', 'message': f'College status changed to {college.is_active}'})
        except College.DoesNotExist:
            return Response({'status': 'error', 'message': 'College not found'}, status=404)


# ------------------------
# 8. List All Colleges
# ------------------------
class CollegeListAPIView(APIView):
    authentication_classes = [JWTAuthentication] 
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        colleges = College.objects.filter(is_deleted=False)
        serializer = CollegeSerializer(colleges, many=True)
        return Response({'status': 'success', 'data': serializer.data})


# ------------------------
# 9. Import Colleges from Excel
# ------------------------
class CollegeImportListAPIView(APIView):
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
            errors = []
            required_columns = [
                "Sno",
                "CollegeName",
                "UniversityName"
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
                college_name = str(row.get('CollegeName', '')).strip().title()
                university_name = str(row.get('UniversityName', '')).strip().title()
                print(university_name)
                if not college_name:
                    errors.append(f"Row {idx + 2}: CollegeName is empty")
                    continue
                if len(college_name) > 255:
                    errors.append(f"Row {idx + 2}: CollegeName exceeds 255 characters")
                    continue

                # Get or create University object
                university_obj = None
                if university_name:

                    university_obj, created_uni = University.objects.get_or_create(
                        name__iexact=university_name,
                        whichapp = "campuslife",
                        defaults={'name': university_name}
                    )
                print(university_name)
                serializer = CollegeSerializer(data={
                    'college_name': college_name,
                    'whichapp' : "campuslife",
                    'university_id': university_obj.id_university if university_obj else None
                })

                if serializer.is_valid():
                    serializer.save()
                    created += 1
                else:
                    errors.append(f"Row {idx + 2}: {serializer.errors}")

            return Response({
                'status': 'success',
                'message': f'Imported {created} colleges',
                'errors': errors
            })

        except Exception as e:
            return Response({'status': 'error', 'message': str(e)}, status=500)
        
from django.db import transaction
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import permissions
from rest_framework_simplejwt.authentication import JWTAuthentication


class ChangeCollegeCreateAPIView(APIView):
    authentication_classes = [JWTAuthentication]
    permission_classes = [permissions.IsAuthenticated]

    @transaction.atomic
    def post(self, request):
        try:
            from_college_id = request.data.get("from_college_id")
            to_college_id = request.data.get("to_college_id")

            # =========================
            # ✅ VALIDATION
            # =========================
            if not from_college_id or not to_college_id:
                return Response({
                    "status": "error",
                    "message": "from_college_id and to_college_id are required"
                }, status=status.HTTP_400_BAD_REQUEST)

            if str(from_college_id) == str(to_college_id):
                return Response({
                    "status": "error",
                    "message": "Both colleges cannot be same"
                }, status=status.HTTP_400_BAD_REQUEST)

            # =========================
            # ✅ GET COLLEGES
            # =========================
            try:
                from_college = College.objects.get(id=from_college_id)
                to_college = College.objects.get(id=to_college_id)
            except College.DoesNotExist:
                return Response({
                    "status": "error",
                    "message": "Invalid college ID"
                }, status=status.HTTP_400_BAD_REQUEST)

            if not to_college.challenge_id:
                return Response({
                    "status": "error",
                    "message": "Target college challenge_id is empty"
                }, status=status.HTTP_400_BAD_REQUEST)

            # =========================
            # STEP 1: SOFT DELETE SOURCE COLLEGE
            # =========================
            from_college.is_deleted = True
            from_college.save(update_fields=["is_deleted"])

            # =========================
            # STEP 2: GET STUDENT rider_ids VIA SQL
            # =========================
            with connection.cursor() as cursor:
                cursor.execute("""
                    SELECT s.rider_id
                    FROM apts_students s
                    JOIN apts_departments d
                      ON s.id_department = d.id_department
                    WHERE d.id_college = %s
                      AND s.is_deleted = 0
                      AND s.rider_id IS NOT NULL
                """, [from_college_id])

                rider_ids = [row[0] for row in cursor.fetchall()]

            students_count = len(rider_ids)

            # =========================
            # STEP 3: UPDATE REGISTRATIONS
            # =========================
            registrations_updated = 0
            if rider_ids:
                registrations_updated = Registrations.objects.filter(
                    rider_id__in=rider_ids
                ).update(
                    challengeid=to_college.challenge_id
                )

            # =========================
            # STEP 4: MOVE DEPARTMENTS
            # =========================
            departments_updated = Department.objects.filter(
                id_college_id=from_college_id
            ).update(
                id_college=to_college
            )

            # =========================
            # STEP 5: UPDATE ADMIN USERS
            # =========================
            admins_updated = AdminUsers.objects.filter(
                id_college_id=from_college_id
            ).update(
                id_college=to_college
            )

            # =========================
            # STEP 6 (RECOMMENDED): SYNC STUDENT COLLEGE
            # =========================
            with connection.cursor() as cursor:
                cursor.execute("""
                    UPDATE apts_students s
                    JOIN apts_departments d
                      ON s.id_department = d.id_department
                    SET s.id_college = %s
                    WHERE d.id_college = %s
                      AND s.is_deleted = 0
                """, [to_college_id, from_college_id])

            # =========================
            # ✅ AUDIT LOG
            # =========================
            try:
                create_audit_log(
                    admin_user=request.user,
                    action="CHANGE_COLLEGE",
                    details=f"College merged: {from_college.id} → {to_college.id}",
                    whichapp="apts"
                )
            except Exception:
                pass

            # =========================
            # ✅ RESPONSE
            # =========================
            return Response({
                "status": "success",
                "message": "College changed successfully",
                "students_found": students_count,
                "registrations_updated": registrations_updated,
                "departments_moved": departments_updated,
                "admins_updated": admins_updated
            }, status=status.HTTP_200_OK)

        except Exception as e:
            return Response({
                "status": "error",
                "message": str(e)
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)