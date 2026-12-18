from django.contrib.auth.models import User
from django.db import models


class AcademicTask(models.Model):
    PRIORITY = [("low", "Low"), ("medium", "Medium"), ("high", "High")]
    STATUS = [("pending", "Pending"), ("done", "Done")]
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="tasks")
    title = models.CharField(max_length=200)
    subject = models.CharField(max_length=100, blank=True)
    deadline = models.DateField()
    est_hours = models.FloatField(default=1)
    priority = models.CharField(max_length=10, choices=PRIORITY, default="medium")
    status = models.CharField(max_length=10, choices=STATUS, default="pending")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["deadline"]
