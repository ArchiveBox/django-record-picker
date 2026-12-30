from django.db import models


class Park(models.Model):
    name = models.CharField(max_length=80)
    state = models.CharField(max_length=32)
    code = models.CharField(max_length=4)
