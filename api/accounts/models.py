from django.contrib.auth.models import AbstractUser
from django.db import models


class User(AbstractUser):
    cognito_sub = models.CharField(max_length=64, unique=True, null=True, blank=True)

    def __str__(self):
        return self.email or self.username
