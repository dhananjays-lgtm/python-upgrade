from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status, permissions

from math import ceil

from setting.model import Menu
from .serializers import MenuSerializer
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status, permissions
from math import ceil

from setting.model import Menu, SubMenu
from .serializers import SubMenuSerializer
from rest_framework_simplejwt.authentication import JWTAuthentication
from rest_framework.permissions import IsAuthenticated
# =========================
# Add Menu - POST
# =========================
class MenuCreateAPIView(APIView):
    authentication_classes = [JWTAuthentication]  # Public endpoint
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request):
        menu_name = request.data.get('menu_name')
        menu_icons = request.data.get('menu_icons')
        display_order = request.data.get('display_order')
        whichapp = request.data.get('whichapp')
        # ✅ Validate required fields
        if not menu_name:
            return Response({'status': 'error', 'message': 'Menu Name is required'}, status=status.HTTP_400_BAD_REQUEST)
        if not menu_icons:
            return Response({'status': 'error', 'message': 'Menu Icon is required'}, status=status.HTTP_400_BAD_REQUEST)

        # ✅ Check for duplicate menu name
        if Menu.objects.filter(menu_name__iexact=menu_name).exists():
            return Response({'status': 'error', 'message': 'Menu Name already exists'}, status=status.HTTP_400_BAD_REQUEST)

        # ✅ Prepare data (only the required fields)
        data = {
            'menu_name': menu_name,
            'menu_icons': menu_icons,
            'display_order': display_order,
            'is_active': 1,        # Default
            'whichapp': whichapp,    # Default
        }

        serializer = MenuSerializer(data=data)
        if serializer.is_valid():
            serializer.save()
            return Response({
                'status': 'success',
                'message': 'Menu added successfully',
                'data': serializer.data
            }, status=status.HTTP_201_CREATED)

        return Response({'status': 'error', 'errors': serializer.errors}, status=status.HTTP_400_BAD_REQUEST)

                
# =========================
# Update Menu - PUT
# =========================
class MenuUpdateAPIView(APIView):
    authentication_classes = [JWTAuthentication]  # Public endpoint
    permission_classes = [permissions.IsAuthenticated]

    def put(self, request, pk):
        menu_name = request.data.get('menu_name')
        menu_icons = request.data.get('menu_icons')
        display_order = request.data.get('display_order')
        whichapp = request.data.get('whichapp')
        # ✅ Validate required fields
        if not menu_name:
            return Response({'status': 'error', 'message': 'Menu Name is required'}, status=status.HTTP_400_BAD_REQUEST)
        if not menu_icons:
            return Response({'status': 'error', 'message': 'Menu Icon is required'}, status=status.HTTP_400_BAD_REQUEST)

        # ✅ Check duplicate menu name (excluding current record)
        if Menu.objects.filter(menu_name__iexact=menu_name).exclude(id_menu=pk).exists():
            return Response({'status': 'error', 'message': 'Menu Name already exists'}, status=status.HTTP_400_BAD_REQUEST)

        # ✅ Check if menu exists
        try:
            menu = Menu.objects.get(id_menu=pk)
        except Menu.DoesNotExist:
            return Response({'status': 'error', 'message': 'Menu not found'}, status=status.HTTP_404_NOT_FOUND)

        # ✅ Only update relevant fields
        data = {
            'menu_name': menu_name,
            'menu_icons': menu_icons,
            'whichapp':whichapp,
            'display_order': display_order if display_order is not None else menu.display_order,
        }

        serializer = MenuSerializer(menu, data=data, partial=True)
        if serializer.is_valid():
            serializer.save()
            return Response({
                'status': 'success',
                'message': 'Menu updated successfully',
                'data': serializer.data
            }, status=status.HTTP_200_OK)

        return Response({'status': 'error', 'errors': serializer.errors}, status=status.HTTP_400_BAD_REQUEST)



# =========================
# Get Menu By ID - GET
# =========================
class MenuDetailAPIView(APIView):
    # permission_classes = [permissions.IsAuthenticated]
    authentication_classes = [JWTAuthentication]  # ✅ Ignore all authentication
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request, pk):
        try:
            menu = Menu.objects.get(id_menu=pk)
        except Menu.DoesNotExist:
            return Response({'status': 'error', 'message': 'Menu not found'}, status=status.HTTP_404_NOT_FOUND)

        serializer = MenuSerializer(menu)
        return Response({'status': 'success', 'data': serializer.data})


# =========================
# Get All Menu List - GET
# =========================
class MenuListAPIView(APIView):
    authentication_classes = [JWTAuthentication]  # No authentication
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        # Fetch only active menus
        menus = Menu.objects.filter(is_active=1).order_by('id_menu')
        serializer = MenuSerializer(menus, many=True)
        return Response({
            'status': 'success',
            'message': 'Active menus fetched successfully',
            'data': serializer.data
        }, status=200)

          

# =========================
# Get Menu Data Table - POST (for filters/pagination)
# =========================
class MenuDataTableAPIView(APIView): 
    # permission_classes = [permissions.IsAuthenticated]
    authentication_classes = [JWTAuthentication]  # ✅ Ignore all authentication
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request):
        # Get pagination params
        page = int(request.data.get('page', 1))
        length = int(request.data.get('length', 10))
        id_role = int(request.data.get('id_role', 1)) 
        # Get filters
        search = request.data.get('search', '')
        is_active = request.data.get('is_active', None)

        # Queryset
        menus = Menu.objects.all().order_by('-id_menu')
        if search:
            menus = menus.filter(menu_name__icontains=search)
        if is_active is not None:
            menus = menus.filter(is_active=is_active)

        if id_role == 1:
            menus = menus.filter(whichapp__in=["campuslife", "apts"])
            

        else:
            menus = menus.filter(whichapp="apts")
        # Total records
        total_records = menus.count()

        # Pagination
        start = (page - 1) * length
        end = start + length
        menus_page = menus[start:end]

        # Serialize
        serializer = MenuSerializer(menus_page, many=True)

        # Response
        return Response({
            'status': 'success',
            'page': page,
            'length': length,
            'total_records': total_records,
            'total_pages': ceil(total_records / length),
            'data': serializer.data
        })

# =========================
# Delete Menu - DELETE (Soft delete / hard delete)
# =========================
class MenuDeleteAPIView(APIView):
    # permission_classes = [permissions.IsAuthenticated]
    authentication_classes = [JWTAuthentication]  # ✅ Ignore all authentication
    permission_classes = [permissions.IsAuthenticated]

    def delete(self, request, pk):
        try:
            menu = Menu.objects.get(id_menu=pk)
        except Menu.DoesNotExist:
            return Response({'status': 'error', 'message': 'Menu not found'}, status=status.HTTP_404_NOT_FOUND)

        menu.delete()
        return Response({'status': 'success', 'message': 'Menu deleted successfully'})


# =========================
# Active / Deactive Menu - PATCH
# =========================
class MenuToggleActiveAPIView(APIView):
    # permission_classes = [permissions.IsAuthenticated]
    authentication_classes = [JWTAuthentication]  # ✅ Ignore all authentication
    permission_classes = [permissions.IsAuthenticated]

    def patch(self, request, pk):
        try:
            menu = Menu.objects.get(id_menu=pk)
        except Menu.DoesNotExist:
            return Response({'status': 'error', 'message': 'Menu not found'}, status=status.HTTP_404_NOT_FOUND)

        menu.is_active = not menu.is_active
        menu.save()
        status_text = 'activated' if menu.is_active else 'deactivated'
        return Response({'status': 'success', 'message': f'Menu {status_text} successfully', 'data': {'is_active': menu.is_active}})
