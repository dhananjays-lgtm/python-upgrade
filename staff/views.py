from accounts.models import AdminUsers
from setting.model import Role
from accounts.serializers import AdminUsersSerializer
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status, permissions
from college.models import College
from department.models import Department
from university.models import University
from django.db.models import Q
import pandas as pd
from django.db.models import Value
from django.db.models.functions import Replace, Trim
from math import ceil
import hashlib
from rest_framework_simplejwt.authentication import JWTAuthentication
from rest_framework.permissions import IsAuthenticated
from accounts.utils.email_setup import send_email
from accounts.utils.audit_logs import create_audit_log

# =====================================================
# 1️⃣ CREATE STAFF (AdminUsers)
# =====================================================
def toint(val, default=None):
            try:
                return int(val)
            except:
                return default
class StaffCreateAPIView(APIView):
    authentication_classes = [JWTAuthentication] 
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request):
        first_name = request.data.get("first_name")
        last_name = request.data.get("last_name")
        email = request.data.get("email").strip().lower()
        mobile = request.data.get("mobile")
        id_role = request.data.get("id_role")
        id_university = request.data.get("id_university")
        id_college = request.data.get("id_college")
        id_department = request.data.get("id_department")
        additional_role = toint(request.data.get("additional_role"))
        id_role = toint(request.data.get("id_role"))
        if first_name:
            first_name = first_name.strip().title()

        if last_name:
            last_name = last_name.strip().title()

        # ===== VALIDATION =====
        if not first_name:
            return Response({"status": "error", "message": "First name is required"}, status=400)
        if not last_name:
            return Response({"status": "error", "message": "Last name is required"}, status=400)
        if not email:
            return Response({"status": "error", "message": "Email is required"}, status=400)
        if not mobile:
            return Response({"status": "error", "message": "Mobile is required"}, status=400)
        if not id_role:
            return Response({"status": "error", "message": "Role ID is required"}, status=400)

        # ===== GET ROLE CODE FOR VALIDATION =====
        try:
            role = Role.objects.get(id_role=id_role)
            role_code = role.code
        except Role.DoesNotExist:
            return Response({"status": "error", "message": "Invalid role"}, status=400)

        # ===== VALIDATE COLLEGE/DEPARTMENT BASED ON ROLE =====
        # Roles that need college: college-coordinator, college-principal, hod, mentor, dept-coordinator
        roles_needing_college = ['college-coordinator', 'college-principal', 'hod', 'mentor', 'dept-coordinator']
        # Roles that need department: hod, mentor, dept-coordinator
        roles_needing_department = ['hod', 'mentor', 'dept-coordinator']

        if role_code in roles_needing_college and not id_college:
            return Response({"status": "error", "message": "College is required for this role"}, status=400)
        
        if role_code in roles_needing_department and not id_department:
            return Response({"status": "error", "message": "Department is required for this role"}, status=400)

        # ===== DUPLICATE EMAIL CHECK =====
        if AdminUsers.objects.filter(email=email, is_deleted=False).exists():
            return Response({"status": "error", "message": "Email already exists"}, status=400)

        
        # ===== DUPLICATE STAFF CHECK (MOBILE) =====
        if AdminUsers.objects.filter(mobile=mobile, is_deleted=False).exists():
            return Response({
                "status": "error",
                "message": "Staff with same mobile number already exists"
            }, status=400)

        # ===== AUTO-GENERATE PASSWORD (mobile number as default) =====
        # Using mobile number as default password
        default_password = str(mobile)
        hashed_password = hashlib.md5(default_password.encode()).hexdigest()

        if id_role == 4:
            additional_role = 4
        else:
            if additional_role == 4:
                additional_role = 4
            else :
                additional_role =  1


        # ===== CREATE STAFF DIRECTLY =====
        try:
            staff = AdminUsers.objects.create(
                first_name=first_name,
                last_name=last_name,
                email=email,
                mobile=mobile,
                password=hashed_password,
                additional_role= additional_role,
                id_role_id=id_role if id_role else None,
                id_university_id=id_university if id_university else None,
                id_college_id=id_college if id_college else None,
                id_department_id=id_department if id_department else None,
                status=1,
                is_active=True,
                whichapp="apts"
            )
            
            serializer = AdminUsersSerializer(staff)
            check_mail =  send_staff_credentials_email(staff)
            message = f"Staff {staff.first_name} {staff.last_name} ({staff.email}) created by {request.user.first_name}"



            create_audit_log(
                admin_user=request.user,
                action="CREATE_STAFF",
                details=message,
                whichapp="apts"
            )
            if id_role != 1: 
                disp_message = "Role created successfully. Your mobile number will be your default password."
            else:
                disp_message = "Staff created successfully."

            return Response({
                "status": "success",
                "message": disp_message,
                "data": serializer.data
            }, status=201)
        except Exception as e:
            return Response({"status": "error", "message": str(e)}, status=400)

# =====================================================
# 2️⃣ UPDATE STAFF
# =====================================================

class StaffUpdateAPIView(APIView):
    authentication_classes = [JWTAuthentication] 
    permission_classes = [permissions.IsAuthenticated]

    

    def put(self, request, pk):
        data = request.data.copy()
        id_role = toint(data.get("id_role"))
        additional_role = toint(data.get("additional_role")) 
        try:
            staff = AdminUsers.objects.get(id_adminuser=pk)
        except AdminUsers.DoesNotExist:
            return Response({"status": "error", "message": "Staff not found"}, status=404)

        

        # Duplicate Email Check
        new_email = data.get("email")
        if new_email:
            if AdminUsers.objects.filter(email=new_email, is_deleted=False).exclude(id_adminuser=pk).exists():
                return Response({"status": "error", "message": "Email already exists"}, status=400)

        new_mobile = data.get("mobile")
        if new_mobile:
            if AdminUsers.objects.filter(mobile=new_mobile, is_deleted=False).exclude(id_adminuser=pk).exists():
                return Response({"status": "error", "message": "Mobile number already exists"}, status=400)


        # Update fields manually to handle password hashing
        if data.get("first_name"):
            staff.first_name = data.get("first_name").strip().title()
        if data.get("last_name"):
            staff.last_name = data.get("last_name").strip().title()
        if data.get("email"):
            staff.email = data.get("email")
        if data.get("mobile"):
            staff.mobile = data.get("mobile")
        if data.get("id_role"):
            staff.id_role_id = toint(data.get("id_role"))
         # Role
        role_id = toint(data.get("id_role"))
        if role_id and role_id > 0:
            staff.id_role_id = role_id

        # University
        uni_id = toint(data.get("id_university"))
        if uni_id and uni_id > 0:
            staff.id_university_id = uni_id
        else:
            staff.id_university = None

        # College
        college_id = toint(data.get("id_college"))
        if college_id and college_id > 0:
            staff.id_college_id = college_id
        else:
            staff.id_college = None

        # Department (IMPORTANT)
        dept_id = toint(data.get("id_department"))
        if dept_id and dept_id > 0:
            staff.id_department_id = dept_id
        else:
            staff.id_department = None

       
        if id_role == 4:
            additional_role = 4
        else:
            if additional_role == 4:
                additional_role = 4
            else :
                additional_role =  1

        
        staff.additional_role = additional_role


        
        # Hash password if provided (only update if new password given)
        password = data.get("password")
        if password and password.strip():
            staff.password = hashlib.md5(password.encode()).hexdigest()
        
        staff.save()
        
        serializer = AdminUsersSerializer(staff)
        message = f"Staff {staff.first_name} {staff.last_name} ({staff.email}) updated by {request.user.first_name}"

        create_audit_log(
            admin_user=request.user,
            action="UPDATE_STAFF",
            details=message,
            whichapp="apts"
        )

        return Response({
            "status": "success",
            "message": "Staff updated successfully",
            "data": serializer.data
        })

       
# =====================================================
# 3️⃣ GET STAFF BY ID
# =====================================================
class StaffDetailAPIView(APIView):
    authentication_classes = [JWTAuthentication] 
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request, pk):
        try:
            staff = AdminUsers.objects.get(id_adminuser=pk)
        except AdminUsers.DoesNotExist:
            return Response({"status": "error", "message": "Staff not found"}, status=404)

        serializer = AdminUsersSerializer(staff)
        return Response({"status": "success", "data": serializer.data})

# =====================================================
# 4️⃣ STAFF DATATABLE (POST)
# =====================================================
class StaffDataTableAPIView(APIView):
    authentication_classes = [JWTAuthentication] 
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request):

        page = int(request.data.get("page", 1))
        length = int(request.data.get("length", 10))
        search = request.data.get("search", "")

        id_role = request.data.get("id_role")
        id_university = request.data.get("id_university")
        id_college = request.data.get("id_college")
        id_department = request.data.get("id_department")
        print(id_college)
        from_date = request.data.get("from_date")
        to_date = request.data.get("to_date")
        role_hierarchy = request.data.get("role_hierarchy")


        
        staff = AdminUsers.objects.select_related(
            "id_role", "id_university", "id_college", "id_department"
        ).filter(is_deleted=False).order_by("-id_adminuser").exclude(
            id_adminuser=request.user.id_adminuser
        ).order_by("-id_adminuser")




        # 🔎 Search Filter
        if search:
            search = search.strip()
            staff = staff.filter(
                Q(first_name__icontains=search) |
                Q(last_name__icontains=search) |
                Q(email__icontains=search) |
                Q(mobile__icontains=search) |
                Q(id_role__name__icontains=search) |
                Q(id_department__department_name__icontains=search) |
                Q(id_college__college_name__icontains=search) |
                Q(id_university__name__icontains=search)
            )

        
        if role_hierarchy:
            staff = staff.filter(id_role__hierarchy__gte=1)



        # 🎭 Role Filter
        if id_role:
            staff = staff.filter(id_role=id_role)

        # 🏫 University Filter
        if id_university and id_university not in ["", 0, "0"]:
            staff = staff.filter(id_university=id_university)

        # 🏫 College Filter
        if id_college and id_college not in ["", 0, "0"]:
            print("hi")
            staff = staff.filter(id_college=id_college)
        print(staff)
        # 🏬 Department Filter
        if id_department and id_department not in ["", 0, "0"]:
            staff = staff.filter(id_department=id_department)

        # 📅 FROM - TO Date Filter
        if from_date:
            staff = staff.filter(created_at__date__gte=from_date)

        if to_date:
            staff = staff.filter(created_at__date__lte=to_date)

        # 📄 Pagination
        total_records = staff.count()
        start = (page - 1) * length
        end = start + length

        page_data = staff[start:end]
        serializer = AdminUsersSerializer(page_data, many=True)

        return Response({
            "status": "success",
            "page": page,
            "length": length,
            "total_records": total_records,
            "total_pages": ceil(total_records / length) if length > 0 else 1,
            "data": serializer.data
        })



# =====================================================
# 5️⃣ LIST ALL STAFF (GET)
# =====================================================
class StaffListAPIView(APIView):
    authentication_classes = [JWTAuthentication] 
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        staff = AdminUsers.objects.filter(is_deleted=False)  
        serializer = AdminUsersSerializer(staff, many=True)
        return Response({"status": "success", "data": serializer.data})

# =====================================================
# 5️⃣ LIST ALL STAFF (GET)
# =====================================================
class getAllMentorUser(APIView):
    authentication_classes = [JWTAuthentication] 
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request, id_college, id_department):

        combined_staff = AdminUsers.objects.filter(
            id_college=id_college,
            additional_role=4,
            is_active=1,
            is_deleted=False
        ).filter(
            Q(id_department=id_department) |     # ✅ department mentors
            Q(id_role__in=[6, 7])               # ✅ college-level roles
        ).distinct().order_by("first_name")

        serializer = AdminUsersSerializer(combined_staff, many=True)

        return Response({
            "status": "success",
            "data": serializer.data
        })



# =====================================================
# 6️⃣ DELETE STAFF
# =====================================================
class StaffDeleteAPIView(APIView):
    authentication_classes = [JWTAuthentication] 
    permission_classes = [permissions.IsAuthenticated]

    def delete(self, request, pk):
        try:
            staff = AdminUsers.objects.get(id_adminuser=pk)
        except AdminUsers.DoesNotExist:
            return Response({"status": "error", "message": "Staff not found"}, status=404)

        staff.is_deleted = True
        staff.is_active = False
        staff.save()

        # ✅ Audit log
        message = f"Staff {staff.first_name} {staff.last_name} ({staff.email}) deleted by  {request.user.first_name}"
        create_audit_log(
            admin_user=request.user,
            action="DELETE_STAFF",
            details=message,
            whichapp="apts"
        )

        return Response({"status": "success", "message": "Staff deleted successfully"})


# =====================================================
# 7️⃣ TOGGLE ACTIVE / INACTIVE
# =====================================================
class StaffToggleActiveAPIView(APIView):
    authentication_classes = [JWTAuthentication] 
    permission_classes = [permissions.IsAuthenticated]

    def patch(self, request, pk):
        try:
            staff = AdminUsers.objects.get(id_adminuser=pk)
        except AdminUsers.DoesNotExist:
            return Response({"status": "error", "message": "Staff not found"}, status=404)

        staff.is_active = not staff.is_active
        staff.save()

        status_txt = "activated" if staff.is_active else "deactivated"

         # ✅ Audit log
        message = f"Staff {staff.first_name} {staff.last_name} ({staff.email}) {status_txt} by  {request.user.first_name}"
        create_audit_log(
            admin_user=request.user,
            action="TOGGLE_STAFF_ACTIVE",
            details=message,
            whichapp="apts"
        )
        return Response({
            "status": "success",
            "message": f"Staff {status_txt} successfully",
            "data": {"is_active": staff.is_active}
        })

class ImportStaffAPIView(APIView):
    authentication_classes = [JWTAuthentication]
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request):
        id_role = int(request.data.get("id_role", 0))
        id_university = int(request.data.get("id_university", 0))
        id_college = int(request.data.get("id_college", 0))
        id_department = int(request.data.get("id_department", 0))
        file = request.FILES.get("file")

        # ❌ ROLE VALIDATION
        if id_role <= 2:
            return Response({
                "status": "error",
                "message": "Not allowed for this user role"
            }, status=400)

        if not file:
            return Response({"status": "error", "message": "File is required"}, status=400)

        try:
            # ===== READ FILE =====
            if file.name.endswith(".csv"):
                df = pd.read_csv(file)
            elif file.name.endswith((".xls", ".xlsx")):
                df = pd.read_excel(file)
            else:
                return Response({"status": "error", "message": "Invalid file format"}, status=400)

            # ===== NORMALIZE COLUMNS =====
            df.columns = (
                df.columns.astype(str)
                .str.strip()
                .str.lower()
                .str.replace(r"\s+", "", regex=True)
            )

            required_cols = [
                "fullname",
                "rolename",
                "universityname",
                "collegename",
                "departmentname",
                "emailid",
                "mobilenumber"
            ]

            missing = [c for c in required_cols if c not in df.columns]
            if missing:
                return Response({
                    "status": "error",
                    "message": "Excel column mismatch",
                    "missing_columns": missing
                }, status=400)

            created, updated = 0, 0
            errors = []
            unstore_college_name = set()
            mailsent = []
            for idx, row in df.iterrows():
                row_no = idx + 2

                first_name = str(row.get("fullname", "")).strip()
                email = str(row.get("emailid", "")).strip().lower()
                mobile = str(row.get("mobilenumber", "")).strip()
                university_name = str(row.get("universityname", "")).strip()
                college_name = str(row.get("collegename", "")).strip()
                department_name = str(row.get("departmentname", "")).strip()

                if not email or not mobile:
                    errors.append(f"Row {row_no}: Email or Mobile missing")
                    continue

                # ================================
                # UNIVERSITY
                # ================================
                university_obj = None
                if id_role == 8:
                    if not university_name:
                        errors.append(f"Row {row_no}: University name required")
                        continue

                    university_obj = University.objects.filter(
                        name__iexact=university_name
                    ).first()

                    if not university_obj:
                        errors.append(f"Row {row_no}: University not found - {university_name}")
                        continue
                else:
                    university_obj = University.objects.filter(id_university=id_university).first()

                # ================================
                # COLLEGE
                # ================================
                college_obj = None

                if id_role in [7, 6, 5, 4, 3]:
                    if id_college == 0:
                        if not college_name:
                            errors.append(f"Row {row_no}: College name missing")
                            continue
                        normalized_name = " ".join(college_name.lower().split())        
                        college_obj = (
                        College.objects
                        .annotate(
                            clean_name=Trim(
                                Replace(
                                    Replace('college_name', Value('   '), Value(' ')),
                                    Value('  '), Value(' ')
                                )
                            )
                        )
                        .filter(
                            clean_name__iexact=normalized_name,
                            university_id=university_obj
                        )
                        .first()
                    )

                        if not college_obj:
                            unstore_college_name.add(college_name.upper())
                            errors.append(f"Row {row_no}: College not found - {college_name}")
                            continue
                    else:
                        college_obj = College.objects.filter(id=id_college).first()  # ✅ FIXED

                # ================================
                # DEPARTMENT
                # ================================
                department_obj = None
                if id_role in [5, 4, 3]:
                    if not college_obj:
                        errors.append(f"Row {row_no}: College missing, cannot map department")
                        continue

                    if id_department == 0:
                        if not department_name:
                            errors.append(f"Row {row_no}: Department name missing")
                            continue

                        department_obj = Department.objects.filter(
                            department_name__iexact=department_name,
                            id_college=college_obj
                        ).first()

                        if not department_obj:
                            errors.append(f"Row {row_no}: Department not found - {department_name}")
                            continue
                    else:
                        department_obj = Department.objects.filter(id_department=id_department).first()

                # ================================
                # CREATE / UPDATE STAFF
                # ================================
                staff, is_created = AdminUsers.objects.update_or_create(
                    email=email,
                    defaults={
                        "first_name": first_name,
                        "mobile": mobile,
                        "id_role_id": id_role,
                        "id_university": university_obj,
                        "id_college": college_obj,
                        "id_department": department_obj,
                        "status": 1,
                        "is_active": True,
                        "whichapp": "campuslife"
                    }
                )
                check_mail =  send_staff_credentials_email(staff)
                mailsent.append(check_mail)
                if is_created:
                    default_password = str('vtu_apts@2026')
                    convert_pwd = hashlib.md5(default_password.encode()).hexdigest()
                    staff.password = convert_pwd
             
                    staff.save()
                    created += 1
                else:
                    updated += 1

            return Response({
                "status": "success",
                "message": "Staff import completed",
                "created": created,
                "mailsent":mailsent,
                "updated": updated,
                "unstore_college_name": list(unstore_college_name),
                "errors": errors
            })

        except Exception as e:
            return Response({
                "status": "error",
                "message": str(e)
            }, status=500)


  
def send_staff_credentials_email(user):
    try:
        college_name = (
            user.id_college.college_name
            if user.id_college else
            "Visvesvaraya Technological University"
        )

        subject = "VTU APTS – Login Credentials"

        message = f"""
            Respected Faculty,

            Greetings from {college_name}.

            This is to inform you that your login credentials for the Activity Points Tracking System (VTU APTS) have been created successfully.

            Login Details:
            Web Address: https://vtuapts.zdotapps.in/
            Username: {user.email}
            Password: vtu_apts@2026

            Kindly log in using the above credentials at your earliest convenience.
            If you require any assistance or clarification, please feel free to reply to this email.

            Thank you for your cooperation.

            Warm regards,
            VTU – APTS Team
            """

        send_email(
            to_email=user.email,
            subject=subject,
            message=message
        )

        return {"email_sent": True, "email": user.email}


    except Exception as e:
        print("Email error:", e)
        return {"email_sent": False, "email": user.email}


