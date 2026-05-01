from rest_framework import serializers
from django.core.files.storage import default_storage

from django.conf import settings
import os
import uuid

from setting.model import AdditionalFeatures, AppTileCategory, AptsAuditLogs, AssignTilewebview, Menu, Role, RolePermission, SubMenu



class RoleSerializer(serializers.ModelSerializer):
    class Meta:
        model = Role
        fields = ['id_role', 'name', 'description', 'whichapp', 'is_active', 'hierarchy', 'code']

class MenuSerializer(serializers.ModelSerializer):
    class Meta:
        model = Menu
        fields = '__all__'

class SubMenuSerializer(serializers.ModelSerializer):
    menu_name = serializers.CharField(source='id_menu.menu_name', read_only=True)

    class Meta:
        model = SubMenu
        fields = [
            'id_submenu',
            'id_menu',
            'submenuname',
            'submenu_path',
            'menu_icons',
            'notify_count',
            'display_order',
            'whichapp',
            'is_active',
            'menu_name',  # Include menu name
        ]


class RolePermissionSerializer(serializers.ModelSerializer):
    role_name = serializers.CharField(source='role.name', read_only=True)
    submenu_name = serializers.CharField(source='submenu.submenuname', read_only=True)

    class Meta:
        model = RolePermission
        fields = '__all__'
        
class AppTileCategorySerializer(serializers.ModelSerializer):
    class Meta:
        model = AppTileCategory
        fields = '__all__'

        

class AdditionalFeaturesSerializer(serializers.ModelSerializer):
    categories = serializers.SerializerMethodField()

    class Meta:
        model = AdditionalFeatures
        fields = [
            "id_apptilefeat",
            "id_apptilecate",
            "categories",      
            "display_type",
            "is_deleted",
            "is_active",
            "created_at",
        ]

    def get_categories(self, obj):
        """
        Convert JSON IDs → Category Names List
        Example:
        id_apptilecate = [1, 4, 5]
        return ["Sports", "Education", "Cultural"]
        """
        if not obj.id_apptilecate:
            return []

        # if id_apptilecate stores JSON string, convert first
        ids = obj.id_apptilecate  
        
        category_names = AppTileCategory.objects.filter(
            id_apptilecate__in=ids,
            is_deleted=False
        ).values_list("category_name", flat=True)

        return list(category_names)
class AssignTilewebviewSerializer(serializers.ModelSerializer):
    web_url = serializers.CharField(source='webUrl', required=False, allow_blank=True, allow_null=True)
    image = serializers.CharField(source='imageUrl', required=False, allow_blank=True, allow_null=True)

    class Meta:
        model = AssignTilewebview
        fields = [
            'id_assigntile',
            'id_apptilecate',
            'web_url',
            'image',
            'whichapp',
            'created_at',
            'is_deleted',
            'is_active',
        ]

    def _save_image(self, file_obj):
        if not file_obj:
            return None
        
        ext = os.path.splitext(file_obj.name)[1] or ''
        unique_name = f"{uuid.uuid4().hex}{ext}"  # e.g., 1.jpg

        # Save file to folder but DO NOT return path
        path = f"assigntilewebview/{unique_name}"
        default_storage.save(path, file_obj)

        # ---- RETURN ONLY FILE NAME ----
        return unique_name

    def create(self, validated_data):
        request = self.context.get('request')
        file_obj = request.FILES.get('image') if request and hasattr(request, 'FILES') else None
        
        if file_obj:
            validated_data['imageUrl'] = self._save_image(file_obj)
        
        return super().create(validated_data)

    def update(self, instance, validated_data):
        request = self.context.get('request')
        file_obj = request.FILES.get('image') if request and hasattr(request, 'FILES') else None
        
        if file_obj:
            validated_data['imageUrl'] = self._save_image(file_obj)
        
        return super().update(instance, validated_data)

    # ⭐ Return full image URL
    def get_image(self, obj):
        if not obj.imageUrl:
            return None
        
        return f"{settings.BASE_URL}/media/assigntilewebview/{obj.imageUrl}"
        


class AuditLogsSerializer(serializers.ModelSerializer):
    full_name = serializers.SerializerMethodField()
    mobile = serializers.SerializerMethodField()
    email = serializers.SerializerMethodField()
    college_name = serializers.SerializerMethodField()
    department_name = serializers.SerializerMethodField()

    class Meta:
        model = AptsAuditLogs
        fields = [
            "id",
            "action",
            "details",
            "login",
            "logout",
            "whichapp",
            "full_name",
            "mobile",
            "email",
            "college_name",
            "department_name",
        ]

    def get_full_name(self, obj):
        user = obj.id_adminuser
        if user:
            return f"{user.first_name} {user.last_name}"
        return None

    def get_mobile(self, obj):
        return obj.id_adminuser.mobile if obj.id_adminuser else None

    def get_email(self, obj):
        return obj.id_adminuser.email if obj.id_adminuser else None

    def get_college_name(self, obj):
        user = obj.id_adminuser
        return user.id_college.college_name if user and user.id_college else None

    def get_department_name(self, obj):
        user = obj.id_adminuser
        return user.id_department.department_name if user and user.id_department else None