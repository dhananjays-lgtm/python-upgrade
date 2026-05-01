from college.serializers import CollegeSerializer
from department.serializers import DepartmentSerializer
from accounts.serializers import StudentProfileSerializer
from rest_framework.views import APIView
from rest_framework.response import Response
from django.utils import timezone
from django.db import connection,transaction
from django.db.models import Q
import pandas as pd
from accounts.models import AdminUsers, AssignStudentMentor, StudentProfile
from college.models import College
from department.models import Department
from university.models import University
from college.collegetiles_view import insert_challenges_structure
import random
import string
from rest_framework import permissions, status
from accounts.utils.audit_logs import create_audit_log

class CreateAssignStudentAPIView(APIView):
    permission_classes = []
    authentication_classes = []

    @transaction.atomic
    def post(self, request):
        """
        Expects:
        {
          "id_adminuser": 1,
          "id_student": [1,2,3]    # or single int 1
        }
        """
        id_adminuser = request.data.get("id_adminuser")
        id_student = request.data.get("id_student")

        if not id_adminuser or id_student is None:
            return Response({"status": "error", "message": "Required fields missing (id_adminuser, id_student)"},
                            status=status.HTTP_400_BAD_REQUEST)

        # validate mentor
        try:
            mentor = AdminUsers.objects.get(id_adminuser=id_adminuser)
        except AdminUsers.DoesNotExist:
            return Response({"status": "error", "message": "Invalid mentor ID"}, status=status.HTTP_404_NOT_FOUND)

        # normalize students into list
        student_ids = id_student if isinstance(id_student, (list, tuple)) else [id_student]

        created = []
        skipped = []
        errors = []

        now = timezone.now()

        for sid in student_ids:
            try:
                student = StudentProfile.objects.get(id=sid, is_deleted=False)
            except StudentProfile.DoesNotExist:
                skipped.append({"id_student": sid, "reason": "student_not_found"})
                continue

            # If you want to prevent duplicate assignment rows, check:
            existing = AssignStudentMentor.objects.filter(id_adminuser=mentor, id_student=student, is_deleted=False).first()
            if existing:
                skipped.append({"id_student": sid, "reason": "already_assigned", "id_assign_mentor": existing.id_assign_mentor})
                # But still update student.id_mentor in case it's not set
                if student.id_mentor != mentor.id_adminuser:
                    student.id_mentor = mentor.id_adminuser
                    student.save(update_fields=["id_mentor", "updated_at"] if hasattr(student, "updated_at") else ["id_mentor"])
                continue

            # create assignment
            try:
                assign = AssignStudentMentor.objects.create(
                    id_adminuser=mentor,
                    id_student=student,
                    is_deleted=False,
                    is_active=True,
                    createddate=now,
                    updateddate=now,
                )
                # update student's mentor reference (id_mentor is integer field in your model)
                student.id_mentor = mentor.id_adminuser
                student.save(update_fields=["id_mentor"])
                created.append({"id_student": sid, "id_assign_mentor": assign.id_assign_mentor})


                  # Audit log
                create_audit_log(
                    admin_user=request.user,
                    action="ASSIGN_STUDENT",
                    details=f"Mentor {mentor.first_name} {mentor.last_name} assigned to student {student.rider_id.firstname} {student.rider_id.lastname}",
                    whichapp="apts"
                )

            except Exception as e:
                errors.append({"id_student": sid, "error": str(e)})
                # If you want to abort on first error, raise exception to rollback
                # raise

        return Response({
            "status": "success",
            "created_count": len(created),
            "created": created,
            "skipped": skipped,
            "errors": errors
        }, status=status.HTTP_201_CREATED if created else status.HTTP_200_OK)


class UpdateAssignStudentAPIView(APIView):
    permission_classes = []
    authentication_classes = []

    @transaction.atomic
    def put(self, request, pk):
        """
        PUT /.../<id_assign_mentor>/
        Body: fields to update for AssignStudentMentor (is_active, is_deleted, id_adminuser, etc.)
        """
        try:
            assign = AssignStudentMentor.objects.get(id_assign_mentor=pk)
        except AssignStudentMentor.DoesNotExist:
            return Response({"status": "error", "message": "Assignment not found"}, status=status.HTTP_404_NOT_FOUND)

        data = request.data
        # example fields you may want to support updating
        if "is_active" in data:
            assign.is_active = bool(data.get("is_active"))
        if "is_deleted" in data:
            assign.is_deleted = bool(data.get("is_deleted"))
        if "id_adminuser" in data:
            try:
                mentor = AdminUsers.objects.get(id_adminuser=data.get("id_adminuser"))
                assign.id_adminuser = mentor
            except AdminUsers.DoesNotExist:
                return Response({"status": "error", "message": "Invalid mentor id provided"}, status=status.HTTP_400_BAD_REQUEST)

        assign.updateddate = timezone.now()
        assign.save()

        # Optionally update student.id_mentor if mentor changed
        if "id_adminuser" in data:
            student = assign.id_student
            if student:
                student.id_mentor = assign.id_adminuser.id_adminuser
                student.save(update_fields=["id_mentor"])

            # Audit log
        create_audit_log(
            admin_user=request.user,
            action="UPDATE_ASSIGNMENT",
            details=f"Assignment {assign.id_assign_mentor} updated: is_active={assign.is_active}, is_deleted={assign.is_deleted}, mentor={assign.id_adminuser.first_name} {assign.id_adminuser.last_name}",
            whichapp="apts"
        )


        return Response({
            "status": "success",
            "message": "Assignment updated successfully",
            "id_assign_mentor": assign.id_assign_mentor
        })


class AssignStudentProfileDataTableAPIView(APIView):
    permission_classes = []
    authentication_classes = []

    def post(self, request):
        # Pagination
        page = int(request.data.get("page", 1))
        length = int(request.data.get("length", 10))
        id_role = request.data.get("id_role", "")
        # Filters
        search = request.data.get("search", "")
        from_date = request.data.get("from_date", "")
        to_date = request.data.get("to_date", "")
        id_university = request.data.get("id_university", "")
        id_college = request.data.get("id_college", "")
        id_department = request.data.get("id_department", "")
        semester = request.data.get("semester", "")
        admitted_year = request.data.get("admitted_year", "")
        id_adminuser = request.data.get("id_adminuser", "")
        queryset = StudentProfile.objects.filter(is_deleted=False).order_by("-id")
        mentor_status = request.data.get("mentor_status", "")
        

        # Search filter
        if search:
            search = search.strip()
            keywords = search.split()

            # AND logic between words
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

        # Date range
        
        
        if str(id_role) == "4":
            queryset = queryset.filter(id_mentor=id_adminuser)
        else: 
            print(mentor_status)
            if mentor_status != "":
                if str(mentor_status) == "1":
                    queryset = queryset.exclude(id_mentor=0)
                elif str(mentor_status) == "2":
                    queryset = queryset.filter(id_mentor=0)
                

        # Date range
        if from_date:
            queryset = queryset.filter(created_at__date__gte=from_date)
        if to_date:
            queryset = queryset.filter(created_at__date__lte=to_date)

        # University / college / department filters
        if id_university:
            queryset = queryset.filter(id_department__id_college__university_id=id_university)
        if id_college:
            queryset = queryset.filter(id_department__id_college=id_college)
        if id_department not in [None, "", "null"]:
            queryset = queryset.filter(id_department=int(id_department))
        if semester:
            queryset = queryset.filter(semester=semester)
        if admitted_year:
            queryset = queryset.filter(admitted_year=admitted_year)

        # Pagination
        total = queryset.count()
        start = (page - 1) * length
        records = queryset[start:start + length]

        serializer = StudentProfileSerializer(records, many=True)
        return Response({
            "status": "success",
            "total_records": total,
            "page": page,
            "length": length,
            "data": serializer.data
        })