from django.urls import path

from . import views

app_name = "tournaments"

urlpatterns = [
    path("", views.home, name="home"),
    path("t/<slug:slug>/", views.dashboard, name="dashboard"),
    path("t/<slug:slug>/manage/settings/", views.manage_settings, name="manage_settings"),
    path("t/<slug:slug>/manage/matches/", views.manage_matches, name="manage_matches"),
    path("t/<slug:slug>/manage/teams/", views.manage_teams, name="manage_teams"),
    path("t/<slug:slug>/manage/schedule/", views.schedule_preview, name="schedule_preview"),
    path("t/<slug:slug>/manage/how-to/", views.how_to, name="how_to"),
    path("t/<slug:slug>/team/<slug:token>/", views.team_progress, name="team_progress"),
    path("court/<slug:token>/", views.court_result_entry, name="court_result_entry"),
    path("court/<slug:token>/qr.svg", views.court_qr, name="court_qr"),
    path("score/<slug:token>/", views.submit_result, name="submit_result"),
]
