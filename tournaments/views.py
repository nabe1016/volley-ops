from django.contrib import messages
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render

from .forms import MatchResultForm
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
