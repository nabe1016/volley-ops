from datetime import time
from secrets import token_urlsafe

from django.core.exceptions import ValidationError
from django.db import models
from django.urls import reverse
from django.utils import timezone


def public_token():
    return token_urlsafe(10)


class Tournament(models.Model):
    class Format(models.TextChoices):
        TWO_LEAGUES_FOUR_TEAMS_ROUND_ROBIN = (
            "two_leagues_four_teams_round_robin",
            "4チーム 2リーグ方式 4チームの総当たり方式",
        )

    name = models.CharField("大会名", max_length=120)
    slug = models.SlugField("URL識別子", unique=True)
    venue = models.CharField("会場", max_length=120, blank=True)
    starts_at = models.DateTimeField("開始日時")
    tournament_format = models.CharField(
        "大会方式",
        max_length=60,
        choices=Format.choices,
        default=Format.TWO_LEAGUES_FOUR_TEAMS_ROUND_ROBIN,
    )
    first_match_start_time = models.TimeField("第一試合開始時間", default=time(9, 45))
    match_duration_minutes = models.PositiveSmallIntegerField("試合時間（分）", default=20)
    match_interval_minutes = models.PositiveSmallIntegerField("試合間隔（分）", default=5)
    has_lunch_break = models.BooleanField("昼休憩あり", default=False)
    lunch_break_minutes = models.PositiveSmallIntegerField("昼休憩時間（分）", default=45)
    is_public = models.BooleanField("参加者向けに公開", default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-starts_at"]
        verbose_name = "大会"
        verbose_name_plural = "大会"

    def __str__(self):
        return self.name

    def get_absolute_url(self):
        return reverse("tournaments:dashboard", kwargs={"slug": self.slug})

    def standings(self):
        rows = {
            team.id: {
                "team": team,
                "played": 0,
                "wins": 0,
                "losses": 0,
                "points_for": 0,
                "points_against": 0,
            }
            for team in self.teams.all()
        }
        completed = self.matches.filter(status=Match.Status.COMPLETED).select_related(
            "team_a", "team_b", "winner"
        )
        for match in completed:
            for team, points_for, points_against in (
                (match.team_a, match.team_a_score, match.team_b_score),
                (match.team_b, match.team_b_score, match.team_a_score),
            ):
                row = rows[team.id]
                row["played"] += 1
                row["points_for"] += points_for
                row["points_against"] += points_against
                if match.winner_id == team.id:
                    row["wins"] += 1
                else:
                    row["losses"] += 1

        for row in rows.values():
            row["point_diff"] = row["points_for"] - row["points_against"]

        return sorted(
            rows.values(),
            key=lambda row: (row["wins"], row["point_diff"], row["points_for"]),
            reverse=True,
        )


class Team(models.Model):
    tournament = models.ForeignKey(
        Tournament, related_name="teams", on_delete=models.CASCADE, verbose_name="大会"
    )
    name = models.CharField("チーム名", max_length=100)
    captain_name = models.CharField("代表者名", max_length=80, blank=True)
    public_token = models.SlugField("チーム別URLトークン", default=public_token, unique=True)
    seed = models.PositiveSmallIntegerField("表示順", default=1)

    class Meta:
        ordering = ["seed", "name"]
        unique_together = [("tournament", "name")]
        verbose_name = "チーム"
        verbose_name_plural = "チーム"

    def __str__(self):
        return self.name

    def public_url(self):
        return reverse(
            "tournaments:team_progress",
            kwargs={"slug": self.tournament.slug, "token": self.public_token},
        )


class Court(models.Model):
    tournament = models.ForeignKey(
        Tournament, related_name="courts", on_delete=models.CASCADE, verbose_name="大会"
    )
    name = models.CharField("コート名", max_length=40)
    order = models.PositiveSmallIntegerField("表示順", default=1)
    public_token = models.SlugField("コート別URLトークン", default=public_token, unique=True)

    class Meta:
        ordering = ["order", "name"]
        unique_together = [("tournament", "name")]
        verbose_name = "コート"
        verbose_name_plural = "コート"

    def __str__(self):
        return self.name

    def public_url(self):
        return reverse("tournaments:court_result_entry", kwargs={"token": self.public_token})


class Match(models.Model):
    class Status(models.TextChoices):
        SCHEDULED = "scheduled", "予定"
        READY = "ready", "入力可能"
        COMPLETED = "completed", "終了"

    tournament = models.ForeignKey(
        Tournament, related_name="matches", on_delete=models.CASCADE, verbose_name="大会"
    )
    court = models.ForeignKey(
        Court, related_name="matches", on_delete=models.PROTECT, verbose_name="コート"
    )
    match_no = models.PositiveSmallIntegerField("試合番号")
    starts_at = models.DateTimeField("予定開始")
    result_entry_opens_at = models.DateTimeField("結果入力開始")
    team_a = models.ForeignKey(
        Team, related_name="matches_as_team_a", on_delete=models.PROTECT, verbose_name="Aチーム"
    )
    team_b = models.ForeignKey(
        Team, related_name="matches_as_team_b", on_delete=models.PROTECT, verbose_name="Bチーム"
    )
    referee_team = models.ForeignKey(
        Team,
        related_name="referee_matches",
        on_delete=models.PROTECT,
        verbose_name="審判担当",
        blank=True,
        null=True,
    )
    entry_token = models.SlugField("結果入力URLトークン", default=public_token, unique=True)
    status = models.CharField(
        "状態", max_length=20, choices=Status.choices, default=Status.SCHEDULED
    )
    team_a_score = models.PositiveSmallIntegerField("A得点", blank=True, null=True)
    team_b_score = models.PositiveSmallIntegerField("B得点", blank=True, null=True)
    winner = models.ForeignKey(
        Team,
        related_name="won_matches",
        on_delete=models.PROTECT,
        verbose_name="勝利チーム",
        blank=True,
        null=True,
    )
    submitted_by = models.CharField("入力者", max_length=80, blank=True)
    submitted_at = models.DateTimeField("送信日時", blank=True, null=True)

    class Meta:
        ordering = ["starts_at", "court__order", "match_no"]
        unique_together = [("tournament", "court", "match_no")]
        verbose_name = "試合"
        verbose_name_plural = "試合"

    def __str__(self):
        return f"{self.tournament} {self.court} 第{self.match_no}試合"

    @property
    def is_result_entry_open(self):
        return self.status != self.Status.COMPLETED and timezone.now() >= self.result_entry_opens_at

    def clean(self):
        if self.team_a_id and self.team_b_id and self.team_a_id == self.team_b_id:
            raise ValidationError("同じチーム同士の試合は登録できません。")
        if self.winner_id and self.winner_id not in {self.team_a_id, self.team_b_id}:
            raise ValidationError("勝利チームは対戦チームから選択してください。")
        if self.team_a_score is not None and self.team_b_score is not None:
            self.validate_set_score(self.team_a_score, self.team_b_score)

    @staticmethod
    def validate_set_score(team_a_score, team_b_score):
        if team_a_score == team_b_score:
            raise ValidationError("同点では送信できません。")
        winner_score = max(team_a_score, team_b_score)
        loser_score = min(team_a_score, team_b_score)
        if winner_score < 25:
            raise ValidationError("25点以上で勝利になります。")
        if winner_score - loser_score < 2:
            raise ValidationError("デュース時は2点差が必要です。")

    def record_result(self, *, team_a_score, team_b_score, winner, submitted_by):
        if winner not in {self.team_a, self.team_b}:
            raise ValidationError("勝利チームは対戦チームから選択してください。")
        self.validate_set_score(team_a_score, team_b_score)
        if winner == self.team_a and team_a_score <= team_b_score:
            raise ValidationError("勝利チームと得点が一致していません。")
        if winner == self.team_b and team_b_score <= team_a_score:
            raise ValidationError("勝利チームと得点が一致していません。")

        self.team_a_score = team_a_score
        self.team_b_score = team_b_score
        self.winner = winner
        self.submitted_by = submitted_by
        self.submitted_at = timezone.now()
        self.status = self.Status.COMPLETED
        self.full_clean()
        self.save()
