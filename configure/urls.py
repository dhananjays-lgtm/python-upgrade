from django.urls import path
from .sms_setup_views import SMSConfigCreateUpdateAPIView, SMSConfigListAPIView
from .email_setup_views import EmailConfigCreateUpdateAPIView, EmailConfigListAPIView
from .general_setup_views import GeneralConfigureCreateUpdateAPIView, GeneralConfigureListAPIView
from .notification_setup_views import NotificationConfigureCreateUpdateAPIView, NotificationConfigureListAPIView
from .s3bucket_setup_views import S3bucketConfigureCreateUpdateAPIView, S3bucketConfigureListAPIView

urlpatterns = [

    # SMS Setup URLs
    path('smssetup/', SMSConfigCreateUpdateAPIView.as_view(), name='sms-create-update'),
    path('smssetup/list/', SMSConfigListAPIView.as_view(), name='sms-list'),

    # Email Setup URLs
    path('emailsetup/', EmailConfigCreateUpdateAPIView.as_view(), name='email-create-update'),
    path('emailsetup/list/', EmailConfigListAPIView.as_view(), name='email-list'),

    #generic notification configure URLs

    path('generalsetup/', GeneralConfigureCreateUpdateAPIView.as_view(), name='general-create-update'),
    path('generalsetup/list/', GeneralConfigureListAPIView.as_view(), name='general-list'),

    #notify configure URLs

    path('notificationsetup/', NotificationConfigureCreateUpdateAPIView.as_view(), name='notification-create-update'),
    path('notificationsetup/list/', NotificationConfigureListAPIView.as_view(), name='notification-list'),

    # S3 Bucket Setup URLs

    path('s3bucketsetup/', S3bucketConfigureCreateUpdateAPIView.as_view(), name='s3bucket-create-update'),
    path('s3bucketsetup/list/', S3bucketConfigureListAPIView.as_view(), name='s3bucket-list'),
]