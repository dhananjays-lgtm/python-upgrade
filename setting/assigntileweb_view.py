from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status, permissions
from math import ceil
import pandas as pd
from setting.model import AssignTilewebview
from setting.serializers import AssignTilewebviewSerializer
from django.conf import settings

# ============================================================
# 1️⃣ CREATE ASSIGN TILE (POST) - WITH IMAGE UPLOAD
# ============================================================
class AssignTilewebviewCreateAPIView(APIView):
    authentication_classes = []
    permission_classes = [permissions.AllowAny]

    def post(self, request):

        id_apptilecate = request.data.get("id_apptilecate")
        web_url = request.data.get("web_url")
        image = request.FILES.get("image")           # FILE upload
        whichapp = request.data.get("whichapp", "campuslife")  # default

        if not id_apptilecate:
            return Response(
                {'status': 'error', 'message': 'Tile Category is required'},
                status=status.HTTP_400_BAD_REQUEST
            )



        data = {
            "id_apptilecate": id_apptilecate,
            "web_url": web_url,
            "whichapp": whichapp,
            "is_active": 1
        }

        serializer = AssignTilewebviewSerializer(data=data, context={"request": request})
        if serializer.is_valid():
            serializer.save()
            return Response(
                {
                    "status": "success",
                    "message": "Assign Tile created successfully",
                    "data": serializer.data
                },
                status=status.HTTP_201_CREATED
            )

        return Response({"status": "error", "errors": serializer.errors}, status=status.HTTP_400_BAD_REQUEST)


# ============================================================
# 2️⃣ UPDATE ASSIGN TILE (PUT) - WITH IMAGE UPLOAD
# ============================================================
class AssignTilewebviewUpdateAPIView(APIView):
    authentication_classes = []
    permission_classes = [permissions.AllowAny]

    def put(self, request, pk):
        try:
            obj = AssignTilewebview.objects.get(id_assigntile=pk)
        except AssignTilewebview.DoesNotExist:
            return Response(
                {"status": "error", "message": "Assign Tile not found"},
                status=status.HTTP_404_NOT_FOUND
            )

        image = request.FILES.get("image")

        data = {
            "id_apptilecate": request.data.get("id_apptilecate", obj.id_apptilecate.id_apptilecate),
            "web_url": request.data.get("web_url", getattr(obj, "webUrl", None)),
            "whichapp": request.data.get("whichapp", obj.whichapp),
        }

        # image file will be handled by serializer via request.FILES

        serializer = AssignTilewebviewSerializer(obj, data=data, partial=True, context={"request": request})

        if serializer.is_valid():
            serializer.save()
            return Response(
                {
                    "status": "success",
                    "message": "Assign Tile updated successfully",
                    "data": serializer.data
                },
                status=status.HTTP_200_OK
            )

        return Response({"status": "error", "errors": serializer.errors}, status=status.HTTP_400_BAD_REQUEST)


# ============================================================
# 3️⃣ GET BY ID
# ============================================================
class AssignTilewebviewDetailAPIView(APIView):
    authentication_classes = []
    permission_classes = [permissions.AllowAny]

    def get(self, request, pk):
        try:
            obj = AssignTilewebview.objects.get(id_assigntile=pk)
        except AssignTilewebview.DoesNotExist:
            return Response({"status": "error", "message": "Not found"}, status=status.HTTP_404_NOT_FOUND)

        serializer = AssignTilewebviewSerializer(obj)
        return Response({"status": "success", "data": serializer.data})


# ============================================================
# 4️⃣ LIST ALL ACTIVE
# ============================================================
class AssignTilewebviewListAPIView(APIView):
    authentication_classes = []
    permission_classes = [permissions.AllowAny]

    def get(self, request):
        objs = AssignTilewebview.objects.filter(is_active=1).order_by("-id_assigntile")
        serializer = AssignTilewebviewSerializer(objs, many=True)

        return Response({
            "status": "success",
            "message": "Active assigned tiles fetched",
            "data": serializer.data
        })


# ============================================================
# 5️⃣ DATATABLE API (POST)
# ============================================================
class AssignTilewebviewDataTableAPIView(APIView):
    authentication_classes = []
    permission_classes = [permissions.AllowAny]

    def post(self, request):
        page = int(request.data.get("page", 1))
        length = int(request.data.get("length", 10))
        search = request.data.get("search", "")
        is_active = request.data.get("is_active", None)

        objs = AssignTilewebview.objects.all().order_by("-id_assigntile")

        if search:
            objs = objs.filter(webUrl__icontains=search)

        if is_active is not None:
            objs = objs.filter(is_active=is_active)

        total_records = objs.count()

        start = (page - 1) * length
        end = start + length

        data_page = objs[start:end]
        serializer = AssignTilewebviewSerializer(data_page, many=True)

       

        return Response({
            "status": "success",
            "page": page,
            "length": length,
            "total_records": total_records,
            "total_pages": ceil(total_records / length),
            "base_url": settings.BASE_URL,
            "folder": "assigntilewebview",
            "image_base_url": f"{settings.BASE_URL}/media/assigntilewebview/",
            "data": serializer.data
        })


# ============================================================
# 6️⃣ DELETE ASSIGN TILE
# ============================================================
class AssignTilewebviewDeleteAPIView(APIView):
    authentication_classes = []
    permission_classes = [permissions.AllowAny]

    def delete(self, request, pk):
        try:
            obj = AssignTilewebview.objects.get(id_assigntile=pk)
        except AssignTilewebview.DoesNotExist:
            return Response({"status": "error", "message": "Not found"}, status=status.HTTP_404_NOT_FOUND)

        obj.delete()

        return Response({"status": "success", "message": "Deleted successfully"})


# ============================================================
# 7️⃣ TOGGLE ACTIVE / INACTIVE
# ============================================================
class AssignTilewebviewToggleActiveAPIView(APIView):
    authentication_classes = []
    permission_classes = [permissions.AllowAny]

    def patch(self, request, pk):
        try:
            obj = AssignTilewebview.objects.get(id_assigntile=pk)
        except AssignTilewebview.DoesNotExist:
            return Response({"status": "error", "message": "Not found"}, status=status.HTTP_404_NOT_FOUND)

        obj.is_active = not obj.is_active
        obj.save()

        return Response({
            "status": "success",
            "message": "Status updated",
            "data": {"is_active": obj.is_active}
        })
