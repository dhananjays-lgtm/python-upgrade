from department.models import Department
from rest_framework import permissions
from rest_framework.views import APIView
from rest_framework.response import Response
from django.core.paginator import Paginator
from django.db.models import Q
from django.db import transaction
import pandas as pd
from rest_framework import status, permissions
from college.models import College
from .serializers import  DepartmentSerializer
from university.models import University
from college.collegetiles_view import insert_challenges_structure
from rest_framework_simplejwt.authentication import JWTAuthentication
from rest_framework.permissions import IsAuthenticated
from accounts.utils.audit_logs import create_audit_log
from accounts.models import AdminUsers, Departments, Registrations, StudentProfile
# ------------------------
# 1. Add Department
# ------------------------
class DepartmentCreateAPIView(APIView):
    authentication_classes = [JWTAuthentication]
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request):
        data = request.data

        # ✅ Required fields validation
        for field in ['id_college', 'department_name']:
            if not data.get(field):
                return Response(
                    {'status': 'error', 'message': f'{field} is required'},
                    status=400
                )

        # ✅ Clean department name
        dept_name = data.get('department_name', '').strip().title()
        if not dept_name:
            return Response(
                {'status': 'error', 'message': 'Department name cannot be empty'},
                status=400
            )

        data['department_name'] = dept_name

        # ✅ Validate College existence
        try:
            college = College.objects.get(id=data['id_college'], is_deleted=False)
        except College.DoesNotExist:
            return Response(
                {'status': 'error', 'message': 'Invalid college ID'},
                status=400
            )

        # ✅ 🔥 DUPLICATE CHECK (IMPORTANT)
        duplicate = Department.objects.filter(
            department_name__iexact=dept_name,
            id_college=data['id_college'],
            is_deleted=False
        ).exists()


        if duplicate:
            return Response(
                {
                    'status': 'error',
                    'message': 'Department already exists in this college'
                },
                status=400
            )

        # ✅ Save
        serializer = DepartmentSerializer(data=data)
        if serializer.is_valid():
            department = serializer.save()

            create_audit_log(
                admin_user=request.user if request.user.is_authenticated else None,
                action="CREATE_DEPARTMENT",
                details=(
                    f"Department created: {department.department_name} "
                    f"(College: {college.college_name}, ID: {college.id})"
                ),
                whichapp="apts"
            )

            return Response({
                'status': 'success',
                'message': 'Department added successfully',
                'data': serializer.data
            })

        return Response(
            {'status': 'error', 'errors': serializer.errors},
            status=400
        )

# ------------------------
# 2. Update Department
# ------------------------
# ------------------------
# 2. Update Department
# ------------------------
class DepartmentUpdateAPIView(APIView):
    authentication_classes = [JWTAuthentication]
    permission_classes = [permissions.IsAuthenticated]

    def put(self, request, id_department):
        print("hiii", id_department)

        # ✅ MUST use .get() or .first()
        dept = Department.objects.filter(
            id_department=id_department,
            is_deleted=False
        ).first()

        if not dept:
            return Response(
                {
                    "status": "error",
                    "message": f"Department not found for id {id_department}"
                },
                status=404
            )

        data = request.data.copy()

        # ✅ --- department_name VALIDATION ---
        if 'department_name' in data:
            dept_name = data.get('department_name', '').strip().title()

            if not dept_name:
                return Response(
                    {
                        "status": "error",
                        "message": "Department name cannot be empty"
                    },
                    status=400
                )

            # ✅ get college id safely
            college_id = data.get('id_college', dept.id_college)

            duplicate = Department.objects.filter(
                department_name__iexact=dept_name,
                id_college=college_id,
                is_deleted=False
            ).exclude(id_department=dept.id_department).exists()

            if duplicate:
                return Response(
                    {
                        "status": "error",
                        "message": "Department name already exists in this college"
                    },
                    status=400
                )

            data['department_name'] = dept_name

        # ✅ Validate College if provided
        if (
            'id_college' in data and
            not College.objects.filter(
                id=data['id_college'],
                is_deleted=False
            ).exists()
        ):
            return Response(
                {'status': 'error', 'message': 'Invalid college ID'},
                status=400
            )

        serializer = DepartmentSerializer(dept, data=data, partial=True)

        if serializer.is_valid():
            updated_dept = serializer.save()

            create_audit_log(
                admin_user=request.user if request.user.is_authenticated else None,
                action="UPDATE_DEPARTMENT",
                details=(
                    f"Department updated: {updated_dept.department_name} "
                    f"(ID: {updated_dept.id_department})"
                ),
                whichapp="apts"
            )

            return Response({
                'status': 'success',
                'message': 'Department updated successfully',
                'data': serializer.data
            })

        return Response(
            {'status': 'error', 'errors': serializer.errors},
            status=400
        )
# ------------------------
# 3. Get Department By ID
# ------------------------
class DepartmentDetailAPIView(APIView):
    # permission_classes = [permissions.IsAuthenticated]
    authentication_classes = [JWTAuthentication]   # ✅ Ignore all authentication
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request, pk):
        try:
            dept = Department.objects.get(id_department=pk, is_deleted=False)
            serializer = DepartmentSerializer(dept)
            return Response({'status': 'success', 'data': serializer.data})
        except Department.DoesNotExist:
            return Response({'status': 'error', 'message': 'Department not found'}, status=404)


# ------------------------
# 4. Department Data Table (pagination + search)
# ------------------------
class DepartmentDataTableAPIView(APIView):
    authentication_classes = [JWTAuthentication]   
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request):
        page = int(request.data.get('page', 1))
        length = int(request.data.get('length', 10))
        search = request.data.get('search', '')
        is_active = request.data.get('is_active', None)
        from_date = request.data.get('from_date', '')
        to_date = request.data.get('to_date', '')
        id_college = request.data.get('id_college', '')

        queryset = Department.objects.filter(is_deleted=False).order_by("-id_department")

        # 🔍 Search filter
        if search:
            queryset = queryset.filter(
                Q(department_name__icontains=search) |
                Q(id_college__college_name__icontains=search)
            )

        # 🏫 College filter
        if id_college:
            queryset = queryset.filter(id_college=id_college)

        # ✔ Active filter
        if is_active is not None:
            queryset = queryset.filter(is_active=is_active)

        # 📅 Date filter
        if from_date:
            queryset = queryset.filter(created_at__date__gte=from_date)

        if to_date:
            queryset = queryset.filter(created_at__date__lte=to_date)

        # Total before pagination
        total_records = queryset.count()

        # 📌 Pagination
        start = (page - 1) * length
        end = start + length
        paginated_qs = queryset[start:end]

        # 🔄 Serializer
        serializer = DepartmentSerializer(paginated_qs, many=True)

        return Response({
            'status': 'success',
            'total_records': total_records,
            'page': page,
            'data': serializer.data
        })


# ------------------------
# 5. Get All Department List
# ------------------------
class DepartmentListAPIView(APIView):
    # permission_classes = [permissions.IsAuthenticated]
    authentication_classes = [JWTAuthentication]   # ✅ Ignore all authentication
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        departments = Department.objects.filter(is_deleted=False, is_active=True)
        serializer = DepartmentSerializer(departments, many=True)
        return Response({'status': 'success', 'data': serializer.data})


# ------------------------
# 6. Delete Department
# ------------------------
class DepartmentDeleteAPIView(APIView):
    # permission_classes = [permissions.IsAuthenticated]
    authentication_classes = [JWTAuthentication]   # ✅ Ignore all authentication
    permission_classes = [permissions.IsAuthenticated]

    def delete(self, request, pk):
        try:
            dept = Department.objects.get(id_department=pk)
            dept.is_deleted = True
            dept.save()
             # ✅ AUDIT LOG
            create_audit_log(
                admin_user=request.user if request.user.is_authenticated else None,
                action="DELETE_DEPARTMENT",
                details=(
                    f"Department deleted: {dept.department_name} "
                    f"(ID: {dept.id_department})"
                ),
                whichapp="apts"
            )
            return Response({'status': 'success', 'message': 'Department deleted successfully'})
        except Department.DoesNotExist:
            return Response({'status': 'error', 'message': 'Department not found'}, status=404)


# ------------------------
# 7. Toggle Active / Deactive Department
# ------------------------
class DepartmentToggleActiveAPIView(APIView):
    # permission_classes = [permissions.IsAuthenticated]
    authentication_classes = [JWTAuthentication]   # ✅ Ignore all authentication
    permission_classes = [permissions.IsAuthenticated]

    def patch(self, request, pk):
        try:
            dept = Department.objects.get(id_department=pk)
            dept.is_active = not dept.is_active
            dept.save()
             # ✅ AUDIT LOG
            create_audit_log(
                admin_user=request.user if request.user.is_authenticated else None,
                action="TOGGLE_DEPARTMENT_STATUS",
                details=(
                    f"Department status changed: {dept.department_name} "
                    f"(ID: {dept.id_department}) → "
                    f"{'Active' if dept.is_active else 'Inactive'}"
                ),
                whichapp="apts"
            )
            return Response({'status': 'success', 'message': f'Department {"activated" if dept.is_active else "deactivated"} successfully'})
        except Department.DoesNotExist:
            return Response({'status': 'error', 'message': 'Department not found'}, status=404)


# ------------------------
# 8. Get All Departments by College
# ------------------------
class DepartmentByCollegeAPIView(APIView):
    # permission_classes = [permissions.IsAuthenticated]
    authentication_classes = [JWTAuthentication]   # ✅ Ignore all authentication
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request, college_id):
        departments = list(
            Department.objects.filter(id_college=college_id, is_deleted=False).order_by("department_name")
            .values('id_department', 'department_name')
        )
        return Response({'status': 'success', 'data': departments})



# ------------------------
# 9. Import Department from Excel
# ------------------------
class DepartmentImportListAPIView(APIView):
    authentication_classes = [JWTAuthentication] 
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request):
        file = request.FILES.get('file')
        if not file:
            return Response({'status': 'error', 'message': 'File is required'}, status=400)

        try:
            # Read file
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
                "DepartmentName",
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
                department_name = str(row.get('DepartmentName', '')).strip().title()
                college_name = str(row.get('CollegeName', '')).strip().title()
                university_name = str(row.get('UniversityName', '')).strip().title()

                if not department_name:
                    errors.append(f"Row {idx + 2}: DepartmentName is empty")
                    continue

                # -------------------------
                # UNIVERSITY CREATE/GET
                # ------------------------- 
                university_obj = None
                if university_name:
                    university_obj = University.objects.filter(
                        name__iexact=university_name
                    ).first()

                    if not university_obj:
                        university_obj = University.objects.create(
                            name=university_name,
                            whichapp= "campuslife",
                        )

                # -------------------------
                # COLLEGE CREATE/GET
                # -------------------------
                college_obj = None
                if college_name:
                    college_obj = College.objects.filter(
                        college_name__iexact=college_name,
                        university_id=university_obj
                    ).first()

                    if not college_obj:
                        college_obj = College.objects.create(
                            college_name=college_name,
                            university_id=university_obj,
                            whichapp= "campuslife"
                        )

                challenge_id = insert_challenges_structure(college_obj, college_obj.college_name)

                # Update college with challenge_id if not already set
                if not college_obj.challenge_id:
                    college_obj.challenge_id = challenge_id
                    college_obj.save(update_fields=['challenge_id'])
                # -------------------------
                # DEPARTMENT CREATE (Avoid duplicate)
                # -------------------------
                existing_dept = Department.objects.filter(
                    department_name__iexact=department_name,
                    id_college=college_obj
                ).first()

                if existing_dept:
                    # Already exists → skip
                    continue

                serializer = DepartmentSerializer(data={
                    'department_name': department_name,
                    'whichapp' : "campuslife",
                    'id_college': college_obj.id if college_obj else None
                })

                if serializer.is_valid():
                    serializer.save()
                    created += 1
                else:
                    errors.append(f"Row {idx + 2}: {serializer.errors}")

            return Response({
                'status': 'success',
                'message': f'Imported {created} department(s)',
                'errors': errors
            })

        except Exception as e:
            return Response({'status': 'error', 'message': str(e)}, status=500)


class UpdateChangeDepartment(APIView):
    authentication_classes = [JWTAuthentication]
    permission_classes = [permissions.IsAuthenticated]

    @transaction.atomic
    def post(self, request):
        try:
            id_college = request.data.get("id_college")
            from_department_id = request.data.get("from_department")
            to_department_id = request.data.get("to_department")

            # =========================
            # ✅ VALIDATION
            # =========================
            if not id_college or not from_department_id or not to_department_id:
                return Response({
                    "status": "error",
                    "message": "id_college, from_department, to_department are required"
                }, status=status.HTTP_400_BAD_REQUEST)

            if str(from_department_id) == str(to_department_id):
                return Response({
                    "status": "error",
                    "message": "Both departments cannot be same"
                }, status=status.HTTP_400_BAD_REQUEST)

            # =========================
            # ✅ GET DEPARTMENTS
            # =========================
            try:
                from_dept = Department.objects.get(
                    id_department=from_department_id,
                    id_college_id=id_college,
                    is_deleted=False
                )

                to_dept = Department.objects.get(
                    id_department=to_department_id,
                    id_college_id=id_college,
                    is_deleted=False
                )
            except Department.DoesNotExist:
                return Response({
                    "status": "error",
                    "message": "Department not found"
                }, status=status.HTTP_400_BAD_REQUEST)

            # =========================
            # ✅ GET STUDENTS
            # =========================
            students_qs = StudentProfile.objects.filter(
                id_department_id=from_department_id,
                is_deleted=False
            )

            rider_ids = list(
                students_qs.exclude(rider_id__isnull=True)
                .values_list("rider_id", flat=True)
            )

            students_count = students_qs.count()

            # =========================
            # ✅ UPDATE REGISTRATIONS 
            # =========================
            registrations_updated = 0
            if rider_ids:
                registrations_updated = Registrations.objects.filter(
                    rider_id__in=rider_ids
                ).update(
                    challengeid=to_dept.id_college.challenge_id
                )

            # =========================
            # ✅ MOVE STUDENTS
            # =========================
            students_updated = students_qs.update(
                id_department=to_dept
            )

            # =========================
            # ✅ SOFT DELETE FROM DEPARTMENT (optional)
            # =========================
            from_dept.is_deleted = True
            from_dept.save(update_fields=["is_deleted"])



            # =========================
            # STEP 5: UPDATE ADMIN USERS
            # =========================

            admins_updated = AdminUsers.objects.filter(
                id_college_id=id_college,
                id_department=from_dept
            ).update(
                id_department=to_dept
            )

            # =========================
            # ✅ AUDIT LOG
            # =========================
            try:
                create_audit_log(
                    admin_user=request.user,
                    action="CHANGE_DEPARTMENT",
                    details=f"Department merged: {from_department_id} → {to_department_id}",
                    whichapp="apts"
                )
            except Exception:
                pass

            # =========================
            # ✅ RESPONSE
            # =========================
            return Response({
                "status": "success",
                "message": "Department changed successfully",
                "students_found": students_count,
                "students_updated": students_updated,
                "registrations_updated": registrations_updated
            }, status=status.HTTP_200_OK)

        except Exception as e:
            return Response({
                "status": "error",
                "message": str(e)
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)