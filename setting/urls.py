from django.urls import path

from setting.additionalfeatures_views import AdditionalFeaturesCreateAPIView, AdditionalFeaturesDataTableAPIView, AdditionalFeaturesDeleteAPIView, AdditionalFeaturesDetailAPIView, AdditionalFeaturesListAPIView, AdditionalFeaturesToggleActiveAPIView, AdditionalFeaturesUpdateAPIView
from setting.apptilecategory_views import AppTileCategoryCreateAPIView, AppTileCategoryDataTableAPIView, AppTileCategoryDeleteAPIView, AppTileCategoryDetailAPIView, AppTileCategoryListAPIView, AppTileCategoryToggleActiveAPIView, AppTileCategoryUpdateAPIView
from setting.assigntileweb_view import AssignTilewebviewCreateAPIView, AssignTilewebviewDataTableAPIView, AssignTilewebviewDeleteAPIView, AssignTilewebviewDetailAPIView, AssignTilewebviewListAPIView, AssignTilewebviewToggleActiveAPIView, AssignTilewebviewUpdateAPIView
from .menu_views import (
    MenuCreateAPIView,
    MenuUpdateAPIView,
    MenuDetailAPIView,
    MenuListAPIView,
    MenuDataTableAPIView,
    MenuDeleteAPIView,
    MenuToggleActiveAPIView
)

from .submenu_views import (
    SubMenuCreateAPIView,
    SubMenuUpdateAPIView,
    SubMenuDetailAPIView,
    SubMenuDataTableAPIView,
    SubMenuListAPIView,
    SubMenuDeleteAPIView,
    SubMenuToggleActiveAPIView
)

from .role_views import (
    RoleCreateAPIView,
    RoleUpdateAPIView,
    RoleDetailAPIView,
    RoleDataTableAPIView,
    RoleListAPIView,
    RoleDeleteAPIView,
    RoleToggleActiveAPIView,
    AllRoleListAPIView,
    getAllBasedRoleUser
)

from .rolepermission_views import (
    getSidebarMenuAPIView,
    UpdateMenuPermissionAPIView,
    getSubmenRoleUpdatelistAPIView,
    AptsAuditLogsDataTableAPIView
)

app_name = "setting"  # <-- important for namespace if needed

urlpatterns = [
    # Menu APIs
    path('menu/', MenuCreateAPIView.as_view(), name='menu-create'),
    path('menu/<int:pk>/', MenuUpdateAPIView.as_view(), name='menu-update'),
    path('menu/detail/<int:pk>/', MenuDetailAPIView.as_view(), name='menu-detail'),
    path('menu/list/', MenuListAPIView.as_view(), name='menu-list'),
    path('menu/datatable/', MenuDataTableAPIView.as_view(), name='menu-datatable'),
    path('menu/delete/<int:pk>/', MenuDeleteAPIView.as_view(), name='menu-delete'),
    path('menu/toggle-active/<int:pk>/', MenuToggleActiveAPIView.as_view(), name='menu-toggle-active'),

    # SubMenu APIs
    path('submenu/', SubMenuCreateAPIView.as_view(), name='submenu-create'),
    path('submenu/<int:pk>/', SubMenuUpdateAPIView.as_view(), name='submenu-update'),
    path('submenu/detail/<int:pk>/', SubMenuDetailAPIView.as_view(), name='submenu-detail'),
    path('submenu/datatable/', SubMenuDataTableAPIView.as_view(), name='submenu-datatable'),
    path('submenu/list/', SubMenuListAPIView.as_view(), name='submenu-list'),
    path('submenu/delete/<int:pk>/', SubMenuDeleteAPIView.as_view(), name='submenu-delete'),
    path('submenu/toggle-active/<int:pk>/', SubMenuToggleActiveAPIView.as_view(), name='submenu-toggle-active'),


   
    # Role urls
    path('role/', RoleCreateAPIView.as_view(), name='add-role'),
    path('role/<int:pk>/', RoleUpdateAPIView.as_view(), name='update-role'),
    path('role/detail/<int:pk>/', RoleDetailAPIView.as_view(), name='detail-role'),
    path('role/datatable/', RoleDataTableAPIView.as_view(), name='datatable-role'),
    path('role/list/', RoleListAPIView.as_view(), name='list-role'),
    # path('role/list/', getAllBasedRoleUser.as_view(), name='list-role'),
    path('role/alllist/', AllRoleListAPIView.as_view(), name='list-role'),
    path('role/delete/<int:pk>/', RoleDeleteAPIView.as_view(), name='delete-role'),
    path('role/toggle-active/<int:pk>/', RoleToggleActiveAPIView.as_view(), name='toggle-role'),
    

      # role permission urls
    path('getsidebarmenu/',getSidebarMenuAPIView.as_view(), name='getsidebarmenu'),
    path('updatemenupermission/',UpdateMenuPermissionAPIView.as_view(), name='updatemenupermission'),
    path('getsubmenroleupdatelist/',getSubmenRoleUpdatelistAPIView.as_view(), name='getsubmenroleupdatelist'),
    path('getVisitlogsDataTable/',AptsAuditLogsDataTableAPIView.as_view(), name='getVisitlogsDataTable'),

     # Apptilecategory APIs
    path('apptilecategory/', AppTileCategoryCreateAPIView.as_view(), name='apptilecategorycreate'),
    path('apptilecategory/<int:pk>/', AppTileCategoryUpdateAPIView.as_view(), name='apptilecategoryupdate'),
    path('apptilecategory/detail/<int:pk>/', AppTileCategoryDetailAPIView.as_view(), name='apptilecategorydetail'),
    path('apptilecategory/list/', AppTileCategoryListAPIView.as_view(), name='apptilecategorylist'),
    path('apptilecategory/datatable/', AppTileCategoryDataTableAPIView.as_view(), name='apptilecategorydatatable'),
    path('apptilecategory/delete/<int:pk>/', AppTileCategoryDeleteAPIView.as_view(), name='apptilecategorydelete'),
    path('apptilecategory/toggle-active/<int:pk>/', AppTileCategoryToggleActiveAPIView.as_view(), name='apptilecategorytoggle-active'),

    # Additionalfeature APIs
    path('additionalfeature/',AdditionalFeaturesCreateAPIView.as_view(), name='additionalfeaturecreate'),
    path('additionalfeature/<int:pk>/',AdditionalFeaturesUpdateAPIView.as_view(), name='additionalfeatureupdate'),
    path('additionalfeature/detail/<int:pk>/',AdditionalFeaturesDetailAPIView.as_view(), name='additionalfeaturedetail'),
    path('additionalfeature/list/',AdditionalFeaturesListAPIView.as_view(), name='additionalfeaturelist'),
    path('additionalfeature/datatable/',AdditionalFeaturesDataTableAPIView.as_view(), name='additionalfeaturedatatable'),
    path('additionalfeature/delete/<int:pk>/',AdditionalFeaturesDeleteAPIView.as_view(), name='additionalfeaturedelete'),
    path('additionalfeature/toggle-active/<int:pk>/',AdditionalFeaturesToggleActiveAPIView.as_view(), name='additionalfeaturetoggle-active'),


    # AssignTilewebview APIs
    path('assigntilewebview/',AssignTilewebviewCreateAPIView.as_view(), name='assigntilewebviewcreate'),
    path('assigntilewebview/<int:pk>/',AssignTilewebviewUpdateAPIView.as_view(), name='assigntilewebviewupdate'),
    path('assigntilewebview/detail/<int:pk>/',AssignTilewebviewDetailAPIView.as_view(), name='assigntilewebviewdetail'),
    path('assigntilewebview/list/',AssignTilewebviewListAPIView.as_view(), name='assigntilewebviewlist'),
    path('assigntilewebview/datatable/',AssignTilewebviewDataTableAPIView.as_view(), name='assigntilewebviewdatatable'),
    path('assigntilewebview/delete/<int:pk>/',AssignTilewebviewDeleteAPIView.as_view(), name='assigntilewebviewdelete'),
    path('assigntilewebview/toggle-active/<int:pk>/',AssignTilewebviewToggleActiveAPIView.as_view(), name='assigntilewebviewtoggle-active'),

]
