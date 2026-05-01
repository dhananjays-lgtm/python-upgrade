"""
imagefeeds/views.py

Converted from PHP:
  - fotolityfilterByUser.php  -> ImageFeedsByUserAPIView    POST /api/imagefeeds/byuser/
  - likedBy.php               -> ImageFeedLikedByAPIView    POST /api/imagefeeds/likedby/
  - imageFeedsByRider.php     -> ImageFeedsByRiderAPIView   POST /api/imagefeeds/byrider/
  - imageFeedVotes.php        -> ImageFeedVotesAPIView      POST /api/imagefeeds/votes/
  - imageUpload.php           -> ImageUploadAPIView         POST /api/imagefeeds/upload/
"""
import logging
from django.db import connection
from django.utils import timezone
from drf_spectacular.utils import extend_schema
from rest_framework import permissions, status
from rest_framework.response import Response
from rest_framework.views import APIView

logger = logging.getLogger(__name__)

DEFAULT_PROFILE_PIC = "http://13.126.20.47/app/lifeCykul/images/profile_icon.png"


# ---------------------------------------------------------------------------
# Image Feeds Filtered By User (fotolityfilterByUser)
# ---------------------------------------------------------------------------

class ImageFeedsByUserAPIView(APIView):
    authentication_classes = []
    permission_classes = [permissions.AllowAny]

    @extend_schema(
        tags=["Image Feeds"],
        summary="Image Feeds Filtered By User",
        description=(
            "Returns image feed filtered by a specific rider (search user).\n\n"
            "Equivalent of `fotolityfilterByUser.php`\n\n"
            "Params: `eventID`, `riderID` (viewer), `searchRiderID` (whose images), `page`"
        ),
        request=None,
        responses={200: None},
    )
    def post(self, request):
        d = request.data
        event_id       = str(d.get("eventID", "") or "")
        rider_id       = str(d.get("riderID", "") or "")
        search_rider_id = str(d.get("searchRiderID", "") or "")
        try:
            page  = int(d.get("page") or 1)
            start = 0 if page <= 1 else (page - 1) * 20
        except (ValueError, TypeError):
            start = 0

        if not event_id or not search_rider_id:
            return Response({"resultStatus": "false", "resultData": "eventID and searchRiderID are required"}, status=status.HTTP_400_BAD_REQUEST)

        try:
            with connection.cursor() as cursor:
                cursor.execute(
                    f"SELECT riderID,imageID,imageURL,created_date,originalImage,imageTitle,genre "
                    f"FROM imageFeed WHERE eventID=%s AND riderID=%s AND status=1 "
                    f"ORDER BY id DESC LIMIT 20 OFFSET {start}",
                    [event_id, search_rider_id],
                )
                cols = [c[0] for c in cursor.description]
                rows = cursor.fetchall()
        except Exception as exc:
            logger.error("imageFeedsByUser error: %s", exc)
            return Response({"resultStatus": "false", "resultData": "Sorry! no posts found."})

        if not rows:
            return Response({"resultStatus": "false", "resultData": "Sorry! no posts found."})

        result = []
        for row in rows:
            img = dict(zip(cols, row))
            image_id = img["imageID"]
            try:
                with connection.cursor() as cursor:
                    cursor.execute(
                        "SELECT firstName,lastName,profileUrl,mobileNumber FROM registrations WHERE rider_id=%s AND status=1 LIMIT 1",
                        [img["riderID"]],
                    )
                    prow = cursor.fetchone()
                profile_url = (prow[2] or DEFAULT_PROFILE_PIC) if prow else DEFAULT_PROFILE_PIC
                full_name   = f"{prow[0] or ''} {prow[1] or ''}".strip() if prow else ""
                mobile      = prow[3] if prow else ""
            except Exception:
                profile_url, full_name, mobile = DEFAULT_PROFILE_PIC, "", ""

            try:
                with connection.cursor() as cursor:
                    cursor.execute(
                        "SELECT COUNT(riderID) FROM imageFeedActivities WHERE imageID=%s AND eventID=%s",
                        [image_id, event_id],
                    )
                    lrow = cursor.fetchone()
                likes_count = str(lrow[0]) if lrow and lrow[0] else "0"
            except Exception:
                likes_count = "0"

            created = img.get("created_date")
            try:
                date_str = created.strftime("%d %b %Y %I:%M %p") if hasattr(created, "strftime") else str(created)
            except Exception:
                date_str = str(created)

            result.append({
                "imageID": image_id,
                "imageURL": img.get("imageURL", ""),
                "riderID": img.get("riderID"),
                "fullName": full_name,
                "mobileNumber": mobile,
                "profilePic": profile_url,
                "likesCount": likes_count,
                "date": date_str,
                "imageTitle": img.get("imageTitle") or "",
                "originalImage": img.get("originalImage") or "",
            })

        return Response({"resultStatus": "true", "resultData": result, "count": len(result)})


# ---------------------------------------------------------------------------
# Image Feed Liked By
# ---------------------------------------------------------------------------

class ImageFeedLikedByAPIView(APIView):
    authentication_classes = []
    permission_classes = [permissions.AllowAny]

    @extend_schema(
        tags=["Image Feeds"],
        summary="Image Feed Liked By",
        description="Returns list of riders who liked a specific image in the image feed.\n\nEquivalent of `likedBy.php`",
        request=None,
        responses={200: None},
    )
    def post(self, request):
        d = request.data
        image_id = str(d.get("imageID", "") or "").strip()
        event_id = str(d.get("eventID", "") or "").strip()

        if not image_id:
            return Response({"response": "false", "resultStatus": "imageID is required"}, status=status.HTTP_400_BAD_REQUEST)

        try:
            with connection.cursor() as cursor:
                cursor.execute(
                    "SELECT DISTINCT riderID FROM imageFeedActivities WHERE imageID=%s AND eventID=%s",
                    [image_id, event_id],
                )
                rows = cursor.fetchall()
        except Exception as exc:
            logger.error("imageFeedLikedBy error: %s", exc)
            return Response({"response": "false", "resultStatus": "Sorry! no likes found"})

        if not rows:
            return Response({"response": "false", "resultStatus": "Sorry! no likes found"})

        result = []
        for (rid,) in rows:
            try:
                with connection.cursor() as cursor:
                    cursor.execute(
                        "SELECT firstName,lastName,mobileNumber,profileUrl FROM registrations WHERE rider_id=%s AND status=1 LIMIT 1",
                        [rid],
                    )
                    nrow = cursor.fetchone()
                if nrow:
                    result.append({
                        "rider_id": rid,
                        "name": f"{nrow[0] or ''} {nrow[1] or ''}".strip(),
                        "mobileNumber": nrow[2] or "",
                        "profileUrl": nrow[3] or DEFAULT_PROFILE_PIC,
                    })
            except Exception:
                continue

        return Response({"response": "true", "resultStatus": result, "count": len(result)})


# ---------------------------------------------------------------------------
# Image Feeds By Rider
# ---------------------------------------------------------------------------

class ImageFeedsByRiderAPIView(APIView):
    authentication_classes = []
    permission_classes = [permissions.AllowAny]

    @extend_schema(
        tags=["Image Feeds"],
        summary="Image Feeds By Rider",
        description="Returns all image feed posts by a specific rider across all events.\n\nEquivalent of `imageFeedsByRider.php`",
        request=None,
        responses={200: None},
    )
    def post(self, request):
        d = request.data
        rider_id = str(d.get("riderID", "") or "").strip()
        try:
            page  = int(d.get("page") or 1)
            start = 0 if page <= 1 else (page - 1) * 20
        except (ValueError, TypeError):
            start = 0

        if not rider_id:
            return Response({"resultStatus": "false", "resultData": "riderID is required"}, status=status.HTTP_400_BAD_REQUEST)

        try:
            with connection.cursor() as cursor:
                cursor.execute(
                    f"SELECT imageID,imageURL,eventID,created_date,originalImage,imageTitle "
                    f"FROM imageFeed WHERE riderID=%s AND status=1 ORDER BY id DESC LIMIT 20 OFFSET {start}",
                    [rider_id],
                )
                cols = [c[0] for c in cursor.description]
                rows = cursor.fetchall()
        except Exception as exc:
            logger.error("imageFeedsByRider error: %s", exc)
            return Response({"resultStatus": "false", "resultData": "Sorry! no posts found."})

        if not rows:
            return Response({"resultStatus": "false", "resultData": "Sorry! no posts found."})

        data = []
        for row in rows:
            item = dict(zip(cols, row))
            created = item.get("created_date")
            try:
                item["created_date"] = created.strftime("%d %b %Y %I:%M %p") if hasattr(created, "strftime") else str(created)
            except Exception:
                item["created_date"] = str(created)
            data.append(item)

        return Response({"resultStatus": "true", "resultData": data, "count": len(data)})


# ---------------------------------------------------------------------------
# Image Feed Votes
# ---------------------------------------------------------------------------

class ImageFeedVotesAPIView(APIView):
    authentication_classes = []
    permission_classes = [permissions.AllowAny]

    @extend_schema(
        tags=["Image Feeds"],
        summary="Image Feed Votes (Submit / Fetch)",
        description=(
            "Submit or fetch votes for an image in the image feed.\n\n"
            "Equivalent of `imageFeedVotes.php`\n\n"
            "- `action=vote` → submit a vote with `rating`\n"
            "- `action=fetch` → get vote count for an image"
        ),
        request=None,
        responses={200: None},
    )
    def post(self, request):
        d = request.data
        image_id = str(d.get("imageID", "") or "").strip()
        event_id = str(d.get("eventID", "") or "").strip()
        rider_id = str(d.get("riderID", "") or "").strip()
        action   = str(d.get("action", "fetch") or "fetch").strip()
        rating   = str(d.get("rating", "0") or "0").strip()
        current_date = timezone.now().strftime("%Y-%m-%d %H:%M:%S")

        if not image_id:
            return Response({"resultStatus": "false", "reportStatus": "imageID is required"}, status=status.HTTP_400_BAD_REQUEST)

        try:
            if action == "vote":
                with connection.cursor() as cursor:
                    cursor.execute(
                        "INSERT INTO imageFeedVote(imageID,eventID,riderID,rating,createdDate,status) VALUES(%s,%s,%s,%s,%s,1)",
                        [image_id, event_id, rider_id, rating, current_date],
                    )
                return Response({"resultStatus": "true", "reportStatus": "Vote submitted successfully"})
            else:
                with connection.cursor() as cursor:
                    cursor.execute(
                        "SELECT COUNT(id) FROM imageFeedVote WHERE imageID=%s AND eventID=%s AND status=1 AND rating>0",
                        [image_id, event_id],
                    )
                    row = cursor.fetchone()
                vote_count = int(row[0]) if row else 0
                return Response({"resultStatus": "true", "voteCount": vote_count})
        except Exception as exc:
            logger.error("imageFeedVotes error: %s", exc)
            return Response({"resultStatus": "false", "reportStatus": "Operation failed"})


# ---------------------------------------------------------------------------
# Image Upload
# ---------------------------------------------------------------------------

class ImageUploadAPIView(APIView):
    authentication_classes = []
    permission_classes = [permissions.AllowAny]

    @extend_schema(
        tags=["Image Feeds"],
        summary="Upload Image to Feed",
        description=(
            "Uploads an image to the image feed for a league/event.\n\n"
            "Equivalent of `imageUpload.php`\n\n"
            "Accepts multipart/form-data with: `eventID`, `riderID`, `departmentID`, `imageTitle`, `genre`, `imageFile`"
        ),
        request=None,
        responses={200: None},
    )
    def post(self, request):
        d = request.data
        event_id      = str(d.get("eventID", "") or "").strip()
        rider_id      = str(d.get("riderID", "") or "").strip()
        department_id = str(d.get("departmentID", "") or "").strip()
        image_title   = str(d.get("imageTitle", "") or "").strip()
        genre         = str(d.get("genre", "") or "").strip()
        image_file    = request.FILES.get("imageFile")
        current_date  = timezone.now().strftime("%Y-%m-%d %H:%M:%S")

        if not event_id or not rider_id:
            return Response({"resultStatus": "false", "reportStatus": "eventID and riderID are required"}, status=status.HTTP_400_BAD_REQUEST)

        if not image_file:
            return Response({"resultStatus": "false", "reportStatus": "imageFile is required"}, status=status.HTTP_400_BAD_REQUEST)

        # Generate a unique image ID and save file
        import uuid, os
        from django.conf import settings
        ext = os.path.splitext(image_file.name)[1] or ".jpg"
        image_id = f"IMG{uuid.uuid4().hex[:12].upper()}"
        save_dir = os.path.join(settings.MEDIA_ROOT, "imagefeeds")
        os.makedirs(save_dir, exist_ok=True)
        file_path = os.path.join(save_dir, f"{image_id}{ext}")
        with open(file_path, "wb") as f:
            for chunk in image_file.chunks():
                f.write(chunk)
        image_url = f"{settings.MEDIA_URL}imagefeeds/{image_id}{ext}"

        try:
            with connection.cursor() as cursor:
                cursor.execute(
                    "INSERT INTO imageFeed(imageID,eventID,departmentID,riderID,imageURL,imageTitle,genre,created_date,status) "
                    "VALUES(%s,%s,%s,%s,%s,%s,%s,%s,1)",
                    [image_id, event_id, department_id, rider_id, image_url, image_title, genre, current_date],
                )
            return Response({"resultStatus": "true", "reportStatus": "Image uploaded successfully", "imageID": image_id, "imageURL": image_url})
        except Exception as exc:
            logger.error("imageUpload error: %s", exc)
            return Response({"resultStatus": "false", "reportStatus": "Failed to upload image"})
