from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status, permissions
from math import ceil



from setting.model import AppTileCategory
from setting.serializers import AppTileCategorySerializer


# ============================================================
# 1️⃣ CREATE APP TILE CATEGORY (POST)
# ============================================================
class AppTileCategoryCreateAPIView(APIView):
    authentication_classes = []
    permission_classes = [permissions.AllowAny]

    def post(self, request):
        category_name = request.data.get('category_name')

        if not category_name:
            return Response(
                {'status': 'error', 'message': 'App Tile Category Name is required'},
                status=status.HTTP_400_BAD_REQUEST
            )

        if AppTileCategory.objects.filter(category_name__iexact=category_name).exists():
            return Response(
                {'status': 'error', 'message': 'App Tile Category Name already exists'},
                status=status.HTTP_400_BAD_REQUEST
            )

        data = {
            'category_name': category_name,
            'is_active': 1
        }

        serializer = AppTileCategorySerializer(data=data)
        if serializer.is_valid():
            serializer.save()
            return Response(
                {
                    'status': 'success',
                    'message': 'App Tile Category added successfully',
                    'data': serializer.data
                },
                status=status.HTTP_201_CREATED
            )

        return Response(
            {'status': 'error', 'errors': serializer.errors},
            status=status.HTTP_400_BAD_REQUEST
        )


# ============================================================
# 2️⃣ UPDATE APP TILE CATEGORY (PUT)
# ============================================================
class AppTileCategoryUpdateAPIView(APIView):
    authentication_classes = []
    permission_classes = [permissions.AllowAny]

    def put(self, request, pk):
        category_name = request.data.get('category_name')

        if not category_name:
            return Response(
                {'status': 'error', 'message': 'App Tile Category Name is required'},
                status=status.HTTP_400_BAD_REQUEST
            )

        if AppTileCategory.objects.filter(category_name__iexact=category_name).exclude(
                id_apptilecate=pk).exists():
            return Response(
                {'status': 'error', 'message': 'App Tile Category Name already exists'},
                status=status.HTTP_400_BAD_REQUEST
            )

        try:
            category = AppTileCategory.objects.get(id_apptilecate=pk)
        except AppTileCategory.DoesNotExist:
            return Response(
                {'status': 'error', 'message': 'App Tile Category not found'},
                status=status.HTTP_404_NOT_FOUND
            )

        data = {'category_name': category_name}

        serializer = AppTileCategorySerializer(category, data=data, partial=True)
        if serializer.is_valid():
            serializer.save()
            return Response(
                {
                    'status': 'success',
                    'message': 'App Tile Category updated successfully',
                    'data': serializer.data
                },
                status=status.HTTP_200_OK
            )

        return Response(
            {'status': 'error', 'errors': serializer.errors},
            status=status.HTTP_400_BAD_REQUEST
        )


# ============================================================
# 3️⃣ GET CATEGORY BY ID (GET)
# ============================================================
class AppTileCategoryDetailAPIView(APIView):
    authentication_classes = []
    permission_classes = [permissions.AllowAny]

    def get(self, request, pk):
        try:
            category = AppTileCategory.objects.get(id_apptilecate=pk)
        except AppTileCategory.DoesNotExist:
            return Response(
                {'status': 'error', 'message': 'App Tile Category not found'},
                status=status.HTTP_404_NOT_FOUND
            )

        serializer = AppTileCategorySerializer(category)
        return Response({'status': 'success', 'data': serializer.data})


# ============================================================
# 4️⃣ GET ALL CATEGORIES (GET)
# ============================================================
class AppTileCategoryListAPIView(APIView):
    authentication_classes = []
    permission_classes = [permissions.AllowAny]

    def get(self, request):
        categories = AppTileCategory.objects.filter(is_active=1).order_by('id_apptilecate')
        serializer = AppTileCategorySerializer(categories, many=True)

        return Response({
            'status': 'success',
            'message': 'Active App Tile Categories fetched successfully',
            'data': serializer.data
        }, status=status.HTTP_200_OK)


# ============================================================
# 5️⃣ DATATABLE API (POST)
# ============================================================
class AppTileCategoryDataTableAPIView(APIView):
    authentication_classes = []
    permission_classes = [permissions.AllowAny]

    def post(self, request):
        page = int(request.data.get('page', 1))
        length = int(request.data.get('length', 10))

        search = request.data.get('search', '')
        is_active = request.data.get('is_active', None)

        categories = AppTileCategory.objects.filter(is_deleted=0).order_by('-id_apptilecate')

        if search:
            categories = categories.filter(category_name__icontains=search)

        if is_active is not None:
            categories = categories.filter(is_active=is_active)

        total_records = categories.count()

        start = (page - 1) * length
        end = start + length

        categories_page = categories[start:end]

        serializer = AppTileCategorySerializer(categories_page, many=True)

        return Response({
            'status': 'success',
            'page': page,
            'length': length,
            'total_records': total_records,
            'total_pages': ceil(total_records / length),
            'data': serializer.data
        })


# ============================================================
# 6️⃣ DELETE CATEGORY (DELETE)
# ============================================================
class AppTileCategoryDeleteAPIView(APIView):
    authentication_classes = []
    permission_classes = [permissions.AllowAny]

    def delete(self, request, pk):
        try:
            category = AppTileCategory.objects.get(id_apptilecate=pk)
        except AppTileCategory.DoesNotExist:
            return Response(
                {'status': 'error', 'message': 'App Tile Category not found'},
                status=status.HTTP_404_NOT_FOUND
            )

        category.is_deleted=1
        category.save()


        return Response(
            {'status': 'success', 'message': 'App Tile Category deleted successfully'},
            status=status.HTTP_200_OK
        )


# ============================================================
# 7️⃣ TOGGLE ACTIVE / INACTIVE (PATCH)
# ============================================================
class AppTileCategoryToggleActiveAPIView(APIView):
    authentication_classes = []
    permission_classes = [permissions.AllowAny]

    def patch(self, request, pk):
        try:
            category = AppTileCategory.objects.get(id_apptilecate=pk)
        except AppTileCategory.DoesNotExist:
            return Response(
                {'status': 'error', 'message': 'App Tile Category not found'},
                status=status.HTTP_404_NOT_FOUND
            )

        category.is_active = not category.is_active
        category.save()

        status_text = 'activated' if category.is_active else 'deactivated'

        return Response({
            'status': 'success',
            'message': f'App Tile Category {status_text} successfully',
            'data': {'is_active': category.is_active}
        }, status=status.HTTP_200_OK)
