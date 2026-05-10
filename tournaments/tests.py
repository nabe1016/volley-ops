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
                "referee_confirmed": "on",
                "action": "submit",
            },
        )

        self.assertRedirects(response, self.tournament.get_absolute_url())
        self.match.refresh_from_db()
        self.assertEqual(self.match.status, Match.Status.COMPLETED)
        self.assertEqual(self.match.winner, self.team_a)
        self.assertEqual(self.match.submitted_by, self.referee.name)
        self.assertEqual(self.tournament.standings()[0]["team"], self.team_a)

    def test_court_qr_url_routes_to_current_match_and_then_next_match(self):
        next_match = Match.objects.create(
            tournament=self.tournament,
            court=self.court,
            match_no=2,
            starts_at=timezone.now() + timedelta(minutes=20),
            result_entry_opens_at=timezone.now() - timedelta(minutes=1),
            team_a=self.team_b,
            team_b=self.referee,
            referee_team=self.team_a,
        )

        response = self.client.get(
            reverse("tournaments:court_result_entry", kwargs={"token": self.court.public_token})
        )
        self.assertContains(response, "Alpha")
        self.assertContains(response, "Bravo")

        self.client.post(
            reverse("tournaments:court_result_entry", kwargs={"token": self.court.public_token}),
            {
                "team_a_score": "25",
                "team_b_score": "21",
                "referee_confirmed": "on",
                "action": "submit",
            },
        )

        response = self.client.get(
            reverse("tournaments:court_result_entry", kwargs={"token": self.court.public_token})
        )
        self.assertContains(response, next_match.team_a.name)
        self.assertContains(response, next_match.team_b.name)

    def test_result_preview_confirms_winner_before_submission(self):
        response = self.client.post(
            reverse("tournaments:court_result_entry", kwargs={"token": self.court.public_token}),
            {
                "team_a_score": "24",
                "team_b_score": "26",
                "referee_confirmed": "on",
                "action": "preview",
            },
        )

        self.assertContains(response, "送信内容を確認")
        self.assertContains(response, "Bravo 勝利")
        self.match.refresh_from_db()
        self.assertEqual(self.match.status, Match.Status.SCHEDULED)

    def test_result_rejects_one_point_deuce_lead(self):
        response = self.client.post(
            reverse("tournaments:court_result_entry", kwargs={"token": self.court.public_token}),
            {
                "team_a_score": "26",
                "team_b_score": "25",
                "referee_confirmed": "on",
                "action": "preview",
            },
        )

        self.assertContains(response, "デュース時は2点差が必要です")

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
        self.assertContains(response, f"http://testserver{self.court.public_url()}")
        self.assertContains(
            response,
            reverse("tournaments:court_qr", kwargs={"token": self.court.public_token}),
        )
        self.assertContains(response, "チーム共有URL")
        self.assertContains(response, f"http://testserver{self.team_a.public_url()}")

    def test_court_qr_endpoint_returns_svg(self):
        response = self.client.get(
            reverse("tournaments:court_qr", kwargs={"token": self.court.public_token})
        )

        self.assertEqual(response["Content-Type"], "image/svg+xml")
        self.assertContains(response, "<svg", status_code=200)

    def test_staff_can_preview_newline_team_import(self):
        user = get_user_model().objects.create_user(
            username="staff-team-preview", password="password", is_staff=True
        )
        self.client.force_login(user)

        response = self.client.post(
            reverse("tournaments:manage_teams", kwargs={"slug": self.tournament.slug}),
            {
                "team_text": "Casual Rabbits\nままかり\nRespect\nCHAPS",
                "delimiter": "newline",
                "action": "preview",
            },
        )

        self.assertContains(response, "仮読込結果")
        self.assertContains(response, "合計 4 チーム")
        self.assertContains(response, "Casual Rabbits")
        self.assertContains(response, "data-clear-team-text")
        self.assertContains(
            response,
            "※ チーム名を改行区切りか、カンマ区切りで入力して、区切り形式を選択後に『仮読込開始』を選択してください。",
        )
        self.assertContains(response, "こちらのチーム情報を読み込んでデータに上書きします")

    def test_staff_can_apply_comma_team_import_and_clear_matches(self):
        user = get_user_model().objects.create_user(
            username="staff-team-apply", password="password", is_staff=True
        )
        self.client.force_login(user)

        response = self.client.post(
            reverse("tournaments:manage_teams", kwargs={"slug": self.tournament.slug}),
            {
                "team_text": "Casual Rabbits,ままかり,Respect,CHAPS,NikuziU",
                "delimiter": "comma",
                "action": "apply",
            },
        )

        self.assertRedirects(
            response, reverse("tournaments:manage_teams", kwargs={"slug": self.tournament.slug})
        )
        self.assertEqual(list(self.tournament.teams.values_list("name", flat=True)), [
            "Casual Rabbits",
            "ままかり",
            "Respect",
            "CHAPS",
            "NikuziU",
        ])
        self.assertFalse(self.tournament.matches.exists())

    def test_team_import_rejects_duplicate_names(self):
        user = get_user_model().objects.create_user(
            username="staff-team-duplicate", password="password", is_staff=True
        )
        self.client.force_login(user)

        response = self.client.post(
            reverse("tournaments:manage_teams", kwargs={"slug": self.tournament.slug}),
            {
                "team_text": "Respect\nRespect",
                "delimiter": "newline",
                "action": "preview",
            },
        )

        self.assertContains(response, "重複しているチーム名があります")

    def test_staff_can_update_tournament_settings(self):
        user = get_user_model().objects.create_user(
            username="staff-settings", password="password", is_staff=True
        )
        self.client.force_login(user)

        response = self.client.post(
            reverse("tournaments:manage_settings", kwargs={"slug": self.tournament.slug}),
            {
                "tournament_format": Tournament.Format.TWO_LEAGUES_FOUR_TEAMS_ROUND_ROBIN,
                "first_match_start_time": "09:45",
                "match_duration_minutes": "20",
                "match_interval_minutes": "5",
                "lunch_break_choice": "true",
                "lunch_break_minutes": "45",
            },
        )

        self.assertRedirects(
            response, reverse("tournaments:manage_settings", kwargs={"slug": self.tournament.slug})
        )
        self.tournament.refresh_from_db()
        self.assertEqual(self.tournament.first_match_start_time.strftime("%H:%M"), "09:45")
        self.assertEqual(self.tournament.match_duration_minutes, 20)
        self.assertEqual(self.tournament.match_interval_minutes, 5)
        self.assertTrue(self.tournament.has_lunch_break)
        self.assertEqual(self.tournament.lunch_break_minutes, 45)

    def test_schedule_preview_uses_registered_teams_and_settings(self):
        user = get_user_model().objects.create_user(
            username="staff-schedule", password="password", is_staff=True
        )
        self.client.force_login(user)
        Court.objects.create(tournament=self.tournament, name="Bコート", order=2)
        for seed, name in enumerate(["Delta", "Echo", "Foxtrot", "Green", "Harbor"], start=4):
            Team.objects.create(tournament=self.tournament, name=name, seed=seed)

        response = self.client.get(
            reverse("tournaments:schedule_preview", kwargs={"slug": self.tournament.slug})
        )

        self.assertContains(response, "4チーム 2リーグ方式 4チームの総当たり方式")
        self.assertContains(response, "09:45")
        self.assertContains(response, "10:10")
        self.assertContains(response, "10:35")
        self.assertContains(response, "第1試合")
        self.assertContains(response, "全コート一括表示")
        self.assertContains(response, "コート毎に表示(Aコート)")
        self.assertContains(response, "data-schedule-display")
        self.assertContains(response, "data-court-id")
        self.assertContains(response, "Alpha")
        self.assertContains(response, "(1/3)")
        self.assertContains(response, "Echo")
        self.assertContains(response, "match-count complete")

        response = self.client.get(
            reverse("tournaments:schedule_preview", kwargs={"slug": self.tournament.slug}),
            {"display": f"court-{self.court.id}"},
        )

        self.assertContains(response, f'<option value="court-{self.court.id}" selected', html=False)
        self.assertContains(response, "Echo")

    def test_header_menu_and_how_to_page_link_management_screens(self):
        user = get_user_model().objects.create_user(
            username="staff-howto", password="password", is_staff=True
        )
        self.client.force_login(user)

        response = self.client.get(
            reverse("tournaments:schedule_preview", kwargs={"slug": self.tournament.slug})
        )

        self.assertContains(response, "data-menu-toggle")
        self.assertContains(response, reverse("tournaments:manage_settings", kwargs={"slug": self.tournament.slug}))
        self.assertContains(response, reverse("tournaments:manage_teams", kwargs={"slug": self.tournament.slug}))
        self.assertContains(response, reverse("tournaments:how_to", kwargs={"slug": self.tournament.slug}))

        response = self.client.get(
            reverse("tournaments:how_to", kwargs={"slug": self.tournament.slug})
        )

        self.assertContains(response, "How to")
        self.assertContains(response, "チームを登録する")
        self.assertContains(response, "コートQRを共有する")
