from django.db import models
# from django.contrib.postgres.fields import ArrayField

from university.models import University

class AffiliateType (models.Model):
    id = models.AutoField(primary_key=True)
    type_name = models.CharField(max_length=50)
    status_color = models.CharField(max_length=50)
    created_at = models.DateTimeField(auto_now_add=True)
    is_deleted = models.BooleanField(default=False)
    is_active = models.BooleanField(default=False)

    class Meta:
        db_table = "affiliate_types"
        verbose_name = "Affiliate Type"
        verbose_name_plural = "Affiliate Types"
        ordering = ["id"]

    def __str__(self):
        return self.type_name

class College(models.Model):
    id = models.AutoField(primary_key=True)
    college_name = models.CharField(max_length=150) 
    university_id = models.ForeignKey(
        University, db_column="university_id", on_delete=models.SET_NULL, null=True, related_name="collegeuniversity"
    )
    challenge_id = models.TextField(blank=True, null=True)
    logo = models.TextField(blank=True, null=True)
    is_active = models.BooleanField(default=True)
    is_deleted = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    whichapp = models.CharField(max_length=20, blank=True, null=True)

    class Meta:
        db_table = 'apts_colleges'
        verbose_name = 'Apts College'
        verbose_name_plural = 'Apts Colleges'
        ordering = ['college_name']

    def __str__(self):
        return self.college_name


class CollegeCertificate(models.Model):
    id = models.AutoField(primary_key=True)
    id_college = models.ForeignKey(
        College, db_column="id_college", on_delete=models.SET_NULL, null=True, related_name="College_Certifiate"
    )
    certificate = models.TextField(blank=True, null=True)
    is_active = models.BooleanField(default=True)
    is_deleted = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    whichapp = models.CharField(max_length=20, blank=True, null=True)

    class Meta:
        db_table = 'apts_college_certificate'
        verbose_name = 'Apts College Certificate'
        verbose_name_plural = 'Apts College Certificate'
        ordering = ['id_college']

    def __str__(self):
        return self.certificate
