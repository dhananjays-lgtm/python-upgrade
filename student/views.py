

from college.serializers import CollegeSerializer
from department.serializers import DepartmentSerializer
from rest_framework import permissions
from accounts.serializers import StudentProfileSerializer
from rest_framework.views import APIView
from rest_framework.response import Response
from django.utils import timezone
from django.db import connection,transaction
import requests
import json
from django.db.models import Q, Value
import pandas as pd
from accounts.models import AdminUsers, Agentica2Registrations, Mychallenges, Profile, Registrations, StudentProfile
from college.models import College
from department.models import Department
from university.models import University
from college.collegetiles_view import insert_challenges_structure
import random
import string
from django.db.models import Q, Value, F
from django.db.models.functions import Concat
from rest_framework.views import APIView
from rest_framework.response import Response
from django.db.models.functions import Concat
from rest_framework_simplejwt.authentication import JWTAuthentication
from rest_framework.permissions import IsAuthenticated
from accounts.utils.audit_logs import create_audit_log
from django.conf import settings
from rest_framework.permissions import AllowAny
from django.db.models import Count
from configure.models import S3bucketConfigure, GeneralConfigure
from django.db.models.functions import Upper
class CreateStudentAPIView(APIView):
    permission_classes = [permissions.IsAuthenticated]
    authentication_classes = [JWTAuthentication]

    @transaction.atomic()
    def post(self, request):

        firstName = request.data.get("firstName")
        lastName = request.data.get("lastName")
        mobile = request.data.get("mobileNumber")
        email = request.data.get("emailID").strip().lower()
        location = request.data.get("location")
        countryCode = request.data.get("countryCode")
        department_id = request.data.get("id_department")
        usn = request.data.get("usn")
        admitted_year = request.data.get("admitted_year")
        semester = request.data.get("semester")
        dob = timezone.now().date()


        if Registrations.objects.filter(mobilenumber=mobile,whichapp='campuslife',status=1).exists():           
            return Response({
                "status": "error",
                "message": "Mobile number already exists"
            }, status=400)



        # ✅ required validation
        if not firstName or not mobile or not email or not department_id:
            return Response(
                {"status": "error", "message": "Required fields missing"},
                status=400
            )

        # 1️⃣ Validate department
        try:
            dept = Department.objects.get(id_department=department_id)
        except Department.DoesNotExist:
            return Response(
                {"status": "error", "message": "Invalid department ID"},
                status=404
            )

        college = dept.id_college
        challenge_id = college.challenge_id
        print(challenge_id)
        # =====================================================
        # 2️⃣ REGISTRATION — GET OR CREATE
        # =====================================================
        if firstName:
            firstName = firstName.strip().title()

        if lastName:
            lastName = lastName.strip().title()
    
        reg, created = Registrations.objects.get_or_create(
            mobilenumber=mobile,
            whichapp='campuslife',
            status=1,
            defaults={
                "rider_id": 0,
                "challengeid": challenge_id,
                "regfrom": 'APTS',
                "displayname": f"{firstName} {lastName}",
                "firstname": firstName,
                "lastname": lastName,
                "country": 'India',
                "countrycode": countryCode,
                "emailid": email,
                "location": location,
                "registered_as": 'student',
                "os": "web",
                "teamid": 0,
                "updateddate": timezone.now(),
                "createddate": timezone.now(),
            }
        )

        # ✅ if newly created → update rider_id
        if created:
            reg.rider_id = reg.id
            reg.save(update_fields=["rider_id"])

          # =====================================================
        # 🔥 IMPORTANT — UPDATE IF EXISTS
        # =====================================================
        if not created:
            update_fields = []

            if reg.challengeid != challenge_id:
                reg.challengeid = challenge_id
                update_fields.append("challengeid")

            if reg.regfrom != 'APTS':
                reg.regfrom = 'APTS'
                update_fields.append("regfrom")

            display_name = f"{firstName} {lastName}"
            if reg.displayname != display_name:
                reg.displayname = display_name
                update_fields.append("displayname")

            if reg.firstname != firstName:
                reg.firstname = firstName
                update_fields.append("firstname")

            if reg.lastname != lastName:
                reg.lastname = lastName
                update_fields.append("lastname")

            if reg.emailid != email:
                reg.emailid = email
                update_fields.append("emailid")

            if reg.location != location:
                reg.location = location
                update_fields.append("location")

            if update_fields:
                reg.updateddate = timezone.now()
                update_fields.append("updateddate")
                reg.save(update_fields=update_fields)

        # =====================================================
        # 3️⃣ PROFILE — ALWAYS ENSURE EXISTS
        # =====================================================
       

        Profile.objects.create(
            rider_id=reg.id,
            mobilenumber=mobile,
            emailid=email,
            country='India',
            dob=dob,
            gender='',
            weight='',
            height='',
            state='',
            city='',
            pincode='',
            bmibefore='',
            profilebefore='',
            bmiafter='',
            profileafter='',
            bmibeforedate=timezone.now().date(),
            bmiafterdate=timezone.now().date(),
            intervaltime=0,
            currentdate=timezone.now(),
            status=1,
            accesstype="Public",
            device="web"
        )

        # =====================================================
        # 4️⃣ STUDENT PROFILE — ENSURE EXISTS
        # =====================================================
        StudentProfile.objects.update_or_create(
            rider_id=reg,
            defaults={
                "id_college": college,
                "id_department_id": department_id,
                "usn": usn,
                "admitted_year": admitted_year,
                "semester": semester,
            }
        )

        # =====================================================
        # 5️⃣ CHALLENGE — ONLY IF NOT EXISTS
        # =====================================================
        if challenge_id:
            Mychallenges.objects.get_or_create(
                rider_id=reg.id,
                challengeid=challenge_id,
                defaults={
                    "favourite": 0,
                    "regvia": 0,
                    "target": 0,
                    "paymentmode": 'PromoCode',
                    "challengestatus": 0,
                    "joindate": timezone.now(),
                    "status": 1,
                }
            )

        # =====================================================
        # 6️⃣ AUDIT LOG
        # =====================================================
        action_text = "created" if created else "updated"

        message = f"Admin {action_text} student {firstName} {lastName} (Rider ID: {reg.id})"

        create_audit_log(
            admin_user=request.user,
            action="CREATE_OR_UPDATE_STUDENT",
            details=message,
            whichapp='campuslife'
        )

        return Response({
            "status": "success",
            "message": f"Student {action_text} successfully",
            "rider_id": reg.id
        })


class CreateStudentAPIView_old(APIView):
    permission_classes = [permissions.IsAuthenticated]
    authentication_classes = [JWTAuthentication] 

    @transaction.atomic()
    def post(self, request):

        firstName = request.data.get("firstName")
        lastName = request.data.get("lastName")
        mobile = request.data.get("mobileNumber")
        email = request.data.get("emailID")
        location = request.data.get("location")
        countryCode = request.data.get("countryCode")
        department_id = request.data.get("id_department")
        usn = request.data.get("usn")
        admitted_year = request.data.get("admitted_year")
        semester = request.data.get("semester")
        dob=request.data.get("dob") or timezone.now().date(),
        if not request.data.get("dob"):
          return Response({"status": "error", "message": "DOB is required"}, status=400)
        if Registrations.objects.filter(mobilenumber=mobile,whichapp='campuslife',status=1).exists():

           
            return Response({
                "status": "error",
                "message": "Mobile number already exists"
            }, status=400)

        if not firstName or not mobile or not email or not department_id:
            return Response({"status": "error", "message": "Required fields missing"}, status=400)

        # 1️⃣ Validate department
        try:
            dept = Department.objects.get(id_department=department_id)
        except Department.DoesNotExist:
            return Response({"status": "error", "message": "Invalid department ID"}, status=404)

        # 2️⃣ Get College & Challenge ID
        college = dept.id_college  # College FK object
        challenge_id = college.challenge_id
        print(challenge_id)

        
        # 3️⃣ Create Registrations
        reg = Registrations.objects.create(
            rider_id=0,
            challengeid=challenge_id,
            regfrom='APTS',
            displayname=f"{firstName} {lastName}",
            firstname=firstName,
            lastname=lastName,
            country='India',
            countrycode=countryCode,
            mobilenumber=mobile,
            emailid=email,
            location=location,
            registered_as='student',
            os="web",
            status=1,
            teamid=0,
            whichapp='campuslife',
            updateddate=timezone.now(),
            createddate=timezone.now(),
        )

        # Update rider_id to internal ID
        reg.rider_id = reg.id
        reg.save(update_fields=["rider_id"])
        print("hii",dob)
        # 4️⃣ Create Profile
        Profile.objects.create(
            rider_id=reg.id,  # using FK _id is correct
            mobilenumber=mobile,
            emailid=email,
            regfrom='APTS',
            country='India',            
            dob=dob,
            gender='',
            weight='',
            height='',
            state='',
            city='',
            pincode='',
            bmibefore='',
            profilebefore='',
            bmiafter='',
            profileafter='',
            bmibeforedate=timezone.now().date(),
            bmiafterdate=timezone.now().date(),
            intervaltime=0,
            currentdate=timezone.now(),
            status=1,
            accesstype="Public",
            device="web"
        )

        # 5️⃣ Create StudentProfile
        StudentProfile.objects.create(
            rider_id=reg,
            id_college=college,
            usn=usn,
            id_department_id=department_id,
            admitted_year=admitted_year,
            semester=semester
        )
        print(challenge_id)
        # 6️⃣ Assign challenge from college → myChallenges
        if challenge_id:
            Mychallenges.objects.create(
                favourite=0,
                regvia=0,
                target=0,
                rider_id=reg.id,
                challengeid=challenge_id,
                paymentmode='PromoCode',
                challengestatus=0,
                joindate=timezone.now(),
                status=1
            )
            

        message = f"Admin created student {firstName} {lastName} (Rider ID: {reg.id})"
        create_audit_log(
            admin_user=request.user,  # the admin who performed this action
            action="CREATE_STUDENT",
            details=message,
            whichapp='campuslife'
        )  

        return Response({
            "status": "success",
            "message": "Student created successfully",
            "rider_id": reg.id
        })
    
class UpdateStudentAPIView(APIView):
    permission_classes = [permissions.IsAuthenticated]
    authentication_classes = [JWTAuthentication]

    @transaction.atomic()
    def put(self, request, pk):

        rider_id = pk

        # ================= INPUTS =================
        firstName = request.data.get("firstName")
        lastName = request.data.get("lastName")
        mobile = request.data.get("mobileNumber")
        email = request.data.get("emailID").strip().lower()
        location = request.data.get("location")
        countryCode = request.data.get("countryCode")
        department_id = request.data.get("id_department")
        usn = request.data.get("usn")
        admitted_year = request.data.get("admitted_year")
        semester = request.data.get("semester")

        # ================= VALIDATION =================
        if not rider_id:
            return Response(
                {"status": "error", "message": "rider_id is required"},
                status=400
            )

        if not firstName or not mobile or not email or not department_id:
            return Response(
                {"status": "error", "message": "Required fields missing"},
                status=400
            )

        # ================= DEPARTMENT =================
        try:
            dept = Department.objects.select_related("id_college").get(
                id_department=department_id,
                is_deleted=False,
                is_active=True,
            )
        except Department.DoesNotExist:
            return Response(
                {"status": "error", "message": "Invalid department ID"},
                status=404
            )

        college = dept.id_college
        challenge_id = college.challenge_id
        if not challenge_id:
            challenge_id = insert_challenges_structure(college, college.college_name)

        # ================= DUPLICATE CHECK (FIXED) =================
        duplicate = Registrations.objects.filter(
            mobilenumber=mobile,
            whichapp='campuslife',
            status=1
        ).exclude(id=rider_id).first()  # 🔥 IMPORTANT: use first()

        if duplicate:
            # ✅ allow if dirty old record
            if not duplicate.regfrom or not duplicate.challengeid:
                duplicate.status = 0
                duplicate.updateddate = timezone.now()
                duplicate.save(update_fields=["status", "updateddate"])

                StudentProfile.objects.filter(
                    rider_id=duplicate.id
                ).update(is_deleted=True)

            else:
                return Response({
                    "status": "error",
                    "message": "Mobile number already exists"
                }, status=400)

        # ================= FETCH MAIN RECORDS =================
        try:
            reg = Registrations.objects.get(id=rider_id)
        except Registrations.DoesNotExist:
            return Response(
                {"status": "error", "message": "Registration not found"},
                status=404
            )

        profile = Profile.objects.filter(rider_id=rider_id).first()
        if not profile:
            return Response(
                {"status": "error", "message": "Profile not found"},
                status=404
            )

        student = StudentProfile.objects.filter(rider_id=rider_id).first()
        if not student:
            return Response(
                {"status": "error", "message": "Student not found"},
                status=404
            )

        # ================= UPDATE REGISTRATION =================

        if firstName:
            firstName = firstName.strip().title()

        if lastName:
            lastName = lastName.strip().title()
    

        reg.challengeid = challenge_id
        reg.regfrom = 'APTS'  # 🔥 IMPORTANT
        reg.firstname = firstName
        reg.lastname = lastName
        reg.displayname = f"{firstName} {lastName}"
        reg.mobilenumber = mobile
        reg.emailid = email
        reg.location = location
        reg.countrycode = countryCode
        reg.updateddate = timezone.now()
        reg.save()

        # ================= UPDATE PROFILE =================
        profile.mobilenumber = mobile
        profile.emailid = email
        profile.currentdate = timezone.now()
        profile.save()

        # ================= UPDATE STUDENT =================
        student.id_college = college
        student.id_department = dept
        student.usn = usn.strip().upper() if usn else usn
        student.admitted_year = int(admitted_year) if admitted_year else None
        student.semester = int(semester) if semester else None
        student.save()

        # ================= ENSURE CHALLENGE =================
        if challenge_id:
            Mychallenges.objects.get_or_create(
                rider_id=rider_id,
                challengeid=challenge_id,
                defaults={
                    "favourite": 0,
                    "regvia": 0,
                    "target": 0,
                    "paymentmode": 'PromoCode',
                    "challengestatus": 0,
                    "joindate": timezone.now(),
                    "status": 1,
                }
            )
        # Deactivate any other APTSCLG* challenges for this rider
        existing = list(Mychallenges.objects.filter(rider_id=rider_id, challengeid__startswith='APTSCLG', status=1))
        if len(existing) > 1:
            for chk in existing:
                if chk.challengeid != challenge_id:
                    Mychallenges.objects.filter(id=chk.id, status=1).update(status=0)

        # ================= AUDIT =================
        message = (
            f"Admin updated student {firstName} {lastName} "
            f"(Rider ID: {reg.id})"
        )

        create_audit_log(
            admin_user=request.user,
            action="UPDATE_STUDENT",
            details=message,
            whichapp='campuslife'
        )

        return Response({
            "status": "success",
            "message": "Student updated successfully",
            "rider_id": rider_id
        })

class StudentDeleteAPIView(APIView):
    permission_classes = [permissions.IsAuthenticated]
    authentication_classes = [JWTAuthentication]
    
    def delete(self, request, pk):
        try:
            # Use transaction to ensure all updates succeed together
            with transaction.atomic():
                # 1️⃣ Update registration status
                registration = Registrations.objects.filter(id=pk).first()
                if registration:
                    registration.status = 0
                    registration.save()
                
                # 2️⃣ Update Profile status (Profile is linked by rider_id, not FK)
                Profile.objects.filter(rider_id=pk).update(status=0)
                
                # 3️⃣ Update StudentProfile is_deleted
                student_profile = StudentProfile.objects.filter(rider_id=pk).first()
                if student_profile:
                    student_profile.is_deleted = True
                    student_profile.save()
                
                # 4️⃣ Update MyChallenges status
                Mychallenges.objects.filter(rider_id=pk).update(status=0)
                student_name = f"{registration.firstname} {registration.lastname}" if registration else f"Rider ID {pk}"
                message = f"{student_name} deleted by {request.user.first_name}"
                print(message)
                create_audit_log(
                    admin_user=request.user,
                    action="DELETE_STUDENT",
                    details=message,
                    whichapp='campuslife'
                )
            return Response({"status": "success", "msg": "Student deleted successfully"})
        except Exception as e:
            return Response({"status": "error", "msg": str(e)})



class StudentProfileDataTableAPIView(APIView):
    permission_classes = [permissions.IsAuthenticated]
    authentication_classes = [JWTAuthentication]

    def post(self, request):

        # ===============================
        # Pagination
        # ===============================
        page = int(request.data.get("page", 1))
        length = int(request.data.get("length", 10))

        # ===============================
        # Filters
        # ===============================
        search = request.data.get("search", '')
        from_date = request.data.get("from_date", '')
        to_date = request.data.get("to_date", '')
        id_university = request.data.get("id_university", '')
        id_college = request.data.get("id_college", '')
        id_department = request.data.get("id_department", '')
        semester = request.data.get("semester", '')
        admitted_year = request.data.get("admitted_year", '')
        id_role = request.data.get("id_role", '')
        additional_role = request.data.get("additional_role", '')
        rider_id = request.data.get("rider_id", '')
        mentor_status = request.data.get("mentor_status", '')
        order_by = request.data.get("order_by", '').lower()
        order_direction = request.data.get("order_direction", "desc").lower()
        id_adminuser  = request.data.get("id_adminuser", '')
        
        # Convert string IDs to integers for proper filtering
        if id_university:
            try:
                id_university = int(id_university)
            except (ValueError, TypeError):
                id_university = ''
        
        if id_college:
            try:
                id_college = int(id_college)
            except (ValueError, TypeError):
                id_college = ''
        
        if id_department:
            try:
                id_department = int(id_department)
            except (ValueError, TypeError):
                id_department = ''
        # ===============================
        # Base Query (OPTIMIZED)
        # ===============================
        queryset = StudentProfile.objects.filter(
            
            is_deleted=False
        ).select_related(
            "rider_id",
            "id_department",
            "id_department__id_college",
            "id_department__id_college__university_id",
            "id_college",
        )

        # ===============================================================
        # 🔍 SMART SEARCH
        # ===============================================================
        if search:
            search = search.strip()
            keywords = search.split()

            name_query = Q()
            for word in keywords:
                name_query &= (
                    Q(rider_id__firstname__icontains=word) |
                    Q(rider_id__lastname__icontains=word)
                )

            queryset = queryset.filter(
                name_query |
                Q(usn__icontains=search) |
                Q(id_department__department_name__icontains=search) |
                Q(id_department__id_college__college_name__icontains=search) |
                Q(id_department__id_college__university_id__name__icontains=search) |
                Q(rider_id__mobilenumber__icontains=search) |
                Q(rider_id__emailid__icontains=search)
            )

        # ===============================================================
        # 👨‍🏫 Mentor Filters
        # ===============================================================

       


        

        if str(id_role) == "4":  # Mentor
            queryset = queryset.filter(id_mentor=id_adminuser)
        else:
            if mentor_status != '':
                if str(mentor_status) == "1":  # Assigned
                    queryset = queryset.exclude(id_mentor=0)
                elif str(mentor_status) == "2":  # Not Assigned
                    queryset = queryset.filter(id_mentor=0)

        # ===============================================================
        # 🗓 Date Filters
        # ===============================================================
        if from_date:
            queryset = queryset.filter(created_at__date__gte=from_date)

        if to_date:
            queryset = queryset.filter(created_at__date__lte=to_date)

        # ===============================================================
        # 🎓 University / College / Department
        # ===============================================================
        if id_university:
            queryset = queryset.filter(
                Q(id_department__id_college__university_id=id_university) |
                Q(id_college__university_id=id_university)
            )

        if id_college:
            queryset = queryset.filter(
                Q(id_college=id_college) |
                Q(id_department__id_college=id_college)
            )

        if id_department:
            queryset = queryset.filter(id_department=id_department)

        if semester:
            queryset = queryset.filter(semester=semester)

        if admitted_year:
            queryset = queryset.filter(admitted_year=admitted_year)

        # ===============================================================
        # 🔥 ORDERING (FIXED)
        # ===============================================================
        ordering_fields = {
            "firstname": "rider_id__firstname"
        }

        if order_by in ordering_fields:
            sort_field = ordering_fields[order_by]
            print(sort_field)
            # NULL-safe ordering (important)
            if order_direction == "asc":
                queryset = queryset.order_by(
                    F(sort_field).asc(nulls_last=True)
                )
            else:
                queryset = queryset.order_by(
                    F(sort_field).desc(nulls_last=True)
                )
        else:
            queryset = queryset.order_by("-id")

        queryset = queryset.distinct()

        # ===============================================================
        # 📄 Pagination (AFTER ORDERING)
        # ===============================================================
        total = queryset.count()
        start = (page - 1) * length
        records = queryset[start:start + length]

        return Response({
            "status": "success",
            "total_records": total,
            "page": page,
            "data": StudentProfileSerializer(records, many=True).data
        })
    
class StudentToggleActiveAPIView(APIView):
  
    def patch(self, request, rider_id):
        try:
            student = StudentProfile.objects.get(rider_id=rider_id)
        except StudentProfile.DoesNotExist:
            return Response({"status": "error", "message": "Student not found"}, status=404)

        student.is_active = not student.is_active
        student.save()

        status_txt = "activated" if student.is_active else "deactivated"
         # ✅ Safe audit log
        if student.rider_id:
            student_name = f"{student.rider_id.firstname} {student.rider_id.lastname}"
        else:
            student_name = f"Rider ID {rider_id}"

        message = f"Student {student_name} {status_txt} by {request.user.first_name}"

        create_audit_log(
            admin_user=request.user,
            action="TOGGLE_STUDENT_ACTIVE",
            details=message,
            whichapp='campuslife'
        )
        return Response({
            "status": "success",
            "message": f"Student {status_txt} successfully",
            "data": {"is_active": student.is_active}
        })

class ApproveRejectStudentAPIView(APIView):
    def post(self, request):
        rider_id = request.data.get("rider_id")
        action = request.data.get("action")  # approve / reject

        s = StudentProfile.objects.filter(rider_id=rider_id).first()

        if action == "approve":
            s.is_active = True
        else:
            s.is_active = False

        s.save()

        return Response({"status": "success", "action": action})
   
    



class ImportStudentAPIViewstAPIView(APIView):
    authentication_classes = [JWTAuthentication] 
    permission_classes = [permissions.AllowAny]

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
                "USN", "MobileNumber", "FirstName", "EmailAddress",
                "University", "College", "Branch",
                "AdmittedYear", "Semester", "SubLocation", "DistrictName"
            ]
            df.columns = (
                df.columns
                .astype(str)
                .str.strip()
                .str.replace(" ", '')
            )

            normalized_required = [
                col.replace(" ", '') for col in required_columns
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
            sno=0
            for idx, row in df.iterrows():
                department_name = str(row.get('Branch', '')).strip()
                college_name = str(row.get('College', '')).strip()
                university_name = str(row.get('University', '')).strip()
                
                # Optional student fields
                firstName = str(row.get('FirstName', '')).strip()
                lastName = str(row.get('LastName', None)).strip()
                mobile = str(row.get('MobileNumber', '')).strip()
                email = str(row.get('EmailAddress', '')).strip().lower()
                countryCode = str(row.get('CountryCode', '+91')).strip()
                usn = str(row.get('USN', '')).strip()
                admitted_year = row.get('AdmittedYear', None)
                semester = row.get('Semester', None)
                print(firstName)
                if not department_name:
                    errors.append(f"Row {idx + 2}: DepartmentName is empty")
                    continue

                # -------------------------
                # UNIVERSITY
                # -------------------------
                university_obj = None
                if university_name:
                    university_obj = University.objects.filter(name__iexact=university_name).first()
                    if not university_obj:
                        university_name = university_name.strip().title()
                        university_obj = University.objects.create(name=university_name)
                college_name = college_name.strip().title()
                # -------------------------
                # COLLEGE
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
                            whichapp = 'campuslife'
                        )

                # -------------------------
                # DEPARTMENT (avoid duplicate)
                # -------------------------
                existing_dept = Department.objects.filter(
                    department_name__iexact=department_name,
                    id_college=college_obj
                ).first()

                if existing_dept:
                    department_obj = existing_dept
                else:
                    department_name = department_name.strip().title()
                    serializer = DepartmentSerializer(data={
                        'department_name': department_name,
                        'whichapp' : 'campuslife',
                        'id_college': college_obj.id if college_obj else None
                    })
                    if serializer.is_valid():
                        department_obj = serializer.save()
                        created += 1
                    else:
                        errors.append(f"Row {idx + 2}: {serializer.errors}")
                        continue

                # -------------------------
                # CREATE STUDENT IF MOBILE DOES NOT EXIST
                # -------------------------
                if mobile:
                    reg = Registrations.objects.filter(mobilenumber=mobile, whichapp='campuslife').first()

                    if not reg:

                        reg = Registrations.objects.create(
                            rider_id=0,
                            regfrom = 'APTS',
                            displayname=f"{firstName} {lastName}",
                            firstname=firstName,
                            lastname=lastName,
                            country = 'India',
                            countrycode=countryCode,
                            mobilenumber=mobile,
                            emailid=email,
                            registered_as='student',
                            os="web",
                            status=1,
                            teamid=0,
                            whichapp='campuslife',
                            updateddate=timezone.now(),
                            createddate=timezone.now(),
                        )
                         
                        reg.rider_id = reg.id
                        reg.save(update_fields=["rider_id"])

                    else:
                        reg.rider_id = reg.id
                        reg.displayname = f"{firstName} {lastName}"
                        reg.regfrom = 'APTS'
                        reg.firstname = firstName
                        reg.lastname = lastName
                        reg.country = 'India'
                        reg.countrycode = countryCode
                        reg.emailid = email
                        reg.location = f"{row.get('SubLocation', '')}, {row.get('District_Name', '')}"
                        reg.updateddate = timezone.now()
                        reg.save()  

                    profile = Profile.objects.filter(
                        rider_id=reg.id
                     ).first()

                    if profile:

                        profile.mobilenumber = mobile
                        profile.emailid = email
                        profile.save(update_fields=['mobilenumber', 'emailid'])

                    else:

                        Profile.objects.create(
                            rider_id=reg.id,
                            mobilenumber=mobile,
                            dob=timezone.now().date(),
                            emailid=email,
                            country='India',
                            state='Karnataka',
                            city='Bangalore',
                            pincode='560001',
                            gender="",
                            weight="",
                            height="",
                            bmibefore="",
                            profilebefore="",
                            bmiafter="",
                            profileafter="",
                            bmibeforedate=timezone.now().date(),
                            bmiafterdate=timezone.now().date(),
                            intervaltime=0,
                            currentdate=timezone.now(),
                            status=1,
                            accesstype="Public",
                            device="web"
                        )
                    
                    sno+=1
                    print(f"step1: {sno}")
                    # -------------------------
                    # STUDENT PROFILE: update if exists, else create
                    # -------------------------\
                    print(reg.id)
                    checkstudent = StudentProfile.objects.filter(rider_id=reg).first()

                    if not checkstudent:
                         print(1)
                         StudentProfile.objects.create(
                            rider_id=reg,
                            id_college=college_obj,
                            usn=usn,
                            id_department=department_obj,
                            admitted_year=admitted_year,
                            semester=semester
                        )
                    else:
                        print(2)
                        checkstudent.rider_id = reg
                        checkstudent.id_college = college_obj
                        checkstudent.usn = usn
                        checkstudent.id_department = department_obj
                        checkstudent.admitted_year = admitted_year
                        checkstudent.semester = semester
                        checkstudent.save()


                    print(f"step2: {sno}")
                    challenge_id = insert_challenges_structure(college_obj, college_name)
                    print(f"mobile: {mobile}")
                    # Update college challenge_id if not set
                    if college_obj and not college_obj.challenge_id:
                        college_obj.challenge_id = challenge_id
                        college_obj.save()

                    # -------------------------
                    # MYCHALLENGES: only create if not exists
                    # -------------------------
                    reg.challengeid = challenge_id
                    reg.save()
                    message = f"Imported student {firstName} {lastName} (Rider ID {reg.id}) by {request.user.first_name}"
                    create_audit_log(
                        admin_user=request.user,
                        action='IMPORT_STUDENT',
                        details=message,
                        whichapp='campuslife'
                    )
                    challenge_id = college_obj.challenge_id if college_obj else None
                    if challenge_id:
                        Mychallenges.objects.get_or_create(
                            rider_id=reg.id,
                            challengeid=challenge_id,
                            defaults={
                                'favourite': 0,
                                'regvia': 0,
                                'target': 0,
                                'paymentmode': 'PromoCode',
                                'challengestatus': 0,
                                'joindate': timezone.now(),
                                'status': 1
                            }
                        )
                    
                                    

            return Response({
                'status': 'success',
                'message': f'Imported student(s)',
                'errors': errors
            })

        except Exception as e:
            return Response({'status': 'error', 'message': str(e)}, status=500)
        
    


import os
import pandas as pd
from datetime import datetime

from django.conf import settings
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import permissions
from rest_framework_simplejwt.authentication import JWTAuthentication

from accounts.models import Registrations
from accounts.models import Profile


class CheckImportExcelDataStudentAPIView(APIView):

    authentication_classes = [JWTAuthentication]
    permission_classes = [permissions.AllowAny]

    def post(self, request):

        file = request.FILES.get('file')

        if not file:
            return Response({
                "status": "error",
                "message": "File is required"
            }, status=400)

        try:

            # -----------------------------
            # READ FILE
            # -----------------------------
            if file.name.endswith('.xlsx'):
                df = pd.read_excel(file, engine='openpyxl')

            elif file.name.endswith('.xls'):
                df = pd.read_excel(file, engine='xlrd')

            elif file.name.endswith('.csv'):
                df = pd.read_csv(file)

            else:
                return Response({
                    "status": "error",
                    "message": "Unsupported file format"
                }, status=400)

            report_data = []

            # -----------------------------
            # LOOP EXCEL ROWS
            # -----------------------------
            for idx, row in df.iterrows():

                mobile = str(row.get('MobileNumber', '')).strip()

                reg_status = "Not Registered"
                profile_status = "Profile Missing"
                studentprofile_status = "Student Profile Missing"
                mychallenges_status = "My Challenges Missing"

                # -----------------------------
                # CHECK REGISTRATION
                # -----------------------------
                reg = Registrations.objects.filter(
                    mobilenumber=mobile,
                    regfrom='APTS',
                    whichapp='campuslife'
                ).first()

                if reg:

                    reg_status = "Registered"

                    # -----------------------------
                    # CHECK PROFILE
                    # -----------------------------
                    profile = Profile.objects.filter(
                        rider_id=reg.id
                    ).first()

                    if profile:
                        profile_status = "Profile Created"

                    # -----------------------------
                    # CHECK STUDENT PROFILE
                    # -----------------------------
                    studentprofile = StudentProfile.objects.filter(
                        rider_id=reg.id
                    ).first()

                    if studentprofile:
                        studentprofile_status = "Student Profile Created"

                    # -----------------------------
                    # CHECK MY CHALLENGES
                    # -----------------------------
                    mychallenge = Mychallenges.objects.filter(
                        rider_id=reg.id
                    ).first()

                    if mychallenge:
                        mychallenges_status = "My Challenges Created"
                # -----------------------------
                # APPEND ROW DATA
                # -----------------------------
                report_row = {
                    "USN": row.get(" USN"),
                    "Mobile": mobile,
                    "First Name": row.get("FirstName"),
                    "Last Name": row.get("LastName"),
                    "Email": row.get("EmailAddress"),
                    "University": row.get("University"),
                    "College Name": row.get("College"),
                    "Course Description": row.get("Branch"),
                    "AdmittedYear": row.get("AdmittedYear"),
                    "Semester": row.get("Semester"),
                    "Location": row.get("SubLocation"),
                    "District Name": row.get("DistrictName"),
                    "reg_status": reg_status,
                    "profile_status": profile_status,
                    "studentprofile_status": studentprofile_status,
                    "mychallenges_status": mychallenges_status
                }

                report_data.append(report_row)

            # -----------------------------
            # CREATE DATAFRAME
            # -----------------------------
            report_df = pd.DataFrame(report_data)

            # -----------------------------
            # CREATE DIRECTORY
            # -----------------------------
            folder_path = r"N:\vtc-capuslife\apts-backend\media\excel_update"

            os.makedirs(folder_path, exist_ok=True)

            # -----------------------------
            # FILE NAME
            # -----------------------------
            file_name = f"student_import_status_{datetime.now().strftime('%Y%m%d_%H%M%S')}.xlsx"

            file_path = os.path.join(folder_path, file_name)

            # -----------------------------
            # SAVE EXCEL
            # -----------------------------
            report_df.to_excel(file_path, index=False)

            # -----------------------------
            # RESPONSE
            # -----------------------------
            return Response({
                "status": "success",
                "message": "Excel processed successfully",
                "file_path": file_path
            })

        except Exception as e:

            return Response({
                "status": "error",
                "message": str(e)
            }, status=500)
class UpdateProfileStudentAPIView(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []

    @transaction.atomic
    def post(self, request):

        registrations = Registrations.objects.filter(
            regfrom='APTS',
            whichapp='campuslife',
            status=1
        )

        created_count = 0
        updated_count = 0

        for reg in registrations:

            profile = Profile.objects.filter(rider_id=reg.id).first()

            if profile:
                # Update only missing values
                profile.mobilenumber = profile.mobilenumber or reg.mobilenumber
                profile.emailid = profile.emailid or reg.emailid
                profile.country = profile.country or "India"
                profile.dob = profile.dob or timezone.now().date()
                profile.gender = profile.gender or ""
                profile.weight = profile.weight or ""
                profile.height = profile.height or ""
                profile.state = profile.state or ""
                profile.city = profile.city or ""
                profile.pincode = profile.pincode or ""

                profile.bmibeforedate = profile.bmibeforedate or timezone.now().date()
                profile.bmiafterdate = profile.bmiafterdate or timezone.now().date()

                profile.intervaltime = profile.intervaltime or 0
                profile.currentdate = timezone.now()
                profile.status = profile.status or 1
                profile.accesstype = profile.accesstype or "Public"
                profile.device = profile.device or "web"

                profile.save()
                updated_count += 1

            else:
                # Create new profile
                Profile.objects.create(
                    rider_id=reg.id,
                    mobilenumber=reg.mobilenumber,
                    emailid=reg.emailid,
                    country="India",
                    dob=timezone.now().date(),
                    gender="",
                    weight="",
                    height="",
                    state="",
                    city="",
                    pincode="",
                    bmibefore="",
                    profilebefore="",
                    bmiafter="",
                    profileafter="",
                    bmibeforedate=timezone.now().date(),
                    bmiafterdate=timezone.now().date(),
                    intervaltime=0,
                    currentdate=timezone.now(),
                    status=1,
                    accesstype="Public",
                    device="web"
                )

                created_count += 1

        return Response({
            "status": "success",
            "created_profiles": created_count,
            "updated_profiles": updated_count
        })
    

import pandas as pd
from django.db import transaction
from django.utils import timezone
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.permissions import AllowAny

class ImportExcelSheetChangeMobileStudentAPIView(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []

    @transaction.atomic
    def post(self, request):

        file = request.FILES.get('file')

        if not file:
            return Response({
                "status": "error",
                "message": "File is required"
            }, status=400)

        try:

            # =========================
            # READ EXCEL / CSV
            # =========================
            if file.name.endswith('.csv'):
                df = pd.read_csv(file)
            else:
                df = pd.read_excel(file)

            # remove column spaces
            df.columns = df.columns.str.strip()

            required_columns = ['candidate_email', 'candidate_mobile']

            for col in required_columns:
                if col not in df.columns:
                    return Response({
                        "status": "error",
                        "message": f"{col} column missing in Excel"
                    }, status=400)

            updated_count = 0
            created_count = 0

            # =========================
            # LOOP EXCEL ROWS
            # =========================
            for _, row in df.iterrows():

                email = str(row.get("candidate_email")).strip()
                mobile = str(row.get("candidate_mobile")).strip()

                if not email or not mobile:
                    continue

                # clean mobile
                mobile = ''.join(filter(str.isdigit, mobile))

                # =========================
                # CHECK EXISTING STUDENT
                # =========================
                student = Registrations.objects.filter(
                    emailid=email,
                    status=1,
                    whichapp='campuslife'
                ).first()

                if student:

                    rider_id = student.id

                    # update mobile
                    student.mobilenumber = mobile
                    student.save(update_fields=['mobilenumber'])

                    updated_count += 1

                else:

                    # =========================
                    # CREATE NEW STUDENT
                    # =========================
                    student = Registrations.objects.create(
                        rider_id=0,
                        regfrom='Agentica',
                        cenergy_id='0',
                        teamname='',
                        challengeid='',
                        teamid=0,
                        displayname=email,
                        firstname='',
                        lastname='',
                        country='India',
                        leaguemanager='',
                        countrycode='91',
                        mobilenumber=mobile,
                        organization='',
                        emailid=email,
                        location='',
                        option1='',
                        option2='',
                        registered_as='Student',
                        bcd='',
                        section='',
                        category='Student',
                        registered_type='Individual',
                        status=1,
                        createddate=timezone.now(),
                        updateddate=timezone.now(),
                        bibnumber='',
                        profileurl='',
                        usertype='Student',
                        stravaauthcode='',
                        whichapp='campuslife'
                    )

                    student.rider_id = student.id
                    student.save(update_fields=['rider_id'])

                    rider_id = student.id
                    created_count += 1

                print(rider_id)
                # =========================
                # AGENTICA TABLE
                # =========================
                agenta = Agentica2Registrations.objects.filter(
                    rider_id=rider_id
                ).first()

                if agenta:
                    print("rider_id -update",print(rider_id))     
                    agenta.team_id = row.get("team_id")
                    agenta.team_name = row.get("team_name")
                    agenta.candidate_role = row.get("candidate_role")
                    agenta.candidate_name = row.get("candidate_name")
                    agenta.candidate_email = email
                    agenta.candidate_mobile = mobile
                    agenta.gender = row.get("gender")
                    agenta.location = row.get("location")
                    agenta.user_type = row.get("user_type")
                    agenta.domain = row.get("domain")
                    agenta.course = row.get("course")
                    agenta.specialization = row.get("specialization")
                    agenta.course_type = row.get("course_type")
                    agenta.course_duration = row.get("course_duration")
                    agenta.class_grade = row.get("class_grade")
                    agenta.year_of_graduation = row.get("year_of_graduation")
                    agenta.organisation = row.get("organisation")
                    agenta.registration_time = row.get("registration_time")
                    agenta.differently_abled = row.get("differently_abled")
                    agenta.work_experience = row.get("work_experience")
                    agenta.reg_status = row.get("reg_status")
                    agenta.ref_code = row.get("ref_code")
                    agenta.resume = row.get("resume")
                    agenta.update_status = 1

                    agenta.save()

                else:
                    print("rider_id -create",print(rider_id))  
                    new_record = Agentica2Registrations.objects.create(
                        team_id=row.get("team_id"),
                        rider_id=rider_id,
                        team_name=row.get("team_name"),
                        candidate_role=row.get("candidate_role"),
                        candidate_name=row.get("candidate_name"),
                        candidate_email=email,
                        candidate_mobile=mobile,
                        gender=row.get("gender"),
                        location=row.get("location"),
                        user_type=row.get("user_type"),
                        domain=row.get("domain"),
                        course=row.get("course"),
                        specialization=row.get("specialization"),
                        course_type=row.get("course_type"),
                        course_duration=row.get("course_duration"),
                        class_grade=row.get("class_grade"),
                        year_of_graduation=row.get("year_of_graduation"),
                        organisation=row.get("organisation"),
                        registration_time=row.get("registration_time"),
                        differently_abled=row.get("differently_abled"),
                        work_experience=row.get("work_experience"),
                        reg_status=row.get("reg_status"),
                        ref_code=row.get("ref_code"),
                        resume=row.get("resume"),
                        update_status=1
                    )
                    print("Created Agentica ID:", new_record.id)

                # =========================
                # PROFILE TABLE
                # =========================
                profile = Profile.objects.filter(
                    rider_id=rider_id
                ).first()

                if profile:

                    profile.mobilenumber = mobile
                    profile.emailid = email
                    profile.save(update_fields=['mobilenumber', 'emailid'])

                else:

                    Profile.objects.create(
                        rider_id=rider_id,
                        mobilenumber=mobile,
                        dob=timezone.now().date(),
                        emailid=email,
                        country='India',
                        state='Karnataka',
                        city='Bangalore',
                        pincode='560001',
                        gender="",
                        weight="",
                        height="",
                        bmibefore="",
                        profilebefore="",
                        bmiafter="",
                        profileafter="",
                        bmibeforedate=timezone.now().date(),
                        bmiafterdate=timezone.now().date(),
                        intervaltime=0,
                        currentdate=timezone.now(),
                        status=1,
                        accesstype="Public",
                        device="web"
                    )


                # =========================
                # MYCHALLENGES TABLE
                # =========================
                challenge_ids = [
                    'SEFSIUCAMPUSMASTER',
                    'CAMPUSLIFEMASTER2024'
                ]

                for challenge in challenge_ids:

                    exists = Mychallenges.objects.filter(
                        rider_id=rider_id,
                        challengeid=challenge
                    ).exists()

                    if not exists:

                        Mychallenges.objects.create(
                            rider_id=rider_id,
                            challengeid=challenge,
                            joindate=timezone.now().date(),
                            favourite=0,
                            challengestatus=0,
                            regvia='Import',
                            target=0,
                            amount=0,
                            donationamount=0,
                            status=1
                        )


            return Response({
                "status": "success",
                "updated_records": updated_count,
                "created_records": created_count
            })

        except Exception as e:
            return Response({
                "status": "error",
                "message": str(e)
            }, status=500)
        



class DuplicateStudentDeleteAPIView(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []

    def delete(self, request, pk=None):
        try:
            with transaction.atomic():

                # 1️⃣ Find duplicate mobile numbers
                duplicate_mobiles = (
                    Registrations.objects
                    .filter(status=1, whichapp='campuslife',regFrom='APTS')
                    .values('mobilenumber')
                    .annotate(count=Count('id'))
                    .filter(count__gt=1)
                )

                total_deleted = 0

                for item in duplicate_mobiles:
                    mobile = item['mobilenumber']

                    # 2️⃣ Get records for that mobile (latest first)
                    records = Registrations.objects.filter(
                        mobilenumber=mobile,
                        status=1,
                        regFrom='APTS',
                        whichapp='campuslife'
                    ).order_by('-id')

                    # 3️⃣ Keep latest record
                    latest_record = records.first()

                    # 4️⃣ Remaining duplicates
                    duplicates = records.exclude(id=latest_record.id)

                    for reg in duplicates:
                        rider_id = reg.id

                        # Update Registrations
                        reg.status = 0
                        reg.save()

                        # Update Profile
                        Profile.objects.filter(rider_id=rider_id).update(status=0)

                        # Update StudentProfile
                        StudentProfile.objects.filter(rider_id=rider_id).update(is_deleted=True)

                        # Update MyChallenges
                        Mychallenges.objects.filter(rider_id=rider_id).update(status=0)


                        total_deleted += 1

                return Response({
                    "status": "success",
                    "msg": f"{total_deleted} duplicate student records deleted"
                })

        except Exception as e:
            return Response({
                "status": "error",
                "msg": str(e)
            })
        



class MentorStudentProfileDataTableAPIView(APIView):
    permission_classes = [permissions.IsAuthenticated]
    authentication_classes = [JWTAuthentication]

    def post(self, request):

        # ===============================
        # Pagination
        # ===============================
        page = int(request.data.get("page", 1))
        length = int(request.data.get("length", 10))

        # ===============================
        # Filters
        # ===============================
        search = request.data.get("search", '')
        from_date = request.data.get("from_date", '')
        to_date = request.data.get("to_date", '')
        id_university = request.data.get("id_university", '')
        id_college = request.data.get("id_college", '')
        id_department = request.data.get("id_department", '')
        semester = request.data.get("semester", '')
        admitted_year = request.data.get("admitted_year", '')
        id_role = request.data.get("id_role", '')

        rider_id = request.data.get("rider_id", '')
        mentor_status = request.data.get("mentor_status", '')
        order_by = request.data.get("order_by", '').lower()
        order_direction = request.data.get("order_direction", "desc").lower()
        id_adminuser  = request.data.get("id_adminuser", '')

        
        # ===============================
        # Base Query (OPTIMIZED)
        # ===============================
        queryset = StudentProfile.objects.filter(
            is_deleted=False
        ).select_related(
            "rider_id",
            "id_department",
            "id_department__id_college",
            "id_department__id_college__university_id",
            "id_college",
        )

        # ===============================================================
        # 🔍 SMART SEARCH
        # ===============================================================
        if search:
            search = search.strip()
            keywords = search.split()

            name_query = Q()
            for word in keywords:
                name_query &= (
                    Q(rider_id__firstname__icontains=word) |
                    Q(rider_id__lastname__icontains=word)
                )

            queryset = queryset.filter(
                name_query |
                Q(usn__icontains=search) |
                Q(id_department__department_name__icontains=search) |
                Q(id_department__id_college__college_name__icontains=search) |
                Q(id_department__id_college__university_id__name__icontains=search) |
                Q(rider_id__mobilenumber__icontains=search) |
                Q(rider_id__emailid__icontains=search)
            )

        # ===============================================================
        # 👨‍🏫 Mentor Filters
        # ===============================================================

        

        studentRole = AdminUsers.objects.get(id_adminuser=id_adminuser ,id_role=id_role)
        print()
        if  str(id_role) == "4" or studentRole == "4":  # Mentor
            queryset = queryset.filter(id_mentor=id_adminuser)
        else:    
            queryset = queryset.filter(id_mentor=id_adminuser)
       

        # ===============================================================
        # 🗓 Date Filters
        # ===============================================================
        if from_date:
            queryset = queryset.filter(created_at__date__gte=from_date)

        if to_date:
            queryset = queryset.filter(created_at__date__lte=to_date)

        # ===============================================================
        # 🎓 University / College / Department
        # ===============================================================
        if id_university:
            queryset = queryset.filter(
                Q(id_department__id_college__university_id=id_university) |
                Q(id_college__university_id=id_university)
            )

        if id_college:
            queryset = queryset.filter(
                Q(id_college=id_college) |
                Q(id_department__id_college=id_college)
            )

        if id_department:
            queryset = queryset.filter(id_department=id_department)

        if semester:
            queryset = queryset.filter(semester=semester)

        if admitted_year:
            queryset = queryset.filter(admitted_year=admitted_year)

        # ===============================================================
        # 🔥 ORDERING (FIXED)
        # ===============================================================
        ordering_fields = {
            "firstname": "rider_id__firstname"
        }

        if order_by in ordering_fields:
            sort_field = ordering_fields[order_by]
            print(sort_field)
            # NULL-safe ordering (important)
            if order_direction == "asc":
                queryset = queryset.order_by(
                    F(sort_field).asc(nulls_last=True)
                )
            else:
                queryset = queryset.order_by(
                    F(sort_field).desc(nulls_last=True)
                )
        else:
            queryset = queryset.order_by("-id")

        queryset = queryset.distinct()

        # ===============================================================
        # 📄 Pagination (AFTER ORDERING)
        # ===============================================================
        total = queryset.count()
        start = (page - 1) * length
        records = queryset[start:start + length]

        return Response({
            "status": "success",
            "total_records": total,
            "page": page,
            "data": StudentProfileSerializer(records, many=True).data
        })
    


class CreateUsnStudentAPIView(APIView):
    permission_classes = [permissions.IsAuthenticated]
    authentication_classes = [JWTAuthentication]

    def post(self, request):

        usn = request.data.get("usn")
        # ✅ required validation
        if not usn:
            return Response(
                {"status": "error", "message": "Usn Number is required"},
                status=400
            )

        # Get USN API URL from GeneralConfigure
        try:
            config = GeneralConfigure.objects.first()
            if not config or not config.usn_api:
                return Response(
                    {"status": "error", "message": "USN API configuration not found"},
                    status=500
                )
            usn_api_url = config.usn_api
        except Exception as e:
            return Response(
                {"status": "error", "message": "Error fetching configuration"},
                status=500
            )

        # Call external API — retry without SSL verify if cert check fails
  
        api_url = f"{usn_api_url}&usn={usn}"
        api_data = None
        last_error = None
        
        for verify_ssl in (True, False):
            try:
                import urllib3
                if not verify_ssl:
                    urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)
                response = requests.get(api_url, timeout=30, verify=verify_ssl)
                response.raise_for_status()
                api_data = response.json()
                print(api_data)
                break
            except requests.exceptions.SSLError as e:
                last_error = e
                continue  # retry without SSL verification
            except requests.RequestException as e:
                return Response(
                    {"status": "error", "message": f"Failed to fetch student data: {str(e)}"},
                    status=500
                )
            except json.JSONDecodeError:
                return Response(
                    {"status": "error", "message": "Invalid response from external API"},
                    status=500
                )

        if api_data is None:
            return Response(
                {"status": "error", "message": f"Failed to fetch student data: {str(last_error)}"},
                status=500
            )

        if not api_data.get("status") or not api_data.get("data"):
            return Response(
                {"status": "error", "message": "No student data found for the given USN"},
                status=404
            )
        print("hi-1")
        student_data = api_data["data"][0]
        print(student_data)
        name            = student_data.get("name", "").strip().title()
        mobile          = student_data.get("mobile", "").strip()
        email           = student_data.get("email", "").strip().lower()

        # Normalize known university city name variants before lookup
        UNIVERSITY_NAME_MAP = {
            "belgaum": "belagavi",
            "hubli":   "hubballi",
            "mysore":  "mysuru",
            "shimoga": "shivamogga",
            "bijapur": "vijayapura",
            "gulbarga":"kalaburagi",
            "bellary": "ballari",
            "bidar":   "bidar",
            "tumkur":  "tumakuru",
        }
        raw_university = student_data.get("university", "").strip()
        for old, new in UNIVERSITY_NAME_MAP.items():
            raw_university = raw_university.lower().replace(old, new)
        university_name = raw_university.title()

        college_name    = student_data.get("college", "").strip().title()
        branch_name     = student_data.get("branch", "").strip().title()
        
        # If branch is empty or null, use "Unallocated"
        if not branch_name:
            branch_name = "Unallocated"
        
        usn             = usn.strip().upper()
        admitted_year   = student_data.get("admittedyear", "0")
        semester        = student_data.get("semester", "0")
        location        = student_data.get("location", "").strip().title()
        district        = student_data.get("district", "").strip().title()

        # Split name into first and last
        name_parts = name.split()
        firstName = name_parts[0] if name_parts else ""
        lastName = " ".join(name_parts[1:]) if len(name_parts) > 1 else ""

        # Validate required fields from VTU API
        if not mobile or not email:
            return Response(
                {"status": "error", "message": "Mobile number and email are required from VTU API"},
                status=400
            )
        
        if not university_name:
            return Response(
                {"status": "error", "message": "University name is required in VTU API"},
                status=400
            )
        
        if not college_name:
            return Response(
                {"status": "error", "message": "College name is required in VTU API"},
                status=400
            )
        
        # Branch validation removed - empty branch will be set to "Unallocated"

        import re
        def normalize_name(s):
            """Lowercase, remove punctuation and extra spaces for fuzzy matching."""
            return re.sub(r'[^a-z0-9]', '', s.lower().strip())

        # 1️⃣ Check/Create University
        university = University.objects.filter(
            name__iexact=university_name, is_deleted=False
        ).first()
        if not university:
            norm_uni = normalize_name(university_name)
            print(f"[UNIVERSITY] iexact miss — searching via normalize: '{norm_uni}'")
            for u in University.objects.filter(is_deleted=False):
                if normalize_name(u.name) == norm_uni:
                    university = u
                    print(f"[UNIVERSITY] Matched via normalize: '{u.name}'")
                    break
        if not university:
            print(f"[UNIVERSITY] NOT FOUND — creating new: '{university_name}'")
            university = University.objects.create(name=university_name, whichapp='campuslife')
        print(f"[UNIVERSITY] id={university.pk} name={university.name}")

        # 2️⃣ Check/Create College under University
        college = College.objects.filter(
            college_name__iexact=college_name,
            university_id=university,
            is_deleted=False,
            is_active=True,
        ).first()
        if not college:
            norm_col = normalize_name(college_name)
            print(f"[COLLEGE] iexact miss — searching via normalize: '{norm_col}'")
            # search within same university first
            for c in College.objects.filter(university_id=university, is_deleted=False, is_active=True):
                if normalize_name(c.college_name) == norm_col:
                    college = c
                    print(f"[COLLEGE] Matched (same university): '{c.college_name}'")
                    break
        if not college:
            # fallback: search across ALL universities (handles duplicate universities)
            print(f"[COLLEGE] Searching across all universities")
            for c in College.objects.filter(is_deleted=False, is_active=True):
                if normalize_name(c.college_name) == norm_col:
                    college = c
                    print(f"[COLLEGE] Matched (different university_id={c.university_id_id}): '{c.college_name}'")
                    # update to correct university
                    if c.university_id != university:
                        print(f"[COLLEGE] Updating university_id from {c.university_id_id} to {university.pk}")
                        c.university_id = university
                        c.save(update_fields=['university_id'])
                    break
        if not college:
            print(f"[COLLEGE] NOT FOUND — creating new: '{college_name}'")
            college = College.objects.create(
                college_name=college_name,
                university_id=university,
                whichapp='campuslife',
            )
        print(f"[COLLEGE] id={college.id} name={college.college_name}")

        # ── Check for deleted colleges with same name → deactivate old Mychallenges ──
        norm_col = normalize_name(college_name)
        deleted_colleges = College.objects.filter(is_deleted=True)
        old_challenge_ids = []
        for dc in deleted_colleges:
            if normalize_name(dc.college_name) == norm_col and dc.challenge_id and dc.id != college.id:
                old_challenge_ids.append(dc.challenge_id)
                print(f"[COLLEGE] Found deleted college id={dc.id} challenge_id={dc.challenge_id}")
        # will deactivate Mychallenges after reg is resolved (rider_id needed)

        # 3️⃣ Check/Create Department under College
        department = Department.objects.filter(
            department_name__iexact=branch_name,
            id_college=college,
            is_deleted=False,
            is_active=True,
        ).first()
        if not department:
            norm_dept = normalize_name(branch_name)
            print(f"[DEPT] iexact miss — normalized search for: '{norm_dept}'")
            for d in Department.objects.filter(id_college=college, is_deleted=False):
                db_norm = normalize_name(d.department_name)
                print(f"[DEPT] comparing db='{db_norm}' vs incoming='{norm_dept}'")
                if db_norm == norm_dept:
                    department = d
                    print(f"[DEPT] Matched via normalize (same college): '{d.department_name}'")
                    break
        if not department:
            # fallback: search across all active colleges under same university
            print(f"[DEPT] Searching across all colleges in university_id={university.pk}")
            college_ids = College.objects.filter(
                university_id=university, is_deleted=False
            ).values_list('id', flat=True)
            norm_dept = normalize_name(branch_name)
            for d in Department.objects.filter(id_college__in=college_ids, is_deleted=False, is_active=True):
                if normalize_name(d.department_name) == norm_dept:
                    department = d
                    print(f"[DEPT] Matched via university-wide search: '{d.department_name}' in college_id={d.id_college_id}")
                    break
        if not department:
            print(f"[DEPT] NOT FOUND — creating new: '{branch_name}' for college_id={college.id}")
            try:
                department = Department.objects.create(
                    department_name=branch_name,
                    id_college=college,
                    whichapp='campuslife',
                )
                print(f"[DEPT] Created id={department.pk}")
            except Exception as dept_err:
                print(f"[DEPT] CREATE ERROR: {dept_err}")
                raise
        print(f"[DEPT] id={department.pk} name={department.department_name}")

        # Ensure the college has a challenge_id before registration creation
        challenge_id = college.challenge_id
        print(f"[CHALLENGE] challenge_id before: {challenge_id}")
        if not challenge_id:
            challenge_id = insert_challenges_structure(college, college_name)
            print(f"[CHALLENGE] created: {challenge_id}")
        print(f"[CHALLENGE] using: {challenge_id}")

        # =====================================================
        # 4️⃣ REGISTRATION — GET OR CREATE
        # =====================================================
        if firstName:
            firstName = firstName.strip().title()

        if lastName:
            lastName = lastName.strip().title()
        
        
        
        reg, created = Registrations.objects.get_or_create(
            mobilenumber=mobile,
            whichapp='campuslife',
            status=1,
            defaults={
                "rider_id": 0,
                "challengeid": challenge_id,
                "regfrom": 'APTS',
                "displayname": f"{firstName} {lastName}",
                "firstname": firstName,
                "lastname": lastName,
                "country": 'India',
                "countrycode": "91",
                "emailid": email,
                "location": location,
                "registered_as": 'student',
                "os": "web",
                "whichapp": "campuslife",
                "teamid": 0,
                "updateddate": timezone.now(),
                "createddate": timezone.now(),
            }
        )
        print("created")
        # ✅ if newly created → update rider_id
        if created:
            reg.rider_id = reg.id
            reg.save(update_fields=["rider_id"])

        # =====================================================
        # 🔥 IMPORTANT — UPDATE IF EXISTS
        # =====================================================
        if not created:
            update_fields = []

            if reg.challengeid != challenge_id:
                reg.challengeid = challenge_id
                update_fields.append("challengeid")

            if reg.regfrom != 'APTS':
                reg.regfrom = 'APTS'
                update_fields.append("regfrom")

            display_name = f"{firstName} {lastName}"
            if reg.displayname != display_name:
                reg.displayname = display_name
                update_fields.append("displayname")

            if reg.firstname != firstName:
                reg.firstname = firstName
                update_fields.append("firstname")

            if reg.lastname != lastName:
                reg.lastname = lastName
                update_fields.append("lastname")

            if reg.emailid != email:
                reg.emailid = email
                update_fields.append("emailid")

            if reg.location != location:
                reg.location = location
                update_fields.append("location")

            if update_fields:
                reg.updateddate = timezone.now()
                update_fields.append("updateddate")
                reg.save(update_fields=update_fields)
        # =====================================================
        # 5️⃣ PROFILE — UPDATE IF EXISTS, INSERT IF NOT
        # =====================================================
        profile = Profile.objects.filter(rider_id=reg.id).first()
        if profile:
            print(f"[PROFILE] EXISTS for rider_id={reg.id} — updating mobile/email/location")
            profile.mobilenumber = mobile
            profile.emailid      = email
            profile.state        = location
            profile.city         = district
            profile.currentdate  = timezone.now()
            profile.save(update_fields=["mobilenumber", "emailid", "state", "city", "currentdate"])
        else:
            print(f"[PROFILE] NOT FOUND for rider_id={reg.id} — inserting new profile")
            try:
                Profile.objects.create(
                    rider_id=reg.id,
                    mobilenumber=mobile,
                    emailid=email,
                    country='India',
                    dob=timezone.now().date(),
                    gender='',
                    weight='',
                    height='',
                    state=location,
                    city=district,
                    pincode='',
                    bmibefore='',
                    profilebefore='',
                    bmiafter='',
                    profileafter='',
                    bmibeforedate=timezone.now().date(),
                    bmiafterdate=timezone.now().date(),
                    intervaltime=0,
                    currentdate=timezone.now(),
                    status=1,
                    accesstype="Public",
                    device="web",
                )
   
            except Exception as profile_err:
                print(f"[PROFILE] ERROR inserting profile for rider_id={reg.id}: {profile_err}")
                raise
     
        # =====================================================
        # 6️⃣ STUDENT PROFILE — ENSURE EXISTS
        # =====================================================
        print(f"[STUDENT] updating rider_id={reg.id} college={college.id} dept={department.pk} usn={usn} year={admitted_year} sem={semester}")
        StudentProfile.objects.update_or_create(
            rider_id=reg,
            defaults={
                "id_college": college,
                "id_department": department,
                "usn": usn,
                "admitted_year": int(admitted_year) if admitted_year else None,
                "semester": int(semester) if semester else None,
            }
        )
        print(f"[STUDENT] done")

        # =====================================================
        # 7️⃣ MYCHALLENGES — ENSURE CURRENT, DEACTIVATE OLD
        # =====================================================

        if challenge_id:
            # First, deactivate ALL existing APTSCLG* challenges EXCEPT the current one
            Mychallenges.objects.filter(
                rider_id=reg.id,
                challengeid__startswith='APTSCLG',
                status=1
            ).exclude(
                challengeid=challenge_id
            ).update(status=0)
            print(f"[MYCHALLENGES] Deactivated old APTSCLG challenges (except {challenge_id}) for rider_id={reg.id}")

            # Check if current challenge already exists
            existing_challenge = Mychallenges.objects.filter(
                rider_id=reg.id,
                challengeid=challenge_id
            ).first()
            
            if existing_challenge:
                # Update existing record to status=1
                if existing_challenge.status != 1:
                    existing_challenge.status = 1
                    existing_challenge.save(update_fields=['status'])
                    print(f"[MYCHALLENGES] Reactivated existing challenge: {challenge_id} for rider_id={reg.id}")
                else:
                    print(f"[MYCHALLENGES] Challenge already active: {challenge_id} for rider_id={reg.id}")
            else:
                # Create new challenge record
                Mychallenges.objects.create(
                    rider_id=reg.id,
                    challengeid=challenge_id,
                    favourite=0,
                    regvia=0,
                    target=0,
                    paymentmode='PromoCode',
                    challengestatus=0,
                    joindate=timezone.now(),
                    status=1
                )
                print(f"[MYCHALLENGES] Created new challenge: {challenge_id} for rider_id={reg.id}")

        # =====================================================
        # 8️⃣ AUDIT LOG
        # =====================================================
        action_text = " created successfully" if created else " already exists"

        message = f"Admin {action_text} student {firstName} {lastName} (Rider ID: {reg.id}) via USN API"

        create_audit_log(
            admin_user=request.user,
            action="CREATE_STUDENT_USN",
            details=message,
            whichapp='campuslife'
        )

        return Response({
            "status": "success",
            "message": f"Student {action_text}",
            "rider_id": reg.id,
            "data": student_data
        })



import pandas as pd
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import permissions
from rest_framework.parsers import MultiPartParser, FormParser
from django.db import transaction

class ImportUsnStudentAPIView(APIView):
    permission_classes = [permissions.IsAuthenticated]
    authentication_classes = [JWTAuthentication]
    parser_classes = (MultiPartParser, FormParser)

    def post(self, request):
        file = request.FILES.get('file')
        if not file:
            return Response({"status": "error", "message": "Excel file is required"}, status=400)

        try:
            df = pd.read_excel(file)
        except Exception as e:
            return Response({"status": "error", "message": f"Invalid Excel file: {str(e)}"}, status=400)

        # Check if first column is "USN Number"
        if df.columns[0] != "USN Number":
            return Response({
                "status": "error", 
                "message": "Column 'USN Number' must be in the first column. Please ensure the first column header is exactly 'USN Number'."
            }, status=400)

        # Limit check for safety
        if len(df) > 500:
            return Response({"status": "error", "message": "Maximum 500 records allowed per import"}, status=400)

        success_count = 0
        created_count = 0
        updated_count = 0
        failed        = []   # error during processing
        created_list  = []   # records newly created
        updated_list  = []   # records updated

        # Get config once for all rows
        config = GeneralConfigure.objects.first()
        if not config or not config.usn_api:
            return Response({"status": "error", "message": "USN API configuration not found"}, status=500)

        import re, urllib3
        from django.db import connection

        UNIVERSITY_NAME_MAP = {
            "belgaum": "belagavi",
            "hubli":   "hubballi",
            "mysore":  "mysuru",
            "shimoga": "shivamogga",
            "bijapur": "vijayapura",
            "gulbarga":"kalaburagi",
            "bellary": "ballari",
            "tumkur":  "tumakuru",
        }

        def normalize_name(s):
            return re.sub(r'[^a-z0-9]', '', s.lower().strip())

        # Cache for universities, colleges, departments to reduce DB queries
        university_cache = {}
        college_cache = {}
        department_cache = {}

        for index, row in df.iterrows():
            # Close old connections to prevent connection pool exhaustion
            if index % 50 == 0:
                connection.close()
            usn = str(row.get("USN Number", "")).strip()
            if not usn or usn == "nan":
                failed.append({"row": index + 2, "usn": usn or "N/A", "error": "Invalid USN"})
                continue

            try:
                with transaction.atomic():
                    # ── Call VTU API with SSL fallback ──
                    api_url = f"{config.usn_api}&usn={usn.upper()}"
                    api_data = None
                    
                    for verify_ssl in (True, False):
                        try:
                            if not verify_ssl:
                                urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)
                            resp = requests.get(api_url, timeout=15, verify=verify_ssl)
                            resp.raise_for_status()
                            api_data = resp.json()
                            break
                        except requests.exceptions.SSLError:
                            continue
                        except requests.exceptions.Timeout:
                            raise Exception("API timeout")
                        except Exception as e:
                            raise e

                    if not api_data or not api_data.get("status") or not api_data.get("data"):
                        failed.append({"row": index + 2, "usn": usn, "error": "Unknown (Failed to add)"})
                        continue

                    student_data   = api_data["data"][0]
                    name           = student_data.get("name", "").strip().title()
                    mobile         = student_data.get("mobile", "").strip()
                    email          = student_data.get("email", "").strip().lower()
                    raw_university = student_data.get("university", "").strip()
                    
                    for old, new in UNIVERSITY_NAME_MAP.items():
                        raw_university = raw_university.lower().replace(old, new)
                    
                    university_name= raw_university.title()
                    college_name   = student_data.get("college", "").strip().title()
                    branch_name    = student_data.get("branch", "").strip().title()
                    
                
                    if not branch_name:
                        branch_name = "Unallocated"
                    
                    usn            = usn.strip().upper()
                    admitted_year  = student_data.get("admittedyear", "0")
                    semester       = student_data.get("semester", "0")
                    location       = student_data.get("location", "").strip().title()
                    district       = student_data.get("district", "").strip().title()

                    name_parts = name.split()
                    firstName = name_parts[0] if name_parts else ""
                    lastName  = " ".join(name_parts[1:]) if len(name_parts) > 1 else ""

                    # Validate required fields from VTU API with specific error messages
                    if not mobile or not email:
                        failed.append({"row": index + 2, "usn": usn, "error": "Mobile and email required from VTU API"})
                        continue
                    
                    if not university_name:
                        failed.append({"row": index + 2, "usn": usn, "error": "University name is required in VTU API"})
                        continue
                    
                    if not college_name:
                        failed.append({"row": index + 2, "usn": usn, "error": "College name is required in VTU API"})
                        continue
                    
               

                    # 1️⃣ University (with caching)
                    cache_key_uni = normalize_name(university_name)
                    if cache_key_uni in university_cache:
                        university = university_cache[cache_key_uni]
                    else:
                        university = University.objects.filter(name__iexact=university_name, is_deleted=False).first()
                        if not university:
                            norm_uni = normalize_name(university_name)
                            for u in University.objects.filter(is_deleted=False):
                                if normalize_name(u.name) == norm_uni:
                                    university = u
                                    break
                        if not university:
                            university = University.objects.create(name=university_name, whichapp='campuslife')
                        university_cache[cache_key_uni] = university

                    # 2️⃣ College (with caching)
                    cache_key_col = f"{normalize_name(college_name)}_{university.id_university}"
                    if cache_key_col in college_cache:
                        college = college_cache[cache_key_col]
                    else:
                        norm_col = normalize_name(college_name)
                        college = College.objects.filter(college_name__iexact=college_name, university_id=university, is_deleted=False, is_active=True).first()
                        if not college:
                            for c in College.objects.filter(university_id=university, is_deleted=False, is_active=True):
                                if normalize_name(c.college_name) == norm_col:
                                    college = c
                                    break
                        if not college:
                            for c in College.objects.filter(is_deleted=False, is_active=True):
                                if normalize_name(c.college_name) == norm_col:
                                    college = c
                                    if c.university_id != university:
                                        c.university_id = university
                                        c.save(update_fields=['university_id'])
                                    break
                        if not college:
                            college = College.objects.create(college_name=college_name, university_id=university, whichapp='campuslife')
                        college_cache[cache_key_col] = college

                    # 3️⃣ Department (with caching)
                    cache_key_dept = f"{normalize_name(branch_name)}_{college.id}"
                    if cache_key_dept in department_cache:
                        department = department_cache[cache_key_dept]
                    else:
                        norm_dept = normalize_name(branch_name)
                        department = Department.objects.filter(department_name__iexact=branch_name, id_college=college, is_deleted=False, is_active=True).first()
                        if not department:
                            for d in Department.objects.filter(id_college=college, is_deleted=False):
                                if normalize_name(d.department_name) == norm_dept:
                                    department = d
                                    break
                        if not department:
                            college_ids = College.objects.filter(university_id=university, is_deleted=False).values_list('id', flat=True)
                            for d in Department.objects.filter(id_college__in=college_ids, is_deleted=False, is_active=True):
                                if normalize_name(d.department_name) == norm_dept:
                                    department = d
                                    break
                        if not department:
                            department = Department.objects.create(department_name=branch_name, id_college=college, whichapp='campuslife')
                        department_cache[cache_key_dept] = department

                    # 4️⃣ Challenge ID
                    challenge_id = college.challenge_id
                    if not challenge_id:
                        challenge_id = insert_challenges_structure(college, college_name)

                    # 5️⃣ Registration
                    firstName = firstName.strip().title()
                    lastName  = lastName.strip().title()
                    reg, reg_created = Registrations.objects.get_or_create(
                        mobilenumber=mobile, whichapp='campuslife', status=1,
                        defaults={
                            "rider_id": 0, "challengeid": challenge_id, "regfrom": 'APTS',
                            "displayname": f"{firstName} {lastName}", "firstname": firstName,
                            "lastname": lastName, "country": 'India', "countrycode": "91",
                            "emailid": email, "location": location, "registered_as": 'student',
                            "os": "web", "whichapp": "campuslife", "teamid": 0,
                            "updateddate": timezone.now(), "createddate": timezone.now(),
                        }
                    )
                    if reg_created:
                        reg.rider_id = reg.id
                        reg.save(update_fields=["rider_id"])
                    else:
                        update_fields = []
                        for field, val in [("challengeid", challenge_id), ("regfrom", 'APTS'),
                                           ("displayname", f"{firstName} {lastName}"),
                                           ("firstname", firstName), ("lastname", lastName),
                                           ("emailid", email), ("location", location)]:
                            if getattr(reg, field) != val:
                                setattr(reg, field, val)
                                update_fields.append(field)
                        if update_fields:
                            reg.updateddate = timezone.now()
                            update_fields.append("updateddate")
                            reg.save(update_fields=update_fields)

                    # 6️⃣ Profile
                    profile = Profile.objects.filter(rider_id=reg.id).first()
                    if profile:
                        profile.mobilenumber = mobile
                        profile.emailid      = email
                        profile.state        = location
                        profile.city         = district
                        profile.currentdate  = timezone.now()
                        profile.save(update_fields=["mobilenumber", "emailid", "state", "city", "currentdate"])
                    else:
                        Profile.objects.create(
                            rider_id=reg.id, mobilenumber=mobile, emailid=email,
                            country='India', dob=timezone.now().date(), gender='',
                            weight='', height='', state=location, city=district,
                            pincode='', bmibefore='', profilebefore='', bmiafter='',
                            profileafter='', bmibeforedate=timezone.now().date(),
                            bmiafterdate=timezone.now().date(), intervaltime=0,
                            currentdate=timezone.now(), status=1, accesstype="Public", device="web",
                        )

                    # 7️⃣ Student Profile
                    StudentProfile.objects.update_or_create(
                        rider_id=reg,
                        defaults={
                            "id_college": college, "id_department": department, "usn": usn,
                            "admitted_year": int(admitted_year) if admitted_year else None,
                            "semester": int(semester) if semester else None,
                        }
                    )

                    # 8️⃣ Mychallenges - Deactivate all old EXCEPT current, then activate current
                    if challenge_id:
                        # First, deactivate ALL existing APTSCLG* challenges EXCEPT the current one
                        Mychallenges.objects.filter(
                            rider_id=reg.id,
                            challengeid__startswith='APTSCLG',
                            status=1
                        ).exclude(
                            challengeid=challenge_id
                        ).update(status=0)
                        
                        # Check if current challenge already exists
                        existing_challenge = Mychallenges.objects.filter(
                            rider_id=reg.id,
                            challengeid=challenge_id
                        ).first()
                        
                        if existing_challenge:
                            # Update existing record to status=1
                            if existing_challenge.status != 1:
                                existing_challenge.status = 1
                                existing_challenge.save(update_fields=['status'])
                        else:
                            # Create new challenge record
                            Mychallenges.objects.create(
                                rider_id=reg.id,
                                challengeid=challenge_id,
                                favourite=0,
                                regvia=0,
                                target=0,
                                paymentmode='PromoCode',
                                challengestatus=0,
                                joindate=timezone.now(),
                                status=1
                            )

                    success_count += 1
                    if reg_created:
                        created_count += 1
                        created_list.append({"row": index + 2, "usn": usn, "name": name, "mobile": mobile, "college": college_name})
                    else:
                        updated_count += 1
                        updated_list.append({"row": index + 2, "usn": usn, "name": name, "mobile": mobile, "college": college_name})

            except Exception as e:
                failed.append({"row": index + 2, "usn": usn, "error": str(e)[:200]})  # Limit error message length
                continue

        return Response({
            "status": "success",
            "message": "Import completed",
            "total":         len(df),
            "success":       success_count,
            "created":       created_count,
            "updated":       updated_count,
            "created_list":  created_list,
            "updated_list":  updated_list,
            "failed_count":  len(failed),
            "failed":        failed,
        })



class updatecapslockusnAPIView(APIView):
    permission_classes = [permissions.AllowAny]   
    @transaction.atomic
    def post(self, request):
        try:
            # 🔹 Update only if not already uppercase
            updated_count = StudentProfile.objects.exclude(
                usn=Upper('usn')
            ).update(
                usn=Upper('usn')
            )

            return Response({
                "status": "success",
                "message": "USN converted to uppercase successfully",
                "updated_count": updated_count
            }, status=200)

        except Exception as e:
            return Response({
                "status": "error",
                "message": str(e)
            }, status=500)


# ---------------------------------------------------------------
# Collect Email Contact Import — lookup from apts_students + registrations
# ---------------------------------------------------------------
class ImportCollectEmailContactimportAPIView(APIView):
    authentication_classes = []
    permission_classes = [permissions.AllowAny]

    def post(self, request):
        file = request.FILES.get("file")
        if not file:
            return Response({"status": "error", "message": "File is required"}, status=400)

        try:
            if file.name.endswith(".csv"):
                df = pd.read_csv(file)
            elif file.name.endswith((".xls", ".xlsx")):
                df = pd.read_excel(file)
            else:
                return Response({"status": "error", "message": "Invalid file format"}, status=400)

            df.columns = df.columns.astype(str).str.strip()
            email_col = df.columns[0]  # "Unique Email IDs" is first column

            results = []

            for _, row in df.iterrows():
                email = str(row[email_col]).strip().lower()
                if not email or email == "nan":
                    continue

                # SELECT apts_students.* FROM apts_students
                # LEFT JOIN registrations ON apts_students.rider_id = registrations.id
                # WHERE registrations.emailID = email
                student = StudentProfile.objects.select_related(
                    "rider_id", "id_college", "id_department"
                ).filter(
                    rider_id__emailid__iexact=email,
                    is_deleted=False
                ).first()

                if student and student.rider_id:
                    reg = student.rider_id
                    college_obj = student.id_college
                    college_name = college_obj.college_name if college_obj else ""
                    phone = str(reg.mobilenumber) if reg.mobilenumber else ""

                    # Lookup College Coordinator from apts_admins (id_role=6, id_college=student's college)
                    coordinator_name = ""
                    coordinator_phone = ""
                    if college_obj:
                        coordinator = AdminUsers.objects.filter(
                            id_role=6,
                            id_college=college_obj,
                            is_deleted=False,
                            is_active=True
                        ).first()
                        if coordinator:
                            coordinator_name = f"{coordinator.first_name} {coordinator.last_name}".strip()
                            coordinator_phone = str(coordinator.mobile) if coordinator.mobile else ""

                    results.append({
                        "Unique Email IDs": email,
                        "Phone Number": phone,
                        "College": college_name,
                        "College Coordinator": coordinator_name or "Not Assigned",
                        "Contact of College Coordinator": coordinator_phone
                    })
                else:
                    results.append({
                        "Unique Email IDs": email,
                        "Phone Number": "",
                        "College": "",
                        "College Coordinator": "Not Found",
                        "Contact of College Coordinator": ""
                    })

            if not results:
                return Response({"status": "error", "message": "No valid emails found in file"}, status=400)

            out_df = pd.DataFrame(results, columns=[
                "Unique Email IDs",
                "Phone Number",
                "College",
                "College Coordinator",
                "Contact of College Coordinator"
            ])

            from django.conf import settings
            import os
            from datetime import datetime

            filename = f"college_coordinator_export_{datetime.now().strftime('%Y%m%d%H%M%S')}.xlsx"
            save_dir = os.path.join(settings.MEDIA_ROOT, "excel_update")
            os.makedirs(save_dir, exist_ok=True)
            save_path = os.path.join(save_dir, filename)
            out_df.to_excel(save_path, index=False)

            file_url = f"{settings.MEDIA_URL}excel_update/{filename}"

            return Response({
                "status": "success",
                "message": f"Processed {len(results)} records",
                "total": len(results),
                "found": sum(1 for r in results if r["College Coordinator"] != "Not Found"),
                "not_found": sum(1 for r in results if r["College Coordinator"] == "Not Found"),
                "file_url": file_url,
                "filename": filename
            })

        except Exception as e:
            return Response({"status": "error", "message": str(e)}, status=500)



# ---------------------------------------------------------------
# Collect Email Contact Import — lookup from apts_students + registrations
# ---------------------------------------------------------------
class updatestudentimportusnexcelsheetAPIView(APIView):
    authentication_classes = []
    permission_classes = [permissions.AllowAny]

    def post(self, request):
        file = request.FILES.get("file")
        if not file:
            return Response({"status": "error", "message": "File is required"}, status=400)

        try:
            if file.name.endswith(".csv"):
                df = pd.read_csv(file)
            elif file.name.endswith((".xls", ".xlsx")):
                df = pd.read_excel(file)
            else:
                return Response({"status": "error", "message": "Invalid file format"}, status=400)

            df.columns = df.columns.astype(str).str.strip()
            email_col = df.columns[0]  # "Unique Email IDs" is first column

            results = []

            for _, row in df.iterrows():
                email = str(row[email_col]).strip().lower()
                if not email or email == "nan":
                    continue

                # SELECT apts_students.* FROM apts_students
                # LEFT JOIN registrations ON apts_students.rider_id = registrations.id
                # WHERE registrations.emailID = email
                student = StudentProfile.objects.select_related(
                    "rider_id", "id_college", "id_department"
                ).filter(
                    rider_id__emailid__iexact=email,
                    is_deleted=False
                ).first()

                if student and student.rider_id:
                    reg = student.rider_id
                    college_obj = student.id_college
                    college_name = college_obj.college_name if college_obj else ""
                    phone = str(reg.mobilenumber) if reg.mobilenumber else ""

                    # Lookup College Coordinator from apts_admins (id_role=6, id_college=student's college)
                    coordinator_name = ""
                    coordinator_phone = ""
                    if college_obj:
                        coordinator = AdminUsers.objects.filter(
                            id_role=6,
                            id_college=college_obj,
                            is_deleted=False,
                            is_active=True
                        ).first()
                        if coordinator:
                            coordinator_name = f"{coordinator.first_name} {coordinator.last_name}".strip()
                            coordinator_phone = str(coordinator.mobile) if coordinator.mobile else ""

                    results.append({
                        "Unique Email IDs": email,
                        "Phone Number": phone,
                        "College": college_name,
                        "College Coordinator": coordinator_name or "Not Assigned",
                        "Contact of College Coordinator": coordinator_phone
                    })
                else:
                    results.append({
                        "Unique Email IDs": email,
                        "Phone Number": "",
                        "College": "",
                        "College Coordinator": "Not Found",
                        "Contact of College Coordinator": ""
                    })

            if not results:
                return Response({"status": "error", "message": "No valid emails found in file"}, status=400)

            out_df = pd.DataFrame(results, columns=[
                "Unique Email IDs",
                "Phone Number",
                "College",
                "College Coordinator",
                "Contact of College Coordinator"
            ])

            from django.conf import settings
            import os
            from datetime import datetime

            filename = f"college_coordinator_export_{datetime.now().strftime('%Y%m%d%H%M%S')}.xlsx"
            save_dir = os.path.join(settings.MEDIA_ROOT, "excel_update")
            os.makedirs(save_dir, exist_ok=True)
            save_path = os.path.join(save_dir, filename)
            out_df.to_excel(save_path, index=False)

            file_url = f"{settings.MEDIA_URL}excel_update/{filename}"

            return Response({
                "status": "success",
                "message": f"Processed {len(results)} records",
                "total": len(results),
                "found": sum(1 for r in results if r["College Coordinator"] != "Not Found"),
                "not_found": sum(1 for r in results if r["College Coordinator"] == "Not Found"),
                "file_url": file_url,
                "filename": filename
            })

        except Exception as e:
            return Response({"status": "error", "message": str(e)}, status=500)


# ---------------------------------------------------------------
# Update Student Email/Mobile from Excel by USN
# ---------------------------------------------------------------
# Update Student Email/Mobile from Excel by USN — with output Excel
# ---------------------------------------------------------------
class updatestudentimportusnexcelsheetAPIView(APIView):
    authentication_classes = []
    permission_classes = [permissions.AllowAny]

    def post(self, request):
        file = request.FILES.get("file")
        if not file:
            return Response({"status": "error", "message": "File is required"}, status=400)

        try:
            if file.name.endswith(".csv"):
                df = pd.read_csv(file)
            elif file.name.endswith((".xls", ".xlsx")):
                df = pd.read_excel(file)
            else:
                return Response({"status": "error", "message": "Invalid file format"}, status=400)

            df.columns = df.columns.astype(str).str.strip()

            if "USN Number" not in df.columns:
                return Response({
                    "status": "error",
                    "message": "Missing required column: 'USN Number'"
                }, status=400)

            updated = 0
            skipped = 0
            results = []

            for idx, row in df.iterrows():
                row_no = idx + 2

                timestamp   = str(row.get("Timestamp", "")).strip()
                usn         = str(row.get("USN Number", "")).strip()
                name        = str(row.get("Name", "")).strip()
                mobile      = str(row.get("Mobile", "")).strip()
                new_email   = str(row.get("Updated Email ID", "")).strip().lower()
                role        = str(row.get("Role (Student or Mentor or Coordinator)", "")).strip()

                if not usn or usn == "nan":
                    skipped += 1
                    results.append({
                        "Timestamp": timestamp, "USN Number": usn, "Name": name,
                        "Mobile": mobile, "Updated Email ID": new_email,
                        "Role (Student or Mentor or Coordinator)": role,
                        "Rider ID": "", "Status": "Skipped - Empty USN"
                    })
                    continue

                student = StudentProfile.objects.select_related("rider_id").filter(
                    usn__iexact=usn,
                    is_deleted=False
                ).first()

                if not student or not student.rider_id:
                    skipped += 1
                    results.append({
                        "Timestamp": timestamp, "USN Number": usn, "Name": name,
                        "Mobile": mobile, "Updated Email ID": new_email,
                        "Role (Student or Mentor or Coordinator)": role,
                        "Rider ID": "", "Status": "Not Found"
                    })
                    continue

                reg = student.rider_id
                rider_id = reg.id

                update_reg = {}
                if new_email and new_email != "nan":
                    update_reg["emailid"] = new_email
                if mobile and mobile != "nan":
                    update_reg["mobilenumber"] = mobile

                if update_reg:
                    Registrations.objects.filter(id=rider_id).update(**update_reg)
                    Profile.objects.filter(rider_id=rider_id).update(**update_reg)

                updated += 1
                results.append({
                    "Timestamp": timestamp, "USN Number": usn, "Name": name,
                    "Mobile": mobile, "Updated Email ID": new_email,
                    "Role (Student or Mentor or Coordinator)": role,
                    "Rider ID": rider_id, "Status": "Updated"
                })

            # Save output Excel
            from django.conf import settings
            import os
            from datetime import datetime as dt

            out_df = pd.DataFrame(results, columns=[
                "Timestamp", "USN Number", "Name", "Mobile",
                "Updated Email ID", "Role (Student or Mentor or Coordinator)",
                "Rider ID", "Status"
            ])

            filename = f"usn_update_result_{dt.now().strftime('%Y%m%d%H%M%S')}.xlsx"
            save_dir = os.path.join(settings.MEDIA_ROOT, "excel_update")
            os.makedirs(save_dir, exist_ok=True)
            save_path = os.path.join(save_dir, filename)
            out_df.to_excel(save_path, index=False)

            file_url = f"{settings.MEDIA_URL}excel_update/{filename}"

            return Response({
                "status": "success",
                "message": "Processed successfully",
                "updated": updated,
                "skipped": skipped,
                "total": len(results),
                "file_url": file_url,
                "filename": filename
            })

        except Exception as e:
            return Response({"status": "error", "message": str(e)}, status=500)


# ---------------------------------------------------------------
# Fix Mychallenges — deactivate status for deleted college challenges
# ---------------------------------------------------------------
class FixDeletedCollegeMychallengesAPIView(APIView):
    authentication_classes = []
    permission_classes = [permissions.AllowAny]

    def post(self, request):
        try:
            with connection.cursor() as cursor:
                cursor.execute("""
                    UPDATE mychallenges mc
                    JOIN apts_colleges ac ON mc.challengeID = ac.challenge_id
                    SET mc.status = 0
                    WHERE ac.is_deleted = 1
                    AND mc.challengeID LIKE '%APTSCLG%'
                    AND mc.status = 1
                """)
                affected = cursor.rowcount

            return Response({
                "status": "success",
                "message": f"Deactivated {affected} mychallenges record(s) for deleted colleges",
                "affected_rows": affected
            })
        except Exception as e:
            return Response({"status": "error", "message": str(e)}, status=500)

class DuplicateStudentDeleteAPIView(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []

    def delete(self, request, pk=None):
        try:
            with transaction.atomic():

                # 1️⃣ Find duplicate mobile numbers
                duplicate_mobiles = (
                    Registrations.objects
                    .filter(status=1, whichapp='campuslife',regFrom='APTS')
                    .values('mobilenumber')
                    .annotate(count=Count('id'))
                    .filter(count__gt=1)
                )

                total_deleted = 0

                for item in duplicate_mobiles:
                    mobile = item['mobilenumber']

                    # 2️⃣ Get records for that mobile (latest first)
                    records = Registrations.objects.filter(
                        mobilenumber=mobile,
                        status=1,
                        regFrom='APTS',
                        whichapp='campuslife'
                    ).order_by('-id')

                    # 3️⃣ Keep latest record
                    latest_record = records.first()

                    # 4️⃣ Remaining duplicates
                    duplicates = records.exclude(id=latest_record.id)

                    for reg in duplicates:
                        rider_id = reg.id

                        # Update Registrations
                        reg.status = 0
                        reg.save()

                        # Update Profile
                        Profile.objects.filter(rider_id=rider_id).update(status=0)

                        # Update StudentProfile
                        StudentProfile.objects.filter(rider_id=rider_id).update(is_deleted=True)

                        # Update MyChallenges
                        Mychallenges.objects.filter(rider_id=rider_id).update(status=0)


                        total_deleted += 1

                return Response({
                    "status": "success",
                    "msg": f"{total_deleted} duplicate student records deleted"
                })

        except Exception as e:
            return Response({
                "status": "error",
                "msg": str(e)
            })
        