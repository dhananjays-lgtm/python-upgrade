from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status, permissions
from math import ceil

from setting.model import Menu, SubMenu
from .serializers import SubMenuSerializer
from rest_framework_simplejwt.authentication import JWTAuthentication
from rest_framework.permissions import IsAuthenticated

# =========================
# 1️⃣ Add Submenu - POST
# =========================

class SubMenuCreateAPIView(APIView):
    # permission_classes = [permissions.AllowAny]
    authentication_classes = [JWTAuthentication]
    permission_classes = [permissions.AllowAny]
    def post(self, request):
        submenuname = request.data.get('submenuname')
        submenu_path = request.data.get('submenu_path')
        menu_icons = request.data.get('menu_icons')
        display_order = request.data.get('display_order')
        id_menu = request.data.get('id_menu')
        notify_count = request.data.get('notify_count', 0)
        whichapp = request.data.get('whichapp')
        # Default values
        is_active = 1
        # --- Validations ---
        if not submenuname:
            return Response({'status': 'error', 'message': 'Submenu Name is required'}, status=400)
        if not submenu_path:
            return Response({'status': 'error', 'message': 'Submenu Path is required'}, status=400)
        if not menu_icons:
            return Response({'status': 'error', 'message': 'Menu Icon is required'}, status=400)
        if display_order is None or display_order == "":
            return Response({'status': 'error', 'message': 'Display Order is required'}, status=400)
        if not id_menu:
            return Response({'status': 'error', 'message': 'Menu ID is required'}, status=400)

        # Validate menu
        try:
            Menu.objects.get(id_menu=id_menu)
        except Menu.DoesNotExist:
            return Response({'status': 'error', 'message': 'Invalid Menu ID'}, status=400)

        # Check duplicates
        if SubMenu.objects.filter(submenuname__iexact=submenuname, id_menu=id_menu).exists():
            return Response({'status': 'error', 'message': 'Submenu already exists under this menu'}, status=400)

        # --- Prepare data ---
        data = request.data.copy()
        data['whichapp'] = whichapp
        data['is_active'] = is_active
        data['notify_count'] = notify_count

        # --- Save submenu ---
        serializer = SubMenuSerializer(data=data)
        if serializer.is_valid():
            serializer.save()
            return Response({
                'status': 'success',
                'message': 'Submenu added successfully',
                'data': serializer.data
            }, status=201)

        return Response({'status': 'error', 'errors': serializer.errors}, status=400)


# =========================
# 2️⃣ Update Submenu - PUT
# =========================
class SubMenuUpdateAPIView(APIView):
    # permission_classes = [permissions.AllowAny]
    authentication_classes = [JWTAuthentication]   # ✅ Ignore all authentication
    permission_classes = [permissions.AllowAny]

    def put(self, request, pk):
        submenuname = request.data.get('submenuname')
        submenu_path = request.data.get('submenu_path')
        menu_icons = request.data.get('menu_icons')
        display_order = request.data.get('display_order')
        id_menu = request.data.get('id_menu')
        whichapp = request.data.get('whichapp')

        # Default values
    
        notify_count = request.data.get('notify_count', 0)

        # --- Validations ---
        if not submenuname:
            return Response({'status': 'error', 'message': 'Submenu Name is required'}, status=400)
        if not submenu_path:
            return Response({'status': 'error', 'message': 'Submenu Path is required'}, status=400)
        if not menu_icons:
            return Response({'status': 'error', 'message': 'Menu Icon is required'}, status=400)
        if display_order is None or display_order == "":
            return Response({'status': 'error', 'message': 'Display Order is required'}, status=400)
        if not id_menu:
            return Response({'status': 'error', 'message': 'Menu ID is required'}, status=400)

        # --- Validate menu existence ---
        try:
            Menu.objects.get(id_menu=id_menu)
        except Menu.DoesNotExist:
            return Response({'status': 'error', 'message': 'Invalid Menu ID'}, status=400)

        # --- Validate submenu existence ---
        try:
            submenu = SubMenu.objects.get(id_submenu=pk)
        except SubMenu.DoesNotExist:
            return Response({'status': 'error', 'message': 'Submenu not found'}, status=404)

        # --- Check for duplicate submenu name in same menu ---
        if SubMenu.objects.filter(submenuname__iexact=submenuname, id_menu=id_menu).exclude(id_submenu=pk).exists():
            return Response({'status': 'error', 'message': 'Submenu already exists under this menu'}, status=400)

        # --- Prepare data for update ---
        data = request.data.copy()
        data['whichapp'] = whichapp
        data['is_active'] = 1
        data['notify_count'] = notify_count

        # --- Update and save ---
        serializer = SubMenuSerializer(submenu, data=data, partial=True)
        if serializer.is_valid():
            serializer.save()
            return Response({
                'status': 'success',
                'message': 'Submenu updated successfully',
                'data': serializer.data
            }, status=200)

        return Response({'status': 'error', 'errors': serializer.errors}, status=400)


# =========================
# 3️⃣ Get Submenu By ID - GET
# =========================
class SubMenuDetailAPIView(APIView):
    # permission_classes = [permissions.AllowAny]
    authentication_classes = [JWTAuthentication]   # ✅ Ignore all authentication
    permission_classes = [permissions.AllowAny]

    def get(self, request, pk):
        try:
            submenu = SubMenu.objects.get(id_submenu=pk)
        except SubMenu.DoesNotExist:
            return Response({'status': 'error', 'message': 'Submenu not found'}, status=404)

        serializer = SubMenuSerializer(submenu)
        return Response({'status': 'success', 'data': serializer.data})


# =========================
# 4️⃣ Get Submenu Data Table - POST
# =========================
from math import ceil
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import permissions

class SubMenuDataTableAPIView(APIView):
    authentication_classes = [JWTAuthentication]   # ✅ No auth for now
    permission_classes = [permissions.AllowAny]

    def post(self, request):
        page = int(request.data.get('page', 1))
        length = int(request.data.get('length', 10))
        search = request.data.get('search', '')
        is_active = request.data.get('is_active', None)
        id_menu = request.data.get('id_menu', None)
        id_role = int(request.data.get('id_role', 1)) 
        # ✅ Fetch all submenus with their related Menu (JOIN)
        submenus = SubMenu.objects.select_related('id_menu').all().order_by('-id_submenu')

        if search:
            submenus = submenus.filter(submenuname__icontains=search)
        if id_menu:
            submenus = submenus.filter(id_menu=id_menu)
        if is_active is not None:
            submenus = submenus.filter(is_active=is_active)
       
        total_records = submenus.count()
        start = (page - 1) * length
        end = start + length
        submenus_page = submenus[start:end]

        serializer = SubMenuSerializer(submenus_page, many=True)

        return Response({
            'status': 'success',
            'page': page,
            'length': length,
            'total_records': total_records,
            'total_pages': ceil(total_records / length) if length > 0 else 1,
            'data': serializer.data,
        })



# =========================
# 5️⃣ Get All Submenu List - GET
# =========================
class SubMenuListAPIView(APIView):
    # permission_classes = [permissions.AllowAny]
    authentication_classes = [JWTAuthentication]   # ✅ Ignore all authentication
    permission_classes = [permissions.AllowAny]

    def get(self, request):
        submenus = SubMenu.objects.all()
        serializer = SubMenuSerializer(submenus, many=True)
        return Response({'status': 'success', 'data': serializer.data})


# =========================
# 6️⃣ Delete Submenu - DELETE
# =========================
class SubMenuDeleteAPIView(APIView):
    # permission_classes = [permissions.AllowAny]
    authentication_classes = [JWTAuthentication]   # ✅ Ignore all authentication
    permission_classes = [permissions.AllowAny]

    def delete(self, request, pk):
        try:
            submenu = SubMenu.objects.get(id_submenu=pk)
        except SubMenu.DoesNotExist:
            return Response({'status': 'error', 'message': 'Submenu not found'}, status=404)

        submenu.delete()
        return Response({'status': 'success', 'message': 'Submenu deleted successfully'})


# =========================
# 7️⃣ Toggle Active/Deactive Submenu - PATCH
# =========================
class SubMenuToggleActiveAPIView(APIView):
    # permission_classes = [permissions.AllowAny]
    authentication_classes = [JWTAuthentication]   # ✅ Ignore all authentication
    permission_classes = [permissions.AllowAny]

    def patch(self, request, pk):
        try:
            submenu = SubMenu.objects.get(id_submenu=pk)
        except SubMenu.DoesNotExist:
            return Response({'status': 'error', 'message': 'Submenu not found'}, status=404)

        submenu.is_active = not submenu.is_active
        submenu.save()
        status_text = 'activated' if submenu.is_active else 'deactivated'
        return Response({'status': 'success', 'message': f'Submenu {status_text} successfully', 'data': {'is_active': submenu.is_active}})
