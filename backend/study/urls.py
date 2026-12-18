from django.urls import path
from . import views as v
urlpatterns = [
    path("subjects/", v.subjects), path("subjects/<int:pk>/", v.subject_detail), path("upload/", v.upload),
    path("topics/", v.topics), path("topics/<int:pk>/", v.topic_detail),
    path("docs/", v.docs), path("docs/<int:pk>/", v.doc_delete), path("brief/", v.brief),
    path("flashcards/", v.flashcards_view), path("progress/", v.progress_view), path("reminders/", v.reminders_view),
    path("export/ics/", v.export_ics), path("export/pdf/", v.export_pdf), path("export/events/", v.export_events), path("export/csv/", v.export_csv),
    path("pyqs/", v.pyqs_view),
    path("insights/", v.insights_view), path("mockpaper/", v.mockpaper_view), path("mockpaper/grade/", v.mockpaper_grade), path("explain/", v.explain_view),
    path("quiz/", v.quiz), path("answer/", v.answer), path("mock/", v.mock), path("revision/", v.revision),
]
