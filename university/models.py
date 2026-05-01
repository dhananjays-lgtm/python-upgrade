from django.db import models




class University(models.Model):
    id_university = models.AutoField(primary_key=True)
    name = models.CharField(max_length=150)
    is_active = models.BooleanField(default=True)
    is_deleted = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    whichapp = models.CharField(max_length=20, blank=True, null=True)
    class Meta:
        db_table = 'apts_university'
        verbose_name = 'Apts University'
        verbose_name_plural = 'Apts University'
        ordering = ['name']

    def __str__(self):
        return self.name