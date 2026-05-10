from datetime import timedelta

from django.contrib import messages
from django.contrib.admin.views.decorators import staff_member_required
from django.db.models import Max
from django.http import Http404, HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from qrcode import make as make_qr
from qrcode.image.svg import SvgPathImage

from .forms import MatchResultForm, MatchScheduleForm, TeamImportForm, TournamentSettingsForm
from .models import Court, Match, Team, Tournament
from .scheduling import build_two_league_round_robin_preview


def home(request):
    tournaments = Tournament.objects.filter(is_public=True).prefetch_related("teams")[:8]
    return render(request, "tournaments/home.html", {"tournaments": tournaments})


def dashboard(request, slug):
    tournament = get_object_or_404(
        Tournament.objects.prefetch_related("teams", "courts", "matches"),
        slug=slug,
        is_public=True,
    )
    matches = tournament.matches.select_related(
        "court", "team_a", "team_b", "referee_team", "winner"
    )
    return render(
        request,
        "tournaments/dashboard.html",
        {
            "tournament": tournament,
            "matches": matches,
            "standings": tournament.standings(),
        },
    )


def team_progress(request, slug, token):
    tournament = get_object_or_404(Tournament, slug=slug, is_public=True)
    team = get_object_or_404(Team, tournament=tournament, public_token=token)
    matches = (
        tournament.matches.filter(team_a=team)
        | tournament.matches.filter(team_b=team)
        | tournament.matches.filter(referee_team=team)
    )
    matches = matches.select_related("court", "team_a", "team_b", "referee_team", "winner").distinct()
    return render(
        request,
        "tournaments/team_progress.html",
        {"tournament": tournament, "team": team, "matches": matches},
    )


@staff_member_required
def manage_matches(request, slug):
    tournament = get_object_or_404(Tournament, slug=slug)
    matches = tournament.matches.select_related(
        "court", "team_a", "team_b", "referee_team", "winner"
    )

    if request.method == "POST":
        form = MatchScheduleForm(request.POST, tournament=tournament)
        if form.is_valid():
            match = form.save()
            messages.success(request, f"{match.court.name} 第{match.match_no}試合を追加しました。")
            return redirect("tournaments:manage_matches", slug=tournament.slug)
    else:
        latest_match = matches.order_by("-starts_at").first()
        default_starts_at = (
            latest_match.starts_at + timedelta(minutes=20)
            if latest_match
            else max(tournament.starts_at, timezone.now())
        )
        initial = {
            "court": tournament.courts.first(),
            "match_no": (matches.aggregate(max_no=Max("match_no"))["max_no"] or 0) + 1,
            "starts_at": default_starts_at,
            "result_entry_opens_at": default_starts_at + timedelta(minutes=15),
        }
        form = MatchScheduleForm(tournament=tournament, initial=initial)

    return render(
        request,
        "tournaments/manage_matches.html",
        {"tournament": tournament, "matches": matches, "form": form},
    )


@staff_member_required
def manage_teams(request, slug):
    tournament = get_object_or_404(Tournament, slug=slug)
    current_teams = tournament.teams.all()
    preview_teams = None

    if request.method == "POST":
        form = TeamImportForm(request.POST)
        if form.is_valid():
            preview_teams = form.cleaned_data["teams"]
            if request.POST.get("action") == "apply":
                tournament.matches.all().delete()
                tournament.teams.all().delete()
                Team.objects.bulk_create(
                    [
                        Team(tournament=tournament, name=name, seed=index)
                        for index, name in enumerate(preview_teams, start=1)
                    ]
                )
                messages.success(
                    request,
                    f"{len(preview_teams)}チームを取り込み、既存の試合順をクリアしました。",
                )
                return redirect("tournaments:manage_teams", slug=tournament.slug)
    else:
        form = TeamImportForm()

    return render(
        request,
        "tournaments/manage_teams.html",
        {
            "tournament": tournament,
            "current_teams": current_teams,
            "form": form,
            "preview_teams": preview_teams,
        },
    )


def schedule_display_context(tournament, request):
    display_options = [{"value": "all", "label": "全コート一括表示"}]
    courts = list(tournament.courts.all())
    for court in courts:
        display_options.append(
            {"value": f"court-{court.id}", "label": f"コート毎に表示({court.name})"}
        )

    selected_display = request.GET.get("display", "all")
    valid_values = {option["value"] for option in display_options}
    if selected_display not in valid_values:
        selected_display = "all"

    court_filter_id = None
    if selected_display.startswith("court-"):
        court_filter_id = int(selected_display.removeprefix("court-"))

    return {
        "display_options": display_options,
        "selected_display": selected_display,
        "schedule_rows": build_two_league_round_robin_preview(
            tournament, court_filter_id=court_filter_id
        ),
    }


@staff_member_required
def manage_settings(request, slug):
    tournament = get_object_or_404(Tournament, slug=slug)
    if request.method == "POST":
        form = TournamentSettingsForm(request.POST, instance=tournament)
        if form.is_valid():
            form.save()
            messages.success(request, "大会設定を保存しました。")
            return redirect("tournaments:manage_settings", slug=tournament.slug)
    else:
        form = TournamentSettingsForm(instance=tournament)

    schedule_context = schedule_display_context(tournament, request)
    return render(
        request,
        "tournaments/manage_settings.html",
        {"tournament": tournament, "form": form, **schedule_context},
    )


@staff_member_required
def schedule_preview(request, slug):
    tournament = get_object_or_404(Tournament, slug=slug)
    if request.method == "POST":
        form = TournamentSettingsForm(request.POST, instance=tournament)
        if form.is_valid():
            form.save()
            messages.success(request, "進行表設定を保存しました。")
            return redirect("tournaments:schedule_preview", slug=tournament.slug)
    else:
        form = TournamentSettingsForm(instance=tournament)

    schedule_context = schedule_display_context(tournament, request)
    return render(
        request,
        "tournaments/schedule_preview.html",
        {"tournament": tournament, "form": form, **schedule_context},
    )


def next_match_for_court(court):
    return (
        court.matches.filter(status__in=[Match.Status.SCHEDULED, Match.Status.READY])
        .select_related("tournament", "court", "team_a", "team_b", "referee_team")
        .order_by("starts_at", "match_no")
        .first()
    )


def court_result_entry(request, token):
    court = get_object_or_404(
        Court.objects.select_related("tournament"),
        public_token=token,
        tournament__is_public=True,
    )
    match = next_match_for_court(court)
    if not match:
        return render(request, "tournaments/court_no_match.html", {"court": court})
    return handle_result_entry(request, match, source="court")


def court_qr(request, token):
    court = get_object_or_404(
        Court.objects.select_related("tournament"),
        public_token=token,
        tournament__is_public=True,
    )
    target_url = request.build_absolute_uri(court.public_url())
    image = make_qr(target_url, image_factory=SvgPathImage)
    return HttpResponse(image.to_string(), content_type="image/svg+xml")


def submit_result(request, token):
    match = get_object_or_404(
        Match.objects.select_related("tournament", "court", "team_a", "team_b", "referee_team", "winner"),
        entry_token=token,
    )
    return handle_result_entry(request, match, source="match")


def handle_result_entry(request, match, source):
    if not match.tournament.is_public:
        raise Http404

    if match.status == Match.Status.COMPLETED:
        return render(request, "tournaments/result_closed.html", {"match": match})

    if not match.is_result_entry_open:
        return render(request, "tournaments/result_locked.html", {"match": match})

    if request.method == "POST":
        form = MatchResultForm(request.POST, match=match)
        if form.is_valid():
            if request.POST.get("action") == "preview":
                return render(
                    request,
                    "tournaments/confirm_result.html",
                    {"match": match, "form": form, "source": source},
                )
            submitted_by = match.referee_team.name if match.referee_team else "審判担当"
            match.record_result(
                team_a_score=form.cleaned_data["team_a_score"],
                team_b_score=form.cleaned_data["team_b_score"],
                winner=form.cleaned_data["winner"],
                submitted_by=submitted_by,
            )
            messages.success(request, "試合結果を送信しました。")
            if source == "court":
                return redirect(match.court.public_url())
            return redirect(match.tournament.get_absolute_url())
    else:
        form = MatchResultForm(match=match)

    return render(
        request,
        "tournaments/submit_result.html",
        {"match": match, "form": form, "source": source},
    )
