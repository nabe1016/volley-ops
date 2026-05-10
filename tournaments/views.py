from datetime import timedelta

from django.contrib import messages
from django.contrib.admin.views.decorators import staff_member_required
from django.db.models import Max
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone

from .forms import MatchResultForm, MatchScheduleForm
from .models import Match, Team, Tournament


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


def submit_result(request, token):
    match = get_object_or_404(
        Match.objects.select_related("tournament", "court", "team_a", "team_b", "winner"),
        entry_token=token,
    )
    if not match.tournament.is_public:
        raise Http404

    if match.status == Match.Status.COMPLETED:
        return render(request, "tournaments/result_closed.html", {"match": match})

    if not match.is_result_entry_open:
        return render(request, "tournaments/result_locked.html", {"match": match})

    if request.method == "POST":
        form = MatchResultForm(request.POST, match=match)
        if form.is_valid():
            match.record_result(
                team_a_score=form.cleaned_data["team_a_score"],
                team_b_score=form.cleaned_data["team_b_score"],
                winner=form.cleaned_data["winner"],
                submitted_by=form.cleaned_data["submitted_by"],
            )
            messages.success(request, "試合結果を送信しました。")
            return redirect(match.tournament.get_absolute_url())
    else:
        form = MatchResultForm(match=match)

    return render(request, "tournaments/submit_result.html", {"match": match, "form": form})
