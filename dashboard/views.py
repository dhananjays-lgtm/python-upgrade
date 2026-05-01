from college.models import College
from department.models import Department
from rest_framework.views import APIView
from accounts.models import AssignStudentMentor, StudentProfile, Challenges150
from rest_framework.response import Response
from rest_framework import permissions, status
from django.utils import timezone
from university.models import University
from event.models import CheckinCheckoutTimestamp, EventLocation
from django.db.models import Q
import math
from event.utils import parse_datetime_safe  # make sure you have this utility
from accounts.utils.audit_logs import create_audit_log
from django.db.models import OuterRef, Exists
from setting.model import AptsAuditLogs

class DashboardCountAPIView(APIView):
    authentication_classes = []
    permission_classes = [permissions.AllowAny]

    def post(self, request):
        now = timezone.now()

        filters = {
            "id_adminuser": request.data.get("id_adminuser"),
            "id_college": int(request.data.get("id_college") or 0),
            "id_university": int(request.data.get("id_university") or 0),
            "id_department": int(request.data.get("id_department") or 0),
            "id_role": int(request.data.get("id_role") or 0),
        }

        # ✅ SAME QUERY USED
        student_qs = self.get_student_queryset(filters)

        total_users = student_qs.count()

        # --- Mentor Count ---
        volunteer_filter = {"is_active": True, "is_deleted": False}
        if filters["id_adminuser"]:
            volunteer_filter["id_adminuser"] = filters["id_adminuser"]

        total_mentorstudent = AssignStudentMentor.objects.filter(**volunteer_filter).count()

        # --- Events ---
        total_events = self.get_display_event_count(request, filters["id_college"], 'all')

        # --- Volunteers --- (optimized: avoid large IN subquery)
        from django.db import connection as db_conn

        vol_where = ["c.status = 1", "el.status = 1"]
        vol_params = []

        if filters["id_college"]:
            vol_where.append("el.id_college = %s")
            vol_params.append(filters["id_college"])
        elif filters["id_university"]:
            vol_where.append("""
                el.id_college IN (
                    SELECT id FROM apts_colleges WHERE university_id = %s AND is_deleted = 0
                )
            """)
            vol_params.append(filters["id_university"])

        if str(filters.get("id_role")) == "4" and filters["id_adminuser"]:
            vol_where.append("""
                c.riderID IN (
                    SELECT rider_id FROM apts_students WHERE id_mentor = %s AND is_deleted = 0
                )
            """)
            vol_params.append(filters["id_adminuser"])

        vol_sql = f"""
            SELECT COUNT(DISTINCT c.riderID)
            FROM checkinCheckoutTimestamps c
            INNER JOIN apts_event_locations el ON el.eventID = c.eventID
            WHERE {' AND '.join(vol_where)}
        """
        with db_conn.cursor() as cur:
            cur.execute(vol_sql, vol_params)
            total_volunteer = cur.fetchone()[0]

        # --- Static ---
        total_universities = University.objects.filter(is_active=True, is_deleted=False).count()

        college_filter = {"is_active": True, "is_deleted": False}
        if filters["id_university"]:
            college_filter["university_id"] = filters["id_university"]
        total_colleges = College.objects.filter(**college_filter).count()

        department_filter = {"is_active": True, "is_deleted": False}
        if filters["id_college"]:
            department_filter["id_college"] = filters["id_college"]
        total_departments = Department.objects.filter(**department_filter).count()

        upcoming_count = self.get_display_event_count(request, filters["id_college"], 'upcoming')
        current_count = self.get_display_event_count(request, filters["id_college"], 'current')
        closed_count = self.get_display_event_count(request, filters["id_college"], 'closed')

        # Total App Users — registered with token (logged in at least once)
        from django.db import connection as db_conn2
        with db_conn2.cursor() as cur:
            cur.execute("""
                SELECT COUNT(*) FROM registrations
                WHERE regFrom = 'APTS'
                AND tokenID IS NOT NULL
                AND whichApp = 'campuslife'
                AND status = 1
            """)
            total_app_users = cur.fetchone()[0]

        return Response({
            "status": "success",
            "data": {
                "total_users": total_users,
                "total_volunteer": total_volunteer,
                "total_mentorstudent": total_mentorstudent,
                "total_events": total_events,
                "total_universities": total_universities,
                "total_colleges": total_colleges,
                "total_departments": total_departments,
                "upcoming_events": upcoming_count,
                "current_events": current_count,
                "closed_events": closed_count,
                "total_app_users": total_app_users,
            }
        }, status=status.HTTP_200_OK)

    from django.db.models import Q

    def get_student_queryset(self, filters):
        qs = StudentProfile.objects.filter(
            is_deleted=False
        )

        # 🎓 University Filter
        if filters.get("id_university"):
            qs = qs.filter(
                Q(id_department__id_college__university_id=filters["id_university"]) |
                Q(id_college__university_id=filters["id_university"])
            )

        # 🏫 College Filter
        if filters.get("id_college"):
            qs = qs.filter(
                Q(id_college=filters["id_college"]) |
                Q(id_department__id_college=filters["id_college"])
            )

        # 📘 Department Filter
        if filters.get("id_department"):
            qs = qs.filter(id_department=filters["id_department"])

        # 👨‍🏫 Mentor Filter
        if str(filters.get("id_role")) == "4":
            qs = qs.filter(id_mentor=filters.get("id_adminuser"))

        return qs.distinct()
    


    def get_display_event_count(self, request, id_college, event_type):
        now = timezone.now()

        queryset = Challenges150.objects.filter(
            category='event',
            masterleague__startswith='APTS',
            masterleague__endswith='MYEVENTS',
            status=1
        )

        # -------------------------------
        # COLLEGE FILTER
        # -------------------------------
        if id_college and str(id_college) not in ['', '0', 'null', 'undefined', 'None']:
            try:
                college = College.objects.get(id=int(id_college))
                if college.challenge_id:
                    master_league_id = f"{college.challenge_id}MYEVENTS"
                    queryset = queryset.filter(masterleague=master_league_id)
            except College.DoesNotExist:
                pass

        # -------------------------------
        # ✅ EVENT TYPE FILTER (FIXED)
        # -------------------------------
        event_location_filter = EventLocation.objects.filter(
            eventID=OuterRef('challengeid'),
            status=1
        )

        if event_type == 'upcoming':
            event_location_filter = event_location_filter.filter(startDate__gt=now)

        elif event_type == 'current':
            event_location_filter = event_location_filter.filter(
                startDate__lte=now,
                endDate__gte=now
            )

        elif event_type == 'closed':
            event_location_filter = event_location_filter.filter(
                endDate__lt=now
            )

        # Apply filter
        if event_type in ['upcoming', 'current', 'closed']:
            queryset = queryset.annotate(
                has_event=Exists(event_location_filter)
            ).filter(has_event=True)

        # 'all' → no filter
        return queryset.count()