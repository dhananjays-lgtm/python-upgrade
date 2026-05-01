from httpcore import request
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import permissions
from django.db.models import Count, Sum, Q
from django.db import connection
from accounts.models import StudentProfile, Registrations
from event.models import CheckinCheckoutTimestamp, EventLocation, Rewardwinners
from college.models import College, CollegeCertificate
from department.models import Department
from configure.models import S3bucketConfigure, GeneralConfigure
from rest_framework.exceptions import ValidationError
import boto3
import os
import tempfile
from PIL import Image, ImageDraw, ImageFont
from django.conf import settings
from django.utils import timezone
from django.db.models.functions import Coalesce
from accounts.utils.audit_logs import create_audit_log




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

def seconds_to_hms(seconds):
    if not seconds:
        return "00:00:00"

    hours = seconds // 3600
    minutes = (seconds % 3600) // 60
    secs = seconds % 60

    return f"{hours:02d}:{minutes:02d}:{secs:02d}"

    return f"{int(hours):02}:{int(minutes):02}:{int(secs):02}"
from django.db.models import Func, IntegerField

class TimeToSec(Func):
    function = 'TIME_TO_SEC'
    output_field = IntegerField()

class StudentVolunteeringSummaryAPIView(APIView):
    authentication_classes = []
    permission_classes = [permissions.AllowAny]

    def post(self, request):

        # -------------------------------
        # SAFE INPUT
        # -------------------------------
        def parse_int(value):
            try:
                return int(value)
            except (TypeError, ValueError):
                return None

        page = parse_int(request.data.get("page")) or 1
        length = parse_int(request.data.get("length")) or 10

        search = request.data.get("search", "")
        filter_college = parse_int(request.data.get("filter_college"))
        id_role = request.data.get("id_role", "")
        id_department = parse_int(request.data.get("id_department"))
        from_date = request.data.get("from_date")
        to_date = request.data.get("to_date")
        filter_event = request.data.get("filter_event")
        filter_certificate = request.data.get("filter_certificate")
        apts_event = 'CLCYOE'
        offset = (page - 1) * length

        # -------------------------------
        # WHERE CONDITIONS
        # -------------------------------
        where_clauses = [
            "el.status = 1",
            "c.status = 1",
            "r.status = 1",
            "st.is_active = 1"
        ]

        params = []
        if str(id_role) in ['1', '2', '6', '7']:
            if filter_college:
                where_clauses.append("el.id_college = %s")
                params.append(filter_college)

        elif str(id_role) in ['3', '4', '5']:
            if filter_college:
                where_clauses.append("el.id_college = %s")
                params.append(filter_college)
            
            # Add department filter for roles 3, 4, 5
            if id_department:
                where_clauses.append("st.id_department = %s")
                params.append(id_department)
    

        if search:
            where_clauses.append("""
                (r.firstName LIKE %s 
                OR r.displayName LIKE %s
                OR r.lastName LIKE %s 
                OR st.usn LIKE %s 
                OR r.mobileNumber LIKE %s)
            """)
            params.extend([f"%{search}%", f"%{search}%", f"%{search}%", f"%{search}%", f"%{search}%"])


        if from_date:
            where_clauses.append("DATE(el.createdDate) >= %s")
            params.append(from_date)

        if to_date:
            where_clauses.append("DATE(el.createdDate) <= %s")
            params.append(to_date)

        if apts_event:
            where_clauses.append("c.eventID LIKE %s")
            params.append(f"%{apts_event}%")


        where_sql = "  AND ".join(where_clauses)

        # -------------------------------
        # COUNT PARAMS (IMPORTANT FIX)
        # -------------------------------
        count_params = list(params)

        # -------------------------------
        # MAIN QUERY
        # -------------------------------
        query = f"""
            SELECT 
            c.eventID,
    r.rider_id,
    CONCAT(IFNULL(r.firstName,''), ' ', IFNULL(r.lastName,'')) AS student_name,
    r.mobileNumber AS mobile,
    st.usn,
    r.emailid AS email,
    col.college_name,
    col.id AS college_id,
    d.department_name,
    d.id_department,
    el.eventTitle
    FROM apts_event_locations el    
    INNER JOIN checkinCheckoutTimestamps c ON c.eventID = el.eventID
    INNER JOIN apts_event_category ec ON ec.id = el.id_category
    INNER JOIN registrations r ON r.rider_id = c.riderID
    INNER JOIN apts_students st ON st.rider_id = r.rider_id
    INNER JOIN apts_departments d ON d.id_department = st.id_department
    INNER JOIN apts_colleges col ON col.id = d.id_college



WHERE {where_sql}

GROUP BY r.rider_id

ORDER BY MAX(c.checkinTime) DESC
LIMIT %s OFFSET %s
            """

        params_with_pagination = params + [length, offset]

        # -------------------------------
        # COUNT QUERY
        # -------------------------------
        count_query = f"""
            SELECT COUNT(DISTINCT r.rider_id)
            FROM apts_event_locations el    
            INNER JOIN checkinCheckoutTimestamps c ON c.eventID = el.eventID
            INNER JOIN apts_event_category ec ON ec.id = el.id_category
            INNER JOIN registrations r ON r.rider_id = c.riderID
            INNER JOIN apts_students st ON st.rider_id = r.rider_id
            WHERE {where_sql}
            """

        try:
            with connection.cursor() as cursor:

                # COUNT
                cursor.execute(count_query, count_params)
                total_records = cursor.fetchone()[0]

                # DATA
                cursor.execute(query, params_with_pagination)
                columns = [col[0] for col in cursor.description]
                rows = cursor.fetchall()

                data = []

                for row in rows:
                    row_dict = dict(zip(columns, row))
                    reward_obj = Rewardwinners.objects.filter(
                        riderid=row_dict["rider_id"],
                        status=1
                    ).first()

                    # Use the same filters as query (including apts_event and date filters)
                    filters = {
                        "riderID": row_dict["rider_id"],
                        "status": 1,
                    }
                  

                    total_seconds = CheckinCheckoutTimestamp.objects.filter(
                        **filters
                    ).aggregate(
                        total_seconds=Sum(
                            TimeToSec("duration")
                        )
                    )["total_seconds"] or 0
                    



                    total_events = CheckinCheckoutTimestamp.objects.filter(
                        **filters
                    ).values("eventID").distinct().count()

                    data.append({
                        "eventID": row_dict["eventID"],
                        "rider_id": row_dict["rider_id"],
                        "eventTitle": row_dict["eventTitle"],
                        "student_name": row_dict["student_name"],
                        "usn": row_dict.get("usn", ""),
                        "mobile": row_dict.get("mobile", ""),
                        "email": row_dict.get("email", ""),
                        "college_name": row_dict.get("college_name", ""),
                        "college_id": row_dict.get("college_id"),
                        "department_name": row_dict.get("department_name", ""),
                        "department_id": row_dict.get("id_department"),
                        "total_events": total_events,
                        "total_duration": seconds_to_hms(total_seconds or 0),
                        "is_certificate": 1 if reward_obj else 0,
                         "trophyImage": reward_obj.trophyimage if reward_obj else ""
                    })

            return Response({
                "status": "success",
                "page": page,
                "length": length,
                "total_records": total_records,
                "total_pages": (total_records // length) + (1 if total_records % length else 0),
                "data": data
            })

        except Exception as e:
            return Response({
                "status": "error",
                "message": str(e)
            }, status=500)
        
from datetime import datetime

def parse_date_safe(date_str):
    try:
        return datetime.strptime(date_str, "%Y-%m-%d")
    except Exception:
        return None

def format_duration(value):
    if not value:
        return "00:00:00"

    # If already string (HH:MM:SS), return as is
    if isinstance(value, str):
        return value

    # If seconds
    seconds = int(value)
    hours = seconds // 3600
    minutes = (seconds % 3600) // 60
    secs = seconds % 60
    return f"{hours}:{minutes:02}:{secs:02}"

class StudentVolunteeringDetailsAPIView(APIView):
    authentication_classes = []
    permission_classes = [permissions.AllowAny]

    def post(self, request):

        def parse_int(value):
            try:
                return int(value)
            except:
                return None

        page = max(parse_int(request.data.get("page")) or 1, 1)
        length = parse_int(request.data.get("length")) or 10
        offset = (page - 1) * length
        apts_event= 'CLCYOE'
        rider_id = request.data.get("rider_id")
        eventID = request.data.get("eventID")
        tstatus = 1
        estatus = 1
        where_clauses = ["t.status = 1"]
        params = []

        if rider_id:
            where_clauses.append("t.riderID = %s")
            params.append(rider_id)

        if apts_event:
            where_clauses.append("t.eventID LIKE %s")
            params.append(f"%{apts_event}%")

        where_sql = " AND ".join(where_clauses)
        if apts_event:
            where_clauses.append("t.eventID LIKE %s")
            params.append(f"%{apts_event}%")

        if tstatus:
            where_clauses.append("t.status = %s")
            params.append(tstatus)

        if estatus:
            where_clauses.append("el.status = %s")
            params.append(estatus)

        where_sql = " AND ".join(where_clauses)


        # -------------------------------
        # STEP 1: BASE DATASET (NO PAGINATION YET)
        # -------------------------------
        base_query = f"""
                SELECT 
                    t.riderID,
                    t.eventID,
                    t.duration,
                    t.sevakendraID
                FROM checkinCheckoutTimestamps t
                inner join apts_event_locations el on el.eventID = t.eventID
                WHERE {where_sql}
            """

        # -------------------------------
        # STEP 2: TOTAL COUNT (CORRECT)
        # -------------------------------
        count_query = f"""
            SELECT COUNT(*) FROM (
                SELECT t.riderID, t.eventID,t.sevakendraID
                FROM checkinCheckoutTimestamps t
                inner join apts_event_locations el on el.eventID = t.eventID
                WHERE {where_sql}
                GROUP BY t.sevakendraID
            ) t
        """

        # -------------------------------
        # STEP 3: FINAL AGGREGATION QUERY
        # -------------------------------
        query = f"""
            SELECT  
                t.riderID,
                t.eventID,
                t.sevakendraID,
                (
                    SELECT e.eventTitle 
                    FROM apts_event_locations e 
                    WHERE e.eventID = t.eventID 
                    LIMIT 1
                ) AS event_name

            FROM checkinCheckoutTimestamps t 
            inner join apts_event_locations el on el.eventID = t.eventID
            WHERE {where_sql}           
            GROUP BY t.sevakendraID
            ORDER BY t.eventID DESC
            LIMIT %s OFFSET %s
        """

        params_with_pagination = params + [length, offset]

        try:
            with connection.cursor() as cursor:

                cursor.execute(count_query, params)
                total_records = cursor.fetchone()[0]

                cursor.execute(query, params_with_pagination)
                columns = [col[0] for col in cursor.description]
                rows = cursor.fetchall()

            data = []
            for row in rows:
                rec = dict(zip(columns, row))


                total_duration = CheckinCheckoutTimestamp.objects.filter(
                        eventID=rec["eventID"],
                        riderID=rec["riderID"],
                        status=1
                    ).annotate(
                        duration_sec=Coalesce(
                            TimeToSec("duration"),
                            0
                        )
                    ).aggregate(
                        total_seconds=Sum("duration_sec")
                    )["total_seconds"] or 0
                
                data.append({
                    "eventID": rec["eventID"],
                    "riderID": rec["riderID"],
                    "event_name": rec["event_name"],
                    "sevakendraID": rec["sevakendraID"],
                    "duration": format_duration(total_duration or 0)
                })

            return Response({
                "status": "success",
                "page": page,
                "length": length,
                "total_records": total_records,
                "total_pages": (total_records // length) + (1 if total_records % length else 0),
                "data": data
            })

        except Exception as e:
            return Response({
                "status": "error",
                "message": str(e)
            }, status=500)
        
class ApproveCertificateAPIView(APIView):
    """Approve a student's volunteering certificate and generate PDF"""

    authentication_classes = []
    permission_classes = [permissions.AllowAny]

    def post(self, request):
        rider_id = request.data.get("rider_id")

        if not rider_id:
            return Response(
                {"status": "error", "message": "rider_id is required"},
                status=400
            )

        try:
            # ------------------ 1. Check volunteering records ------------------
            with connection.cursor() as cursor:
                cursor.execute("""
                    SELECT COUNT(*)
                    FROM checkinCheckoutTimestamps
                    WHERE riderID = %s AND status = 1
                """, [rider_id])
                if cursor.fetchone()[0] == 0:
                    return Response({
                        "status": "error",
                        "message": "No volunteering records found for this student."
                    }, status=400)

            # ------------------ 2. Registration ------------------
            registration = Registrations.objects.filter(
                rider_id=rider_id, status=1
            ).first()

            if not registration or not registration.challengeid:
                return Response({
                    "status": "error",
                    "message": "No active registration found for this rider."
                }, status=400)

            challenge_id = registration.challengeid
            student_name = f"{registration.firstname or ''} {registration.lastname or ''}".strip()

            # ------------------ 3. College & Certificate ------------------
            college = College.objects.filter(challenge_id=challenge_id).first()
            if not college:
                return Response({
                    "status": "error",
                    "message": "College not found for this challenge."
                }, status=400)

            college_certificate = CollegeCertificate.objects.filter(
                id_college=college.id,
                is_active=True,
                is_deleted=False
            ).first()

            if not college_certificate or not college_certificate.certificate:
                return Response({
                    "status": "error",
                    "message": "College certificate template not found."
                }, status=400)

            # ------------------ 4. S3 Client ------------------
            s3, s3_config = get_s3_client_from_db()
            bucket = s3_config.s3_bucket_name

            # ------------------ 5. Download Template ------------------
            with tempfile.NamedTemporaryFile(delete=False, suffix=".png") as tmp:
                s3.download_fileobj(bucket, college_certificate.certificate, tmp)
                template_path = tmp.name

            # ------------------ 6. Draw Student Name ------------------
            image = Image.open(template_path).convert("RGBA")
            draw = ImageDraw.Draw(image)
            width, height = image.size

            font_path = os.path.join(settings.BASE_DIR, "static/fonts/arial.ttf")
            font = ImageFont.truetype(font_path, 48)

            text_width = draw.textbbox((0, 0), student_name, font=font)[2]
            x = (width - text_width) / 2
            y = 420

            draw.text((x, y), student_name, fill="black", font=font)

            # ------------------ 7. Save Image ------------------
            with tempfile.NamedTemporaryFile(delete=False, suffix=".png") as img_tmp:
                image.save(img_tmp.name, "PNG")
                image_path = img_tmp.name

            # ------------------ 8. Convert Image → PDF ------------------
            pdf_image = Image.open(image_path).convert("RGB")
            with tempfile.NamedTemporaryFile(delete=False, suffix=".pdf") as pdf_tmp:
                pdf_image.save(pdf_tmp.name, "PDF", resolution=300.0)
                pdf_path = pdf_tmp.name

            os.unlink(image_path)
            os.unlink(template_path)

            # ------------------ 9. Upload PDF to S3 ------------------
            final_key = f"studentcertificate/{rider_id}/certificate_{rider_id}.pdf"

            s3.upload_file(
                pdf_path,
                bucket,
                final_key,
                ExtraArgs={"ContentType": "application/pdf"},
            )

            os.unlink(pdf_path)

            # ------------------ 10. Permanent S3 URL (SAVE THIS) ------------------
            permanent_certificate_url = (
                f"https://{bucket}.s3.amazonaws.com/{final_key}"
            )

            # ------------------ 11. Optional Presigned URL (API use only) ------------------
            presigned_url = s3.generate_presigned_url(
                "get_object",
                Params={"Bucket": bucket, "Key": final_key},
                ExpiresIn=3600,
            )

            # ------------------ 12. Reward Table Update ------------------
            Rewardwinners.objects.update_or_create(
                riderid=rider_id,
                status=1,
                defaults={
                    "privacy": "Ind",
                    "campaignid": 0,
                    "cardid": 0,
                    "status": 1,
                    "createddate": timezone.now(),
                    "assigned": 1,
                    "claimed": 0,
                    "paidstatus": 0,
                    "leaguemanager": "",
                    "category": "trophy",
                    "subcategory": "trophy",
                    "challengeid": challenge_id,
                    "trophyimage": permanent_certificate_url,  # ✅ ONLY THIS STORED
                    "medalimage": "",
                    "badges": "",
                    "leaguechaid": 0,
                    "runcategory": "",
                    "message": "Certificate approved by admin"
                }
            )
            create_audit_log(
                admin_user=request.user if request.user.is_authenticated else None,
                action="APPROVE_CERTIFICATE",
                details=f"Certificate approved for rider_id={rider_id}, challenge_id={challenge_id}",
                whichapp="apts"
            )

            return Response({
                "status": "success",
                "message": "Certificate approved successfully.",
                "certificate_url": presigned_url,   # frontend use
                "stored_url": permanent_certificate_url  # DB value
            })

        except Exception as e:
            print("❌ Certificate approval error:", str(e))
            return Response({
                "status": "error",
                "message": str(e)
            }, status=500)


class VolunteeringEventsListAPIView(APIView):
    """Get list of events for filter dropdown"""
    authentication_classes = []
    permission_classes = [permissions.AllowAny]

    def post(self, request):

        def parse_int(value):
            try:
                return int(value)
            except (TypeError, ValueError):
                return None

        search = request.data.get("search", "")
        filter_college = parse_int(request.data.get("id_college"))
        print(filter_college)
        id_role = request.data.get("id_role", "")
        id_department = parse_int(request.data.get("id_department"))

        where_clauses = [
            "c.status = 1",
            "c.eventID IS NOT NULL"
        ]

        params = []

        # Always filter by college if provided
        if filter_college:
            where_clauses.append("el.id_college = %s")
            params.append(filter_college)
        
        # Add department filter for specific roles
        if str(id_role) in ['2', '3', '4', '5'] and id_department:
            where_clauses.append("st.id_department = %s")
            params.append(id_department)

        # -------------------------------
        # SEARCH (event name)
        # -------------------------------
        if search:
            where_clauses.append("ch.rideName LIKE %s")
            params.append(f"%{search}%")

        where_sql = " AND ".join(where_clauses)

        # -------------------------------
        # FINAL QUERY
        # -------------------------------
        query = f"""
            SELECT DISTINCT 
                c.eventID,
                COALESCE(ch.rideName, c.eventID) AS eventName
            FROM apts_event_locations el
            LEFT JOIN checkinCheckoutTimestamps c ON c.eventID = el.eventID
            LEFT JOIN challenges150 ch ON c.eventID = ch.challengeID
            LEFT JOIN activities a ON a.id = c.activityID
            LEFT JOIN registrations r ON r.rider_id = c.riderID
            LEFT JOIN apts_students st ON st.rider_id = r.rider_id
            WHERE {where_sql}
            ORDER BY eventName
        """

        try:
            with connection.cursor() as cursor:
                cursor.execute(query, params)

                rows = cursor.fetchall()

                data = [
                    {
                        "eventID": row[0],
                        "eventName": row[1]
                    }
                    for row in rows
                ]

            return Response({
                "status": "success",
                "data": data
            })

        except Exception as e:
            return Response({
                "status": "error",
                "message": str(e)
            }, status=500)