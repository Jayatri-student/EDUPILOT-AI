from django.contrib.auth.models import User
from django.db import models


class Profile(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name="profile")
    daily_hours = models.FloatField(default=4)  # study hours per day; used by every planner
    college = models.CharField(max_length=120, blank=True)
    university = models.CharField(max_length=120, blank=True)
    semester = models.CharField(max_length=20, blank=True)
    academic_year = models.CharField(max_length=20, blank=True)
    theme = models.CharField(max_length=10, default="light")
    notify_deadlines = models.BooleanField(default=True)


def get_daily_hours(user):
    return Profile.objects.get_or_create(user=user)[0].daily_hours
