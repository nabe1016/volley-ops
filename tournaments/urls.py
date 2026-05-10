from django.urls import path

from . import views

app_name = "tournaments"

urlpatterns = [
    path("", views.home, name="home"),
    path("t/<slug:slug>/", views.dashboard, name="dashboard"),
    path("t/<slug:slug>/manage/matches/", views.manage_matches, name="manage_matches"),
    path("t/<slug:slug>/team/<slug:token>/", views.team_progress, name="team_progress"),
    path("score/<slug:token>/", views.submit_result, name="submit_result"),
]
