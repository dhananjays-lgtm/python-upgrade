from django.db import models

from college.models import College
from university.models import University


class Department(models.Model):
    id_department = models.AutoField(primary_key=True)
    id_college = models.ForeignKey(College, on_delete=models.CASCADE, related_name='departments',db_column='id_college')
    department_name = models.CharField(max_length=100)
    is_active = models.BooleanField(default=True)
    is_deleted = models.BooleanField(default=False)
    whichapp = models.CharField(max_length=20, blank=True, null=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    class Meta:
        db_table = 'apts_departments'
        verbose_name = 'Apts Department'
        verbose_name_plural = 'Apts Departments'
        ordering = ['department_name']

    def __str__(self):
        return f"{self.department_name}"