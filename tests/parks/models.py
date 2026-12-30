from django.db import models

from django_record_picker.models import TreeMixin, TreeQuerySet


class Park(models.Model):
    name = models.CharField(max_length=80)
    state = models.CharField(max_length=32)
    code = models.CharField(max_length=4)


class Location(TreeMixin, models.Model):
    name = models.CharField(max_length=80)
    parent = models.ForeignKey("self", null=True, on_delete=models.CASCADE)
    position = models.IntegerField(default=0)
    objects = TreeQuerySet.as_manager()
