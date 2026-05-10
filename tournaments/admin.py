from django.contrib import admin

from .models import Court, Match, Team, Tournament


class TeamInline(admin.TabularInline):
    model = Team
    extra = 0
    fields = ("seed", "name", "captain_name", "public_token")
    readonly_fields = ("public_token",)


class CourtInline(admin.TabularInline):
    model = Court
    extra = 0


@admin.register(Tournament)
class TournamentAdmin(admin.ModelAdmin):
    list_display = ("name", "venue", "starts_at", "is_public")
    list_filter = ("is_public",)
    prepopulated_fields = {"slug": ("name",)}
    inlines = [TeamInline, CourtInline]


@admin.register(Team)
class TeamAdmin(admin.ModelAdmin):
    list_display = ("name", "tournament", "seed", "captain_name")
    list_filter = ("tournament",)
    search_fields = ("name", "captain_name")
    readonly_fields = ("public_token",)


@admin.register(Court)
class CourtAdmin(admin.ModelAdmin):
    list_display = ("name", "tournament", "order")
    list_filter = ("tournament",)
    readonly_fields = ("public_token",)


@admin.register(Match)
class MatchAdmin(admin.ModelAdmin):
    list_display = (
        "tournament",
        "court",
        "match_no",
        "starts_at",
        "team_a",
        "team_b",
        "referee_team",
        "status",
        "winner",
    )
    list_filter = ("tournament", "court", "status")
    search_fields = ("team_a__name", "team_b__name", "referee_team__name")
    readonly_fields = ("entry_token", "submitted_at")
