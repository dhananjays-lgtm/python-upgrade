from rest_framework import permissions
from math import ceil
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework import status
from django.db.models import Q
from setting.model import *
from setting.serializers import AuditLogsSerializer


class getSidebarMenuAPIView(APIView):
    # permission_classes = [permissions.IsAuthenticated]
    authentication_classes = []  # ✅ Ignore all authentication
    permission_classes = [permissions.AllowAny]

    def post(self, request):
        try:
            whichapp = request.data.get("whichapp")
            id_role = request.data.get("id_role")
            additional_role = request.data.get("additional_role")
            if not whichapp:
                return Response(
                    {"status": False, "message": "whichapp is required"},
                    status=status.HTTP_400_BAD_REQUEST
                )

            if not id_role:
                return Response(
                    {"status": False, "message": "id_role is required"},
                    status=status.HTTP_400_BAD_REQUEST
                )

            # Submenus allowed for the requested role
            permitted_submenus = RolePermission.objects.filter(
                id_role=id_role,
                view_permit=True
            ).values_list("id_submenu", flat=True)

            # Menu list sorted by display_order
            menus = Menu.objects.filter(
                is_active=1
            ).order_by("display_order", "id_menu")
            if id_role != 1:
                menus = menus.filter(whichapp="apts")
            else:
                menus = menus.filter(whichapp__in=["apts", "campuslife"])
            final_data = []

            for menu in menus:
                submenus = SubMenu.objects.filter(
                    id_menu=menu.id_menu,
                    is_active=1
                ).order_by("display_order", "id_submenu")
                
                submenu_list = []

                for sm in submenus:
                    try: 
                        rp = RolePermission.objects.get(id_role=id_role, id_submenu=sm.id_submenu)
                        if rp.view_permit == 1:

                            # ✅ If role is NOT 4 → hide mentorstudents
                            if str(additional_role) != "4" and sm.submenu_path == "/accounts/mentorstudents":
                                continue

                            

                            submenu_list.append({
                                "id_submenu": sm.id_submenu,
                                "name": sm.submenuname,
                                "add": rp.add_permit,
                                "edit": rp.edit_permit,
                                "delete": rp.delete_permit,
                                "view": rp.view_permit,
                                "icon": sm.menu_icons,
                                "path": sm.submenu_path,
                            })
                    except RolePermission.DoesNotExist:
                        # Submenu not permitted, skip
                        continue

                if submenu_list:
                    final_data.append({
                        "id_menu": menu.id_menu,
                        "menu_name": menu.menu_name,
                        "menu_icon": menu.menu_icons,
                        "menu_path": menu.menu_path,
                        "submenus": submenu_list
                    })

            return Response({
                "status": True,
                "message": "Menu fetched successfully",
                "data": final_data
            })

        except Exception as e:
            return Response({
                "status": False,
                "message": str(e)
            }, status=500)



class UpdateMenuPermissionAPIView(APIView):
    authentication_classes = []
    permission_classes = [permissions.AllowAny]

    def post(self, request):
        try:
            id_role = request.data.get("id_role")
            submenu_id = request.data.get("submenu_id")

            view = request.data.get("view", False)
            add = request.data.get("add", False)
            edit = request.data.get("edit", False)
            delete = request.data.get("delete", False)

            if not id_role or not submenu_id:
                return Response(
                    {"status": "error", "message": "id_role and submenu_id are required"},
                    status=400,
                )

            # ✅ Fetch actual FK objects
            try:
                role_obj = Role.objects.get(id_role=id_role)
            except Role.DoesNotExist:
                return Response({"status": "error", "message": "Role not found"}, status=404)

            try:
                submenu_obj = SubMenu.objects.get(id_submenu=submenu_id)
            except SubMenu.DoesNotExist:
                return Response({"status": "error", "message": "Submenu not found"}, status=404)

            # ✅ Use correct FK fields
            permission, created = RolePermission.objects.update_or_create(
                id_role=role_obj,
                id_submenu=submenu_obj,
                defaults={
                    "view_permit": view,
                    "add_permit": add,
                    "edit_permit": edit,
                    "delete_permit": delete,
                    'whichapp': 'campuslife'
                },
            )

            return Response({
                "status": "success",
                "message": "Inserted" if created else "Updated",
                "data": {
                    "role_id": id_role,
                    "submenu_id": submenu_id,
                    "view_permit": permission.view_permit,
                    "add_permit": permission.add_permit,
                    "edit_permit": permission.edit_permit,
                    "delete_permit": permission.delete_permit,
                }
            })

        except Exception as e:
            return Response({"status": "error", "message": str(e)}, status=500)

        
class getSubmenRoleUpdatelistAPIView(APIView):
    authentication_classes = []
    permission_classes = [permissions.AllowAny]

    def post(self, request):
        try:
            id_role = request.data.get("id_role")

            if not id_role:
                return Response({"status": "error", "message": "id_role is required"}, status=400)

            try:
                role = Role.objects.get(id_role=id_role)
            except Role.DoesNotExist:
                return Response({"status": "error", "message": "Role not found"}, status=404)

            submenus = SubMenu.objects.all().order_by("display_order")
            submenus = submenus.filter(is_active=1)
            if id_role != 1:
                submenus = submenus.filter(whichapp="apts")
            
            permissions = RolePermission.objects.filter(id_role=id_role)
            perm_map = {perm.id_submenu.id_submenu: perm for perm in permissions}

            result = []
            for sm in submenus:
                perm = perm_map.get(sm.id_submenu)

                result.append({
                    "id_submenu": sm.id_submenu,
                    "submenuname": sm.submenuname,
                    "view_permit": perm.view_permit if perm else False,
                    "add_permit": perm.add_permit if perm else False,
                    "edit_permit": perm.edit_permit if perm else False,
                    "delete_permit": perm.delete_permit if perm else False,
                })

            return Response({
                "status": "success",
                "role": {
                    "id_role": role.id_role,
                    "name": role.name
                },
                "data": result
            })

        except Exception as e:
            return Response({"status": "error", "message": str(e)}, status=500)
        

class AptsAuditLogsDataTableAPIView(APIView):
    authentication_classes = []
    permission_classes = [permissions.AllowAny]

    def post(self, request):
        page = int(request.data.get("page", 1))
        length = int(request.data.get("length", 10))
        search = request.data.get("search", "").strip()
        whichapp = request.data.get("whichapp", "campuslife")

        # Base queryset (JOIN happens automatically)
        audit_logs = (
            AptsAuditLogs.objects
            .select_related(
                "id_adminuser",
                "id_adminuser__id_college",
                "id_adminuser__id_department"
            )
            .filter(whichapp=whichapp)
            .order_by("-id")
        )

        # 🔍 Search filter
        if search:
            audit_logs = audit_logs.filter(
                Q(id_adminuser__first_name__icontains=search) |
                Q(id_adminuser__last_name__icontains=search) |
                Q(id_adminuser__email__icontains=search) |
                Q(action__icontains=search)
            )

        # Pagination
        total_records = audit_logs.count()
        start = (page - 1) * length
        end = start + length
        audit_logs_page = audit_logs[start:end]

        serializer = AuditLogsSerializer(audit_logs_page, many=True)

        return Response({
            "status": "success",
            "page": page,
            "length": length,
            "total_records": total_records,
            "total_pages": ceil(total_records / length),
            "data": serializer.data
        }, status=status.HTTP_200_OK)