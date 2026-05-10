from datetime import timedelta

from django.core.management.base import BaseCommand
from django.utils import timezone

from tournaments.models import Court, Match, Team, Tournament


class Command(BaseCommand):
    help = "デモ用の大会、チーム、コート、試合順を作成します。"

    def handle(self, *args, **options):
        starts_at = timezone.now().replace(second=0, microsecond=0) + timedelta(minutes=5)
        tournament, _ = Tournament.objects.get_or_create(
            slug="demo-cup",
            defaults={
                "name": "デモカップ",
                "venue": "市民体育館",
                "starts_at": starts_at,
            },
        )
        teams = []
        for seed, name in enumerate(
            ["Alpha", "Bravo", "Charlie", "Delta", "Echo", "Foxtrot", "Green", "Harbor"],
            start=1,
        ):
            team, _ = Team.objects.get_or_create(
                tournament=tournament,
                name=name,
                defaults={"seed": seed, "captain_name": f"{name}代表"},
            )
            teams.append(team)

        court_a, _ = Court.objects.get_or_create(
            tournament=tournament, name="Aコート", defaults={"order": 1}
        )
        court_b, _ = Court.objects.get_or_create(
            tournament=tournament, name="Bコート", defaults={"order": 2}
        )

        pairings = [
            (court_a, 1, teams[0], teams[1], teams[2]),
            (court_b, 1, teams[2], teams[3], teams[0]),
            (court_a, 2, teams[4], teams[5], teams[6]),
            (court_b, 2, teams[6], teams[7], teams[4]),
        ]
        for index, (court, match_no, team_a, team_b, referee) in enumerate(pairings):
            match_start = starts_at + timedelta(minutes=20 * index)
            Match.objects.get_or_create(
                tournament=tournament,
                court=court,
                match_no=match_no,
                defaults={
                    "starts_at": match_start,
                    "result_entry_opens_at": match_start + timedelta(minutes=15),
                    "team_a": team_a,
                    "team_b": team_b,
                    "referee_team": referee,
                },
            )

        self.stdout.write(self.style.SUCCESS("デモ大会を作成しました。"))
        self.stdout.write(f"大会URL: {tournament.get_absolute_url()}")
        self.stdout.write("結果入力URL:")
        for match in tournament.matches.select_related("court", "team_a", "team_b"):
            self.stdout.write(
                f"- {match.court.name} 第{match.match_no}試合 "
                f"{match.team_a.name} vs {match.team_b.name}: /score/{match.entry_token}/"
            )
