from django.db import models




class Role(models.Model):
    id_role = models.AutoField(primary_key=True)
    name = models.CharField(max_length=100, unique=True, help_text="Role name e.g., Student, Mentor")
    description = models.TextField(blank=True, null=True, help_text="Role description")
    whichapp = models.CharField(max_length=100, blank=True, null=True)
    is_active = models.BooleanField(default=True, help_text="Active/Inactive flag")
    hierarchy = models.IntegerField(default=99, help_text="Role hierarchy level (lower = more powerful)")
    code = models.CharField(max_length=50, blank=True, null=True, help_text="Role code e.g., stations-admin, super-admin")

    class Meta:
        db_table = "roles"
        verbose_name = "Role"
        verbose_name_plural = "Roles"

    def __str__(self):
        return self.name


class Menu(models.Model):
    id_menu = models.AutoField(primary_key=True)
    menu_name = models.CharField(max_length=150)
    menu_icons = models.CharField(max_length=255)
    is_active = models.IntegerField(blank=True, null=True)
    display_order = models.IntegerField(blank=True, null=True)
    whichapp = models.CharField(max_length=45, blank=True, null=True)
    menu_path = models.CharField(max_length=45, blank=True, null=True)

    class Meta:
        db_table = "apts_menu"
        verbose_name = "Menu"
        verbose_name_plural = "Menus"
        ordering = ["id_menu"]

    def __str__(self):
        return self.menu_name


class SubMenu(models.Model):
    id_submenu = models.AutoField(primary_key=True)
    id_menu = models.ForeignKey('Menu', models.DO_NOTHING, db_column='id_menu')
    submenuname = models.CharField(max_length=150)
    submenu_path = models.CharField(max_length=100, blank=True, null=True)
    menu_icons = models.CharField(max_length=100, blank=True, null=True)
    display_order = models.IntegerField(blank=True, null=True)
    notify_count = models.IntegerField(blank=True, null=True)
    is_active = models.IntegerField(blank=True, null=True)
    whichapp = models.CharField(max_length=45, blank=True, null=True)

    class Meta:
        db_table = "apts_submenu"
        verbose_name = "SubMenu"
        verbose_name_plural = "SubMenus"
        ordering = ["display_order"]

    def __str__(self):
        return f"{self.submenuname} ({self.menu.menu_name})"


class RolePermission(models.Model):
    id_rolepermit = models.AutoField(primary_key=True)
    id_role = models.ForeignKey(Role, db_column="id_role", on_delete=models.CASCADE, related_name="permissions")
    id_submenu = models.ForeignKey(SubMenu, db_column="id_submenu", on_delete=models.CASCADE, related_name="role_permissions")
    view_permit = models.BooleanField(default=False)
    edit_permit = models.BooleanField(default=False)
    add_permit = models.BooleanField(default=False)
    delete_permit = models.BooleanField(default=False)
    whichapp = models.CharField(max_length=45, blank=True, null=True)
    class Meta:
        db_table = "apts_role_permissions"
        verbose_name = "Role Permission"
        verbose_name_plural = "Role Permissions"
        unique_together = ("id_role", "id_submenu")  # <-- use correct field names

    def __str__(self):
        return f"{self.id_role.name} - {self.id_submenu.submenuname}"


class AppTileCategory(models.Model):
    id_apptilecate = models.AutoField(primary_key=True)
    category_name = models.CharField(max_length=50)
    created_at = models.DateTimeField(auto_now_add=True)
    is_deleted = models.BooleanField(default=False)
    is_active = models.BooleanField(default=False)

    class Meta:
        db_table = "apts_apptilecategory"
        verbose_name = "AppTileCategory"
        verbose_name_plural = "AppTileCategory"
        ordering = ["id_apptilecate"]

    def __str__(self):
        return str(self.category_name)
     


class AdditionalFeatures(models.Model):
    id_apptilefeat = models.AutoField(primary_key=True)
    id_apptilecate = models.JSONField()  
    display_type = models.CharField(max_length=50)
    created_at = models.DateTimeField(auto_now_add=True)
    is_deleted = models.BooleanField(default=False)
    is_active = models.BooleanField(default=False)

    class Meta:
        db_table = "apts_additfeatures"
        verbose_name = "AdditionalFeatures"
        verbose_name_plural = "AdditionalFeatures"
        ordering = ["id_apptilefeat"]

    def __str__(self):
        return str(self.id_apptilefeat)
    

class AssignTilewebview(models.Model):
    id_assigntile = models.AutoField(primary_key=True)
    id_apptilecate = models.ForeignKey(AppTileCategory, db_column="id_apptilecate", on_delete=models.CASCADE, related_name="AppTileCategory")
    webUrl = models.TextField(blank=True, null=True)
    imageUrl = models.TextField(blank=True, null=True)
    whichapp = models.CharField(max_length=45, blank=True, null=True)    
    created_at = models.DateTimeField(auto_now_add=True)
    is_deleted = models.BooleanField(default=False)
    is_active = models.BooleanField(default=False)

    class Meta:
        db_table = "apts_assigntilewebview"
        verbose_name = "AssignTilewebview"
        verbose_name_plural = "AssignTilewebview"
        ordering = ["id_apptilecate"]

    def __str__(self):
        return str(self.id_apptilecate)
    
class AptsAuditLogs(models.Model):

    id = models.AutoField(primary_key=True)

    id_adminuser = models.ForeignKey(
        "accounts.AdminUsers",
        db_column="id_adminuser",
        on_delete=models.CASCADE,
        related_name="audit_logs"
    )

    id_submenu = models.ForeignKey(
        SubMenu,
        db_column="id_submenu",
        on_delete=models.SET_NULL,
        related_name="audit_logs",
        blank=True,
        null=True
    )

    action = models.CharField(max_length=100)
    details = models.TextField(blank=True, null=True)
    login = models.DateTimeField(blank=True, null=True)
    logout = models.DateTimeField(blank=True, null=True)
    whichapp = models.CharField(max_length=20, blank=True, null=True)

    class Meta:
        db_table = "apts_auditlogs"
        ordering = ["id"]
