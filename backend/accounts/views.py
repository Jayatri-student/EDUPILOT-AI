from django.contrib.auth.models import User
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import AllowAny
from rest_framework.response import Response


@api_view(["POST"])
@permission_classes([AllowAny])
def register(request):
    u = request.data.get("username", "").strip()
    p = request.data.get("password", "")
    name = request.data.get("first_name", "").strip()
    if len(u) < 3:
        return Response({"error": "Username must be at least 3 characters."}, status=400)
    if User.objects.filter(username__iexact=u).exists():
        return Response({"error": "That username is taken."}, status=400)
    try:
        validate_password(p)
    except ValidationError as e:
        return Response({"error": " ".join(e.messages)}, status=400)
    User.objects.create_user(username=u, password=p, first_name=name)
    return Response({"ok": True}, status=201)


@api_view(["GET"])
def me(request):
    return Response({"username": request.user.username, "first_name": request.user.first_name})


from .models import Profile

FIELDS = ["daily_hours", "college", "university", "semester", "academic_year", "theme", "notify_deadlines"]


@api_view(["GET", "PATCH"])
def profile(request):
    p = Profile.objects.get_or_create(user=request.user)[0]
    if request.method == "PATCH":
        d = request.data
        try:
            if "daily_hours" in d:
                h = float(d["daily_hours"])
                if not 1 <= h <= 12: raise ValueError
                p.daily_hours = h
        except (TypeError, ValueError):
            return Response({"error": "Study hours per day must be between 1 and 12."}, status=400)
        if d.get("theme") in ("light", "dark"): p.theme = d["theme"]
        for k in ("college", "university", "semester", "academic_year"):
            if k in d: setattr(p, k, str(d[k])[:120])
        if "notify_deadlines" in d: p.notify_deadlines = bool(d["notify_deadlines"])
        p.save()
    return Response({k: getattr(p, k) for k in FIELDS})
