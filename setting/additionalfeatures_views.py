# ============================
# CLEAN & FIXED VIEWS FOR AdditionalFeatures
# ============================

from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status, permissions
from math import ceil

from setting.serializers import AdditionalFeaturesSerializer
from setting.model import AdditionalFeatures


# ============================================================
# 1️⃣ CREATE AdditionalFeatures - POST
# ============================================================
class AdditionalFeaturesCreateAPIView(APIView):
    authentication_classes = []
    permission_classes = [permissions.AllowAny]

    def post(self, request):
        id_apptilecate = request.data.get('id_apptilecate')  # JSON array
        display_type = request.data.get('display_type')

        if not id_apptilecate:
            return Response({'status': 'error', 'message': 'id_apptilecate is required'}, status=400)

        if not display_type:
            return Response({'status': 'error', 'message': 'Display Type is required'}, status=400)

        # Check duplicate based on display_type
        if AdditionalFeatures.objects.filter(display_type__iexact=display_type).exists():
            return Response({'status': 'error', 'message': 'Display Type already exists'}, status=400)

        data = {
            'id_apptilecate': id_apptilecate,
            'display_type': display_type,
            'is_active': 1
        }

        serializer = AdditionalFeaturesSerializer(data=data)
        if serializer.is_valid():
            serializer.save()
            return Response({
                'status': 'success',
                'message': 'Additional Feature added successfully',
                'data': serializer.data
            }, status=201)

        return Response({'status': 'error', 'errors': serializer.errors}, status=400)


# ============================================================
# 2️⃣ UPDATE AdditionalFeatures - PUT
# ============================================================
class AdditionalFeaturesUpdateAPIView(APIView):
    authentication_classes = []
    permission_classes = [permissions.AllowAny]

    def put(self, request, pk):
        id_apptilecate = request.data.get('id_apptilecate')
        display_type = request.data.get('display_type')

        if not id_apptilecate:
            return Response({'status': 'error', 'message': 'id_apptilecate is required'}, status=400)

        if not display_type:
            return Response({'status': 'error', 'message': 'Display Type is required'}, status=400)

        try:
            additional = AdditionalFeatures.objects.get(id_apptilefeat=pk)
        except AdditionalFeatures.DoesNotExist:
            return Response({'status': 'error', 'message': 'Additional Feature not found'}, status=404)

        # Update fields
        data = {
            'id_apptilecate': id_apptilecate,
            'display_type': display_type
        }

        serializer = AdditionalFeaturesSerializer(additional, data=data, partial=True)
        if serializer.is_valid():
            serializer.save()
            return Response({
                'status': 'success',
                'message': 'Additional Feature updated successfully',
                'data': serializer.data
            })

        return Response({'status': 'error', 'errors': serializer.errors}, status=400)


# ============================================================
# 3️⃣ GET By ID - GET
# ============================================================
class AdditionalFeaturesDetailAPIView(APIView):
    authentication_classes = []
    permission_classes = [permissions.AllowAny]

    def get(self, request, pk):
        try:
            additional = AdditionalFeatures.objects.get(id_apptilefeat=pk)
        except AdditionalFeatures.DoesNotExist:
            return Response({'status': 'error', 'message': 'Additional Feature not found'}, status=404)

        serializer = AdditionalFeaturesSerializer(additional)
        return Response({'status': 'success', 'data': serializer.data})


# ============================================================
# 4️⃣ GET LIST - GET
# ============================================================
class AdditionalFeaturesListAPIView(APIView):
    authentication_classes = []
    permission_classes = [permissions.AllowAny]

    def get(self, request):
        additional_list = AdditionalFeatures.objects.filter(is_active=1).order_by('id_apptilefeat')
        serializer = AdditionalFeaturesSerializer(additional_list, many=True)

        return Response({
            'status': 'success',
            'message': 'Active Additional Features fetched successfully',
            'data': serializer.data
        })


# ============================================================
# 5️⃣ DATATABLE with Filters - POST
# ============================================================
class AdditionalFeaturesDataTableAPIView(APIView):
    authentication_classes = []
    permission_classes = [permissions.AllowAny]

    def post(self, request):
        try:
            # ---------------- PAGINATION ----------------
            page = int(request.data.get('page', 1))
            length = int(request.data.get('length', 10))

            # ---------------- FILTERS ----------------
            search = request.data.get('search', '')
            is_active = request.data.get('is_active', None)
            display_type = request.data.get('display_type', None)  # can be string or array

            queryset = AdditionalFeatures.objects.all().order_by('-id_apptilefeat')

            # ---------------- SEARCH FILTER ----------------
            if search:
                queryset = queryset.filter(display_type__icontains=search)

            # ---------------- DISPLAY_TYPE FILTER ----------------
            if display_type:
                if isinstance(display_type, list):
                    queryset = queryset.filter(display_type__in=display_type)
                else:
                    queryset = queryset.filter(display_type=display_type)

            # ---------------- ACTIVE FILTER ----------------
            if is_active is not None:
                queryset = queryset.filter(is_active=is_active)

            # ---------------- PAGINATION LOGIC ----------------
            total_records = queryset.count()
            start = (page - 1) * length
            end = start + length
            page_items = queryset[start:end]

            # ---------------- SERIALIZE ----------------
            serializer = AdditionalFeaturesSerializer(page_items, many=True)

            # ---------------- RESPONSE ----------------
            return Response({
                'status': 'success',
                'page': page,
                'length': length,
                'total_records': total_records,
                'total_pages': ceil(total_records / length),
                'data': serializer.data
            })

        except Exception as e:
            return Response({
                'status': 'error',
                'message': str(e),
                'data': []
            })


# ============================================================
# 6️⃣ DELETE (SOFT DELETE)
# ============================================================
class AdditionalFeaturesDeleteAPIView(APIView):
    authentication_classes = []
    permission_classes = [permissions.AllowAny]

    def delete(self, request, pk):
        try:
            additional = AdditionalFeatures.objects.get(id_apptilefeat=pk)
        except AdditionalFeatures.DoesNotExist:
            return Response({'status': 'error', 'message': 'Additional Feature not found'}, status=404)

        # Soft delete
        additional.is_deleted = True
        additional.is_active = False
        additional.save()

        return Response({'status': 'success', 'message': 'Additional Feature deleted successfully'})


# ============================================================
# 7️⃣ ACTIVE / DEACTIVE - PATCH
# ============================================================
class AdditionalFeaturesToggleActiveAPIView(APIView):
    authentication_classes = []
    permission_classes = [permissions.AllowAny]

    def patch(self, request, pk):
        try:
            additional = AdditionalFeatures.objects.get(id_apptilefeat=pk)
        except AdditionalFeatures.DoesNotExist:
            return Response({'status': 'error', 'message': 'Additional Feature not found'}, status=404)

        additional.is_active = not additional.is_active
        additional.save()

        status_text = 'activated' if additional.is_active else 'deactivated'

        return Response({
            'status': 'success',
            'message': f'Additional Feature {status_text} successfully',
            'data': {'is_active': additional.is_active}
        })
