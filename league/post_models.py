"""
league/post_models.py

Read-only proxy models for the social post tables.
managed=False — tables live in the existing MySQL DB.
"""

from django.db import models


class Posts(models.Model):
    """Maps to the existing `posts` table (carelon / youthforseva / campuslife / lifecykul)."""
    id              = models.AutoField(primary_key=True)
    activityID      = models.BigIntegerField(blank=True, null=True)
    eventID         = models.CharField(max_length=100, blank=True)
    memberID        = models.CharField(max_length=50, blank=True)
    category        = models.CharField(max_length=50, blank=True)
    state           = models.CharField(max_length=100, blank=True)
    district        = models.CharField(max_length=100, blank=True)
    taluk           = models.CharField(max_length=100, blank=True)
    village         = models.CharField(max_length=100, blank=True)
    otherVillage    = models.CharField(max_length=200, blank=True)
    taggedPostCategories = models.TextField(blank=True)
    status          = models.IntegerField(default=1)
    createdDate     = models.DateTimeField(blank=True, null=True)
    title           = models.TextField(blank=True)
    description     = models.TextField(blank=True)
    postedFilesPath = models.TextField(blank=True)
    postSequence    = models.TextField(blank=True)
    saveasdraft     = models.IntegerField(default=0)

    class Meta:
        managed  = False
        db_table = 'posts'


class SwgTaggedPosts(models.Model):
    """Maps to the existing `SWG_tagged_posts` table (swagraam)."""
    id              = models.AutoField(primary_key=True)
    activityID      = models.BigIntegerField(blank=True, null=True)
    eventID         = models.CharField(max_length=100, blank=True)
    memberID        = models.CharField(max_length=50, blank=True)
    category        = models.CharField(max_length=50, blank=True)
    state           = models.CharField(max_length=100, blank=True)
    district        = models.CharField(max_length=100, blank=True)
    taluk           = models.CharField(max_length=100, blank=True)
    village         = models.CharField(max_length=100, blank=True)
    otherVillage    = models.CharField(max_length=200, blank=True)
    taggedPostCategories = models.TextField(blank=True)
    status          = models.IntegerField(default=1)
    createdDate     = models.DateTimeField(blank=True, null=True)
    title           = models.TextField(blank=True)
    description     = models.TextField(blank=True)
    postedFilesPath = models.TextField(blank=True)
    postSequence    = models.TextField(blank=True)
    saveasdraft     = models.IntegerField(default=0)
    co_owner        = models.CharField(max_length=50, blank=True)

    class Meta:
        managed  = False
        db_table = 'SWG_tagged_posts'
