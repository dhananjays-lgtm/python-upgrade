from college.models import College
from department.models import Department
from rest_framework.views import APIView
from drf_spectacular.utils import extend_schema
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

class OverviewCountAPIView(APIView):
    authentication_classes = []
    permission_classes = [permissions.AllowAny]

    @extend_schema(
        tags=["Dashboard"],
        summary="Overview Dashboard Counts",
        description=(
            "Returns aggregated counts and analytics for the admin dashboard.\n\n"
            "**Filters (all optional):**\n"
            "- `id_adminuser` — filter by admin user (mentor role uses this)\n"
            "- `id_college` — filter by college\n"
            "- `id_university` — filter by university\n"
            "- `id_department` — filter by department\n"
            "- `id_role` — role ID (4 = mentor, filters students assigned to that mentor)\n\n"
            "**Returns:** total_users, total_volunteer, total_events, total_colleges, "
            "total_universities, total_departments, upcoming/current/closed events, "
            "total_app_users, top_colleges, daily_trend (last 7 days), event_summary"
        ),
        request=None,
        responses={200: None},
    )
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

        # Get additional dashboard data
        top_colleges = self.get_top_colleges(filters, student_qs)
        daily_trend = self.get_daily_trend(filters)
        event_summary = self.get_event_summary(filters)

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
                "top_colleges": top_colleges,
                "daily_trend": daily_trend,
                "event_summary": event_summary,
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

    def get_top_colleges(self, filters, student_qs):
        """
        Get top 10 colleges by student count with APTS usage metrics
        """
        from django.db.models import Count, Q
        from django.db import connection as db_conn

        # Base college filter
        college_filter = {"is_active": True, "is_deleted": False}
        if filters.get("id_university"):
            college_filter["university_id"] = filters["id_university"]
        if filters.get("id_college"):
            college_filter["id"] = filters["id_college"]

        # Get colleges with student counts
        colleges = College.objects.filter(**college_filter).annotate(
            student_count=Count('student_profiles', filter=Q(student_profiles__is_deleted=False))
        ).filter(student_count__gt=0).order_by('-student_count')[:10]

        result = []
        for college in colleges:
            # Count APTS users (students with rider_id who have logged in)
            apts_users = StudentProfile.objects.filter(
                id_college=college.id,
                is_deleted=False,
                rider_id__isnull=False
            ).count()

            # Count registrations for this college's events
            with db_conn.cursor() as cur:
                if college.challenge_id:
                    master_league_id = f"{college.challenge_id}MYEVENTS"
                    cur.execute("""
                        SELECT COUNT(DISTINCT mc.rider_id)
                        FROM mychallenges mc
                        INNER JOIN challenges150 c ON c.challengeID = mc.challengeid
                        WHERE c.masterleague = %s AND c.status = 1 AND mc.status = 1
                    """, [master_league_id])
                    registrations = cur.fetchone()[0]
                else:
                    registrations = 0

            # Calculate adoption percentage
            adoption_pct = round((apts_users / college.student_count * 100), 2) if college.student_count > 0 else 0

            result.append({
                "college_name": college.college_name,
                "student_count": college.student_count,
                "apts_users": apts_users,
                "adoption_percentage": adoption_pct,
                "registrations": registrations,
            })

        return result

    def get_daily_trend(self, filters):
        """
        Get last 7 days trend for check-ins, registrations, and app downloads
        """
        from django.db import connection as db_conn
        from datetime import datetime, timedelta
        import pytz

        now = timezone.now()
        seven_days_ago = now - timedelta(days=7)

        # Build WHERE clause for college filter
        where_clauses = []
        params = []

        if filters.get("id_college"):
            where_clauses.append("el.id_college = %s")
            params.append(filters["id_college"])
        elif filters.get("id_university"):
            where_clauses.append("""
                el.id_college IN (
                    SELECT id FROM apts_colleges WHERE university_id = %s AND is_deleted = 0
                )
            """)
            params.append(filters["id_university"])

        where_sql = " AND " + " AND ".join(where_clauses) if where_clauses else ""

        result = []
        for i in range(7):
            day = now - timedelta(days=6-i)
            day_start = day.replace(hour=0, minute=0, second=0, microsecond=0)
            day_end = day.replace(hour=23, minute=59, second=59, microsecond=999999)

            with db_conn.cursor() as cur:
                # Check-ins count
                checkin_sql = f"""
                    SELECT COUNT(DISTINCT c.id)
                    FROM checkinCheckoutTimestamps c
                    INNER JOIN apts_event_locations el ON el.eventID = c.eventID
                    WHERE c.checkinTime >= %s AND c.checkinTime <= %s
                    AND c.status = 1 AND el.status = 1
                    {where_sql}
                """
                cur.execute(checkin_sql, [day_start, day_end] + params)
                checkins = cur.fetchone()[0]

                # Registrations count
                reg_sql = f"""
                    SELECT COUNT(DISTINCT mc.rider_id)
                    FROM mychallenges mc
                    INNER JOIN challenges150 c ON c.challengeID = mc.challengeid
                    INNER JOIN apts_event_locations el ON el.eventID = c.challengeID
                    WHERE mc.joindate >= %s AND mc.joindate <= %s
                    AND mc.status = 1 AND c.status = 1 AND el.status = 1
                    {where_sql}
                """
                cur.execute(reg_sql, [day_start, day_end] + params)
                registrations = cur.fetchone()[0]

                # App downloads (new registrations with tokenID)
                download_sql = """
                    SELECT COUNT(*)
                    FROM registrations
                    WHERE createddate >= %s AND createddate <= %s
                    AND regFrom = 'APTS' AND tokenID IS NOT NULL
                    AND whichApp = 'campuslife' AND status = 1
                """
                cur.execute(download_sql, [day_start, day_end])
                downloads = cur.fetchone()[0]

            result.append({
                "date": day.strftime("%d %b"),
                "checkins": checkins,
                "registrations": registrations,
                "downloads": downloads,
            })

        return result

    def get_event_summary(self, filters):
        """
        Get event summary by type (category) with registrations and check-ins
        """
        from django.db import connection as db_conn

        # Build WHERE clause for college filter
        where_clauses = ["c.status = 1", "el.status = 1"]
        params = []

        if filters.get("id_college"):
            try:
                college = College.objects.get(id=filters["id_college"])
                if college.challenge_id:
                    master_league_id = f"{college.challenge_id}MYEVENTS"
                    where_clauses.append("c.masterleague = %s")
                    params.append(master_league_id)
            except College.DoesNotExist:
                pass
        elif filters.get("id_university"):
            where_clauses.append("""
                el.id_college IN (
                    SELECT id FROM apts_colleges WHERE university_id = %s AND is_deleted = 0
                )
            """)
            params.append(filters["id_university"])

        where_sql = " AND ".join(where_clauses)

        # Event categories to track
        categories = [
            {"name": "CSR Activities", "pattern": "CSR%"},
            {"name": "Technical", "pattern": "Technical%"},
            {"name": "Cultural", "pattern": "Cultural%"},
            {"name": "Sports", "pattern": "Sports%"},
            {"name": "Workshops", "pattern": "Workshop%"},
        ]

        result = []
        with db_conn.cursor() as cur:
            for cat in categories:
                # Count events
                event_sql = f"""
                    SELECT COUNT(DISTINCT c.challengeID)
                    FROM challenges150 c
                    INNER JOIN apts_event_locations el ON el.eventID = c.challengeID
                    WHERE {where_sql}
                    AND (c.event_category LIKE %s OR el.category LIKE %s)
                """
                cur.execute(event_sql, params + [cat["pattern"], cat["pattern"]])
                event_count = cur.fetchone()[0]

                # Count registrations
                reg_sql = f"""
                    SELECT COUNT(DISTINCT mc.rider_id)
                    FROM mychallenges mc
                    INNER JOIN challenges150 c ON c.challengeID = mc.challengeid
                    INNER JOIN apts_event_locations el ON el.eventID = c.challengeID
                    WHERE {where_sql}
                    AND mc.status = 1
                    AND (c.event_category LIKE %s OR el.category LIKE %s)
                """
                cur.execute(reg_sql, params + [cat["pattern"], cat["pattern"]])
                registrations = cur.fetchone()[0]

                # Count check-ins
                checkin_sql = f"""
                    SELECT COUNT(DISTINCT cc.id)
                    FROM checkinCheckoutTimestamps cc
                    INNER JOIN apts_event_locations el ON el.eventID = cc.eventID
                    INNER JOIN challenges150 c ON c.challengeID = el.eventID
                    WHERE {where_sql}
                    AND cc.status = 1
                    AND (c.event_category LIKE %s OR el.category LIKE %s)
                """
                cur.execute(checkin_sql, params + [cat["pattern"], cat["pattern"]])
                checkins = cur.fetchone()[0]

                # Calculate attendance percentage
                attendance_pct = round((checkins / registrations * 100), 2) if registrations > 0 else 0

                result.append({
                    "event_type": cat["name"],
                    "events": event_count,
                    "registrations": registrations,
                    "checkins": checkins,
                    "attendance_percentage": attendance_pct,
                })

        return result