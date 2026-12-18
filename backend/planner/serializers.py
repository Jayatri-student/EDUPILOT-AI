from rest_framework import serializers
from .models import AcademicTask


class TaskSerializer(serializers.ModelSerializer):
    class Meta:
        model = AcademicTask
        fields = ["id", "title", "subject", "deadline", "est_hours", "priority", "status"]

    def validate_est_hours(self, v):
        if v <= 0 or v > 100:
            raise serializers.ValidationError("Estimated hours must be between 0 and 100.")
        return v
