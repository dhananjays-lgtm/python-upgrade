from django.db import models

# ========================
# Email Configuration Model
# ========================
class EmailConfig(models.Model):
    id = models.AutoField(primary_key=True)
    email_host = models.CharField(max_length=255, help_text="SMTP host, e.g., smtp.gmail.com")
    email_port = models.IntegerField(help_text="SMTP port, e.g., 587")
    email_host_user = models.EmailField(help_text="SMTP email user")
    email_host_password = models.CharField(max_length=255, help_text="SMTP password or app-specific password")
    use_tls = models.BooleanField(default=True, help_text="Enable TLS")
    use_ssl = models.BooleanField(default=False, help_text="Enable SSL")
    default_from_email = models.CharField(max_length=255, help_text="Default from email")
    is_active = models.BooleanField(default=True, help_text="Active configuration")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "apts_emailconfig"
        verbose_name = "Email Configuration"
        verbose_name_plural = "Email Configurations"

    def __str__(self):
        return f"{self.email_host_user} ({'Active' if self.is_active else 'Inactive'})"


# ========================
# SMS Configuration Model
# ========================
class SMSConfig(models.Model):
    id = models.AutoField(primary_key=True)
    sms_path = models.TextField(blank=True, null=True, help_text="SMS API URL")
    sender_id = models.CharField(max_length=255, blank=True, null=True, help_text="SID / Sender ID")
    api_key = models.CharField(max_length=255, blank=True, null=True, help_text="API Key")
    user_name = models.CharField(max_length=255, blank=True, null=True, help_text="SMS user_name")
    password = models.CharField(max_length=255, blank=True, null=True, help_text="SMS password if required")
    is_active = models.BooleanField(default=True, help_text="SMS Active & Inactive")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "sms_config"
        verbose_name = "SMS Configuration"
        verbose_name_plural = "SMS Configurations"

    def __str__(self):
        return f"{self.sender_id} - {'Active' if self.is_active else 'Inactive'}"

class NotificationConfigure(models.Model):
    notify_app_id = models.CharField(
        max_length=200, 
        blank=True, 
        null=True, 
        help_text="Notification App ID (e.g., OneSignal)"
    )
    notify_rest_api_key = models.CharField(
        max_length=500, 
        blank=True, 
        null=True, 
        help_text="Notification REST API Key"
    )
    notify_user_auth_key = models.CharField(
        max_length=500, 
        blank=True, 
        null=True, 
        help_text="Notification User Auth Key (optional)"
    )
    
    is_active = models.BooleanField(default=True, help_text="Active configuration")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"Notification Configure{self.id}"

    class Meta:
        db_table = "notification_configure"
        verbose_name = "Notification Configure"
        verbose_name_plural = "Notification Configure"

class S3bucketConfigure(models.Model):
    s3_bucket_name = models.CharField(
        max_length=255, 
        blank=True, 
        null=True, 
        help_text="AWS S3 Bucket Name"
    )
    s3_access_key_id = models.CharField(
        max_length=255, 
        blank=True, 
        null=True, 
        help_text="AWS Access Key ID"
    )
    whichapp = models.CharField(max_length=45, blank=True, null=True)
    s3_secret_access_key = models.CharField(
        max_length=255, 
        blank=True, 
        null=True, 
        help_text="AWS Secret Access Key"
    )
    s3_region_name = models.CharField(
        max_length=100, 
        blank=True, 
        null=True, 
        help_text="AWS Region"
    )
    s3_base_url = models.CharField(
        max_length=500, 
        blank=True, 
        null=True, 
        help_text="Base URL or CDN endpoint"
    )
    is_active = models.BooleanField(
        default=True, 
        help_text="Active configuration"
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return self.s3_bucket_name or f"S3 Configuration {self.id}"

    class Meta:
        db_table = "apts_s3bucketConfig"
        verbose_name = "Apts S3bucket Configure"
        verbose_name_plural = "Apts S3bucket Configure"
        
class GeneralConfigure(models.Model):
   
    otp_seconds = models.IntegerField(help_text="Otp Seconds, e.g., 120",default=120)
    force_logout = models.IntegerField(help_text="force logout , e.g., 120",default=120)   
    certificate = models.TextField(blank=True, null=True, help_text="Certificate Upload type")
    map_key = models.TextField(blank=True, null=True, help_text="MAP Keymapys API Key")
    usn_api = models.TextField(blank=True, null=True, help_text="USN API")
    def __str__(self):
        return  f"Configure {self.id}"

    class Meta:
        db_table = "apts_generalconfig"
        verbose_name = "General Configure"
        verbose_name_plural = "General Configure"