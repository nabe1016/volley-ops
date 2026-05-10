from datetime import timedelta

from django.core.exceptions import ValidationError
from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from .models import Court, Match, Team, Tournament


class TournamentFlowTests(TestCase):
    def setUp(self):
        starts_at = timezone.now()
        self.tournament = Tournament.objects.create(
            name="春季ミックス大会",
            slug="spring-mix",
            venue="市民体育館",
            starts_at=starts_at,
        )
        self.team_a = Team.objects.create(tournament=self.tournament, name="Alpha", seed=1)
        self.team_b = Team.objects.create(tournament=self.tournament, name="Bravo", seed=2)
        self.referee = Team.objects.create(tournament=self.tournament, name="Charlie", seed=3)
        self.court = Court.objects.create(tournament=self.tournament, name="Aコート", order=1)
        self.match = Match.objects.create(
            tournament=self.tournament,
            court=self.court,
            match_no=1,
            starts_at=starts_at,
            result_entry_opens_at=starts_at - timedelta(minutes=1),
            team_a=self.team_a,
            team_b=self.team_b,
            referee_team=self.referee,
        )

    def test_result_submission_records_match_and_updates_standings(self):
        response = self.client.post(
            reverse("tournaments:submit_result", kwargs={"token": self.match.entry_token}),
            {
                "team_a_score": "25",
                "team_b_score": "21",
                "winner": str(self.team_a.id),
                "submitted_by": "得点板担当",
                "confirmed": "on",
            },
        )

        self.assertRedirects(response, self.tournament.get_absolute_url())
        self.match.refresh_from_db()
        self.assertEqual(self.match.status, Match.Status.COMPLETED)
        self.assertEqual(self.match.winner, self.team_a)
        self.assertEqual(self.tournament.standings()[0]["team"], self.team_a)

    def test_result_entry_is_hidden_before_open_time(self):
        self.match.result_entry_opens_at = timezone.now() + timedelta(minutes=10)
        self.match.save()

        response = self.client.get(
            reverse("tournaments:submit_result", kwargs={"token": self.match.entry_token})
        )

        self.assertContains(response, "結果入力はまだ開始していません")
        self.assertNotContains(response, "<form", html=False)

    def test_winner_must_match_score(self):
        with self.assertRaises(ValidationError):
            self.match.record_result(
                team_a_score=20,
                team_b_score=25,
                winner=self.team_a,
                submitted_by="得点板担当",
            )

    def test_team_progress_shows_matches_and_referee_duty(self):
        response = self.client.get(
            reverse(
                "tournaments:team_progress",
                kwargs={"slug": self.tournament.slug, "token": self.referee.public_token},
            )
        )

        self.assertContains(response, "審判担当")
        self.assertContains(response, "Alpha")
        self.assertContains(response, "Bravo")

    def test_staff_can_add_match_from_manage_screen(self):
        user = get_user_model().objects.create_user(
            username="staff", password="password", is_staff=True
        )
        self.client.force_login(user)
        starts_at = timezone.now() + timedelta(hours=2)

        response = self.client.post(
            reverse("tournaments:manage_matches", kwargs={"slug": self.tournament.slug}),
            {
                "court": str(self.court.id),
                "match_no": "2",
                "starts_at": starts_at.strftime("%Y-%m-%dT%H:%M"),
                "result_entry_opens_at": (starts_at + timedelta(minutes=15)).strftime(
                    "%Y-%m-%dT%H:%M"
                ),
                "team_a": str(self.team_b.id),
                "team_b": str(self.referee.id),
                "referee_team": str(self.team_a.id),
            },
        )

        self.assertRedirects(
            response, reverse("tournaments:manage_matches", kwargs={"slug": self.tournament.slug})
        )
        self.assertTrue(
            Match.objects.filter(
                tournament=self.tournament,
                court=self.court,
                match_no=2,
                team_a=self.team_b,
                team_b=self.referee,
            ).exists()
        )

    def test_manage_screen_shows_copyable_share_urls(self):
        user = get_user_model().objects.create_user(
            username="staff-links", password="password", is_staff=True
        )
        self.client.force_login(user)

        response = self.client.get(
            reverse("tournaments:manage_matches", kwargs={"slug": self.tournament.slug})
        )

        self.assertContains(response, f"http://testserver/score/{self.match.entry_token}/")
        self.assertContains(response, "チーム共有URL")
        self.assertContains(response, f"http://testserver{self.team_a.public_url()}")
