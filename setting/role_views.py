from rest_framework import permissions
from rest_framework.response import Response
from rest_framework.views import APIView
from django.db.models import Q
from math import ceil

from setting.model import Role
from .serializers import RoleSerializer
from accounts.utils.audit_logs import create_audit_log

# =========================================
# 1️⃣ ADD ROLE
# =========================================

class RoleCreateAPIView(APIView):
    # permission_classes = [permissions.IsAuthenticated]
    authentication_classes = []  # ✅ Ignore all authentication
    permission_classes = [permissions.AllowAny]

    def post(self, request):
        name = request.data.get('name')
        description = request.data.get('description', '')

        # ✅ Validation
        if not name:
            return Response(
                {'status': 'error', 'message': 'Role name is required'},
                status=400
            )

        if Role.objects.filter(name__iexact=name).exists():
            return Response(
                {'status': 'error', 'message': 'Role name already exists'},
                status=400
            )

        # ✅ Payload — force is_active=True and  whichapp="apts"
        payload = {
            "name": name,
            "description": description,
            "whichapp": "apts",   # ✅ Default value
            "is_active": True
        }

        serializer = RoleSerializer(data=payload)
        if serializer.is_valid():
            serializer.save()
            create_audit_log(
                admin_user=request.user if request.user.is_authenticated else None,
                action="ROLE_CREATE",
                details=f"Role created: {name}",
                 whichapp="apts"
            )


            return Response(
                {
                    'status': 'success',
                    'message': 'Role added successfully',
                    'data': serializer.data
                },
                status=201
            )

        return Response(
            {'status': 'error', 'errors': serializer.errors},
            status=400
        )


# =========================================
# 2️⃣ UPDATE ROLE
# =========================================
class RoleUpdateAPIView(APIView):
    # permission_classes = [permissions.IsAuthenticated]
    authentication_classes = []  # ✅ Ignore all authentication
    permission_classes = [permissions.AllowAny]

    def put(self, request, pk):
        try:
            role = Role.objects.get(id_role=pk)
        except Role.DoesNotExist:
            return Response(
                {'status': 'error', 'message': 'Role not found'},
                status=404
            )

        name = request.data.get('name')
        description = request.data.get('description', '')

        # ✅ Validation
        if not name:
            return Response(
                {'status': 'error', 'message': 'Role name is required'},
                status=400
            )

        if Role.objects.filter(name__iexact=name).exclude(id_role=pk).exists():
            return Response(
                {'status': 'error', 'message': 'Role name already exists'},
                status=400
            )

        # ✅ Always ensure whichapp stays "apts"
        payload = {
            "name": name,
            "description": description,
            "whichapp": "apts"
        }

        serializer = RoleSerializer(role, data=payload, partial=True)
        if serializer.is_valid():
            serializer.save()
            create_audit_log(
                    admin_user=request.user if request.user.is_authenticated else None,
                    action="ROLE_UPDATE",
                    details=f"Role updated: {name}",
                     whichapp="apts"
                )

            return Response(
                {
                    'status': 'success',
                    'message': 'Role updated successfully',
                    'data': serializer.data
                },
                status=200
            )

        return Response(
            {'status': 'error', 'errors': serializer.errors},
            status=400
        )

# =========================================
# 3️⃣ GET ROLE BY ID
# =========================================
class RoleDetailAPIView(APIView):
    # permission_classes = [permissions.IsAuthenticated]
    authentication_classes = []  # ✅ Ignore all authentication
    permission_classes = [permissions.AllowAny]

    def get(self, request, pk):
        try:
            role = Role.objects.get(id_role=pk)
        except Role.DoesNotExist:
            return Response({'status': 'error', 'message': 'Role not found'}, status=404)

        serializer = RoleSerializer(role)
        return Response({'status': 'success', 'data': serializer.data})


# =========================================
# 4️⃣ DATA TABLE (Paginated + Search)
# =========================================
class RoleDataTableAPIView(APIView):
    # permission_classes = [permissions.IsAuthenticated]
    authentication_classes = []  # ✅ Ignore all authentication
    permission_classes = [permissions.AllowAny]

 
    def post(self, request):
        page = int(request.data.get("page", 1))
        length = int(request.data.get("length", 10))
        search = request.data.get("search", "")
        is_active = request.data.get("is_active", None)
        user_role = int(request.data.get("id_role", 0))

        queryset = Role.objects.all().order_by("id_role")

        # --------------------------
        # 1️⃣ Apply role restrictions
        # --------------------------
        if user_role == 1:
            exclude_roles = [1]
        elif user_role == 2:
            exclude_roles = [1, 2]
        else:
            exclude_roles = [1, 2, 3]

        queryset = queryset.exclude(id_role__in=exclude_roles)

        # --------------------------
        # 2️⃣ Search filter
        # --------------------------
        if search:
            queryset = queryset.filter(
                Q(name__icontains=search) |
                Q(description__icontains=search)
            )

        # --------------------------
        # 3️⃣ Active filter
        # --------------------------
        if is_active is not None:
            try:
                is_active = int(is_active)
            except:
                pass
            queryset = queryset.filter(is_active=is_active)

        # --------------------------
        # 4️⃣ Pagination
        # --------------------------
        total_records = queryset.count()

        start = (page - 1) * length
        end = start + length

        serializer = RoleSerializer(queryset[start:end], many=True)

        return Response({
            "status": "success",
            "page": page,
            "length": length,
            "total_records": total_records,
            "total_pages": ceil(total_records / length) if length > 0 else 1,
            "data": serializer.data
        })
# =========================================
# 5️⃣ GET ROLE LIST
# =========================================
class AllRoleListAPIView(APIView):
    authentication_classes = []
    permission_classes = [permissions.AllowAny]

    def get(self, request):
        roles = Role.objects.filter(is_active=1).order_by('id_role')
        serializer = RoleSerializer(roles, many=True)
        return Response({'status': 'success', 'data': serializer.data})


# =========================================
# 5️⃣ GET ROLE LIST
# =========================================
class RoleListAPIView(APIView):
    authentication_classes = []
    permission_classes = [permissions.AllowAny]

    def get(self, request):
        user_role_id = int(request.query_params.get('id_role', 0))
        
        # Get the logged-in user's role hierarchy
        try:
            user_role = Role.objects.get(id_role=user_role_id)
            user_hierarchy = user_role.hierarchy
        except Role.DoesNotExist:
            user_hierarchy = 99  # Default to lowest priority if role not found
        
        # Filter roles that have hierarchy greater than the user's hierarchy
        # (higher hierarchy number = lower in the chain)
        if user_role_id == 1:
            roles = Role.objects.filter(is_active=1).order_by("hierarchy", "name")
        else:
            roles = Role.objects.filter(
                is_active=1,
                hierarchy__gt=user_hierarchy
            ).order_by("hierarchy", "name")

        role_list = [
            {
                "id_role": r.id_role, 
                "name": r.name,
                "hierarchy": r.hierarchy,
                "code": r.code
            } 
            for r in roles
        ]

        return Response({
            "status": "success",
            "data": role_list
        })

# =========================================
# 5️⃣ GET ROLE LIST
# =========================================
class getAllBasedRoleUser(APIView):
    authentication_classes = []
    permission_classes = [permissions.AllowAny]

    def get(self, request):
        user_role = int(request.data.get('id_role', 0))
        print(user_role)
        if user_role != 1:
            if user_role == 2:
                exclude_roles = [1, 2]
            else:
                exclude_roles = [1, 2, 3]
       
        roles = Role.objects.filter(is_active=1).exclude(id_role__in=exclude_roles).order_by("id_role")

        role_list = [
            {
                "id_role": r.id_role,
                "name": r.name
            }
            for r in roles
        ]

        return Response({
            "status": "success",
            "data": role_list
        })
    
# =========================================
# 6️⃣ DELETE ROLE
# =========================================
class RoleDeleteAPIView(APIView):
    # permission_classes = [permissions.IsAuthenticated]
    authentication_classes = []  # ✅ Ignore all authentication
    permission_classes = [permissions.AllowAny]

    def delete(self, request, pk):
        try:
            role = Role.objects.get(id_role=pk)
        except Role.DoesNotExist:
            return Response({'status': 'error', 'message': 'Role not found'}, status=404)
        
        role_name = role.name  # store for audit log
        role.delete()

          # ✅ Audit log
        create_audit_log(
            admin_user=request.user if request.user.is_authenticated else None,
            action="ROLE_DELETE",
            details=f"Role deleted: {role_name} (ID: {pk})",
             whichapp="apts"
        )

        return Response({'status': 'success', 'message': 'Role deleted successfully'})


# =========================================
# 7️⃣ TOGGLE ACTIVE / DEACTIVE
# =========================================
class RoleToggleActiveAPIView(APIView):
    # permission_classes = [permissions.IsAuthenticated]
    authentication_classes = []  # ✅ Ignore all authentication
    permission_classes = [permissions.AllowAny]

    def patch(self, request, pk):
        try:
            role = Role.objects.get(id_role=pk)
        except Role.DoesNotExist:
            return Response({'status': 'error', 'message': 'Role not found'}, status=404)

        role.is_active = not role.is_active
        role.save()
        status_text = 'activated' if role.is_active else 'deactivated'
         # ✅ Audit log
        create_audit_log(
            admin_user=request.user if request.user.is_authenticated else None,
            action="ROLE_TOGGLE_ACTIVE",
            details=f"Role {status_text}: {role.name} (ID: {pk})",
             whichapp="apts"
        )
        return Response({
            'status': 'success',
            'message': f'Role {status_text} successfully',
            'data': {'is_active': role.is_active}
        })
