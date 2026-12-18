from django.contrib.auth.models import User
from django.db import models


class Subject(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="subjects")
    name = models.CharField(max_length=120)
    exam_date = models.DateField(null=True, blank=True)


class Unit(models.Model):
    subject = models.ForeignKey(Subject, on_delete=models.CASCADE, related_name="units")
    title = models.CharField(max_length=200)
    order = models.IntegerField(default=0)

    class Meta:
        ordering = ["order"]


class Topic(models.Model):
    unit = models.ForeignKey(Unit, on_delete=models.CASCADE, related_name="topics")
    title = models.CharField(max_length=200)
    mastery = models.FloatField(null=True, blank=True)  # None = not assessed yet
    attempts = models.IntegerField(default=0)


class StudentAnswer(models.Model):  # assessment history is never overwritten
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    topic = models.ForeignKey(Topic, on_delete=models.CASCADE, related_name="answers")
    question = models.TextField()
    answer = models.TextField()
    score = models.FloatField()
    feedback = models.TextField(blank=True)
    missing = models.TextField(blank=True)  # comma-separated concepts
    mode = models.CharField(max_length=10, default="fallback")
    confidence = models.IntegerField(null=True, blank=True)  # 1 guessing, 2 fairly sure, 3 very sure
    mistake = models.CharField(max_length=20, blank=True)  # incomplete / missing_concept / wrong_terminology
    created_at = models.DateTimeField(auto_now_add=True)


class Document(models.Model):  # the student's own uploaded notes / previous-year papers (text only is stored)
    KIND = [("notes", "Notes"), ("pyq", "Previous-year paper")]
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="documents")
    subject = models.ForeignKey(Subject, null=True, blank=True, on_delete=models.SET_NULL)
    kind = models.CharField(max_length=10, choices=KIND)
    title = models.CharField(max_length=200)
    university = models.CharField(max_length=100, blank=True)
    year = models.CharField(max_length=10, blank=True)
    text = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)

class Question(models.Model):
    SOURCE_CHOICES = [
        ("pyq", "Real previous-year question"),
        ("notes_ai", "AI-generated from your notes"),
        ("pattern_ai", "AI-generated, inspired by past papers"),
    ]

    text = models.TextField()
    marks = models.IntegerField(default=5)
    marks_known = models.BooleanField(default=False)
    qtype = models.CharField(max_length=15, default="short")
    source = models.CharField(max_length=12, choices=SOURCE_CHOICES)
    year = models.CharField(max_length=10, blank=True)
    difficulty = models.IntegerField(default=2)
    reference_answer = models.TextField(blank=True)
    options = models.JSONField(default=list, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    document = models.ForeignKey(
        Document,
        null=True,
        blank=True,
        on_delete=models.SET_NULL
    )

    duplicate_of = models.ForeignKey(
        "self",
        null=True,
        blank=True,
        on_delete=models.SET_NULL
    )

    subject = models.ForeignKey(
        Subject,
        null=True,
        blank=True,
        on_delete=models.SET_NULL
    )

    topic = models.ForeignKey(
        Topic,
        null=True,
        blank=True,
        on_delete=models.SET_NULL
    )

    user = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name="questions"
    )


class Evaluation(models.Model):
    attempt = models.IntegerField(default=1)
    answer = models.TextField()
    marks = models.FloatField()
    max_marks = models.IntegerField()
    details = models.JSONField(default=dict)
    model_answer = models.TextField(blank=True)
    mode = models.CharField(max_length=10, default="fallback")
    time_taken = models.IntegerField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    previous = models.ForeignKey(
        "self",
        null=True,
        blank=True,
        on_delete=models.SET_NULL
    )

    user = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name="evaluations"
    )

    question = models.ForeignKey(
        Question,
        on_delete=models.CASCADE,
        related_name="evaluations"
    )
