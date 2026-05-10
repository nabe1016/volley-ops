from django import forms
from django.core.exceptions import ValidationError

from .models import Match, Tournament


class MatchResultForm(forms.Form):
    score_choices = [(value, value) for value in range(0, 100)]

    team_a_score = forms.ChoiceField(
        label="Aチーム得点",
        choices=score_choices,
        initial=25,
        widget=forms.Select(attrs={"class": "score-roller"}),
    )
    team_b_score = forms.ChoiceField(
        label="Bチーム得点",
        choices=score_choices,
        initial=0,
        widget=forms.Select(attrs={"class": "score-roller"}),
    )
    referee_confirmed = forms.BooleanField(label="審判担当チームで間違いありません")

    def __init__(self, *args, match: Match, **kwargs):
        super().__init__(*args, **kwargs)
        self.match = match
        self.fields["team_a_score"].label = f"{match.team_a.name} 得点"
        self.fields["team_b_score"].label = f"{match.team_b.name} 得点"

    def clean(self):
        cleaned = super().clean()
        if self.errors:
            return cleaned

        team_a_score = int(cleaned["team_a_score"])
        team_b_score = int(cleaned["team_b_score"])

        Match.validate_set_score(team_a_score, team_b_score)

        cleaned["team_a_score"] = team_a_score
        cleaned["team_b_score"] = team_b_score
        cleaned["winner"] = self.match.team_a if team_a_score > team_b_score else self.match.team_b
        return cleaned


class MatchScheduleForm(forms.ModelForm):
    class Meta:
        model = Match
        fields = (
            "court",
            "match_no",
            "starts_at",
            "result_entry_opens_at",
            "team_a",
            "team_b",
            "referee_team",
        )
        widgets = {
            "starts_at": forms.DateTimeInput(
                attrs={"type": "datetime-local"}, format="%Y-%m-%dT%H:%M"
            ),
            "result_entry_opens_at": forms.DateTimeInput(
                attrs={"type": "datetime-local"}, format="%Y-%m-%dT%H:%M"
            ),
        }

    def __init__(self, *args, tournament, **kwargs):
        super().__init__(*args, **kwargs)
        self.tournament = tournament
        self.instance.tournament = tournament
        self.fields["starts_at"].input_formats = ["%Y-%m-%dT%H:%M"]
        self.fields["result_entry_opens_at"].input_formats = ["%Y-%m-%dT%H:%M"]
        self.fields["court"].queryset = tournament.courts.all()
        teams = tournament.teams.all()
        self.fields["team_a"].queryset = teams
        self.fields["team_b"].queryset = teams
        self.fields["referee_team"].queryset = teams
        self.fields["referee_team"].required = False

        for field in self.fields.values():
            field.widget.attrs.setdefault("class", "field-control")

    def save(self, commit=True):
        match = super().save(commit=False)
        match.tournament = self.tournament
        if commit:
            match.full_clean()
            match.save()
            self.save_m2m()
        return match


class TournamentSettingsForm(forms.ModelForm):
    lunch_break_choice = forms.ChoiceField(
        label="昼休憩",
        choices=(("false", "無"), ("true", "有")),
        widget=forms.RadioSelect,
    )

    class Meta:
        model = Tournament
        fields = (
            "tournament_format",
            "first_match_start_time",
            "match_duration_minutes",
            "match_interval_minutes",
            "lunch_break_minutes",
        )
        widgets = {
            "first_match_start_time": forms.TimeInput(attrs={"type": "time"}, format="%H:%M"),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["first_match_start_time"].input_formats = ["%H:%M"]
        self.fields["lunch_break_minutes"].required = False
        self.fields["lunch_break_choice"].initial = "true" if self.instance.has_lunch_break else "false"
        for field in self.fields.values():
            field.widget.attrs.setdefault("class", "field-control")

    def clean(self):
        cleaned = super().clean()
        if self.errors:
            return cleaned
        if cleaned["match_duration_minutes"] < 1:
            raise ValidationError("試合時間は1分以上で入力してください。")
        if cleaned["match_interval_minutes"] < 0:
            raise ValidationError("試合間隔は0分以上で入力してください。")
        if cleaned["lunch_break_minutes"] is None:
            saved_minutes = self.data.get("lunch_break_minutes_saved")
            cleaned["lunch_break_minutes"] = (
                int(saved_minutes) if saved_minutes else self.instance.lunch_break_minutes or 45
            )
        if cleaned["lunch_break_minutes"] < 0:
            raise ValidationError("昼休憩時間は0分以上で入力してください。")
        return cleaned

    def save(self, commit=True):
        tournament = super().save(commit=False)
        tournament.has_lunch_break = self.cleaned_data["lunch_break_choice"] == "true"
        if commit:
            tournament.save()
        return tournament


class TeamImportForm(forms.Form):
    DELIMITER_NEWLINE = "newline"
    DELIMITER_COMMA = "comma"
    DELIMITER_CHOICES = (
        (DELIMITER_NEWLINE, "改行区切り"),
        (DELIMITER_COMMA, "半角カンマ(,)区切り"),
    )

    team_text = forms.CharField(
        label="チーム名",
        widget=forms.Textarea(
            attrs={
                "rows": 12,
                "placeholder": "※ チーム名を改行区切りか、カンマ区切りで入力して、区切り形式を選択後に『仮読込開始』を選択してください。",
            }
        ),
    )
    delimiter = forms.ChoiceField(
        label="区切り形式",
        choices=DELIMITER_CHOICES,
        initial=DELIMITER_NEWLINE,
        widget=forms.RadioSelect,
    )

    def clean_team_text(self):
        text = self.cleaned_data["team_text"].strip()
        if not text:
            raise ValidationError("チーム名を入力してください。")
        return text

    def clean(self):
        cleaned = super().clean()
        if self.errors:
            return cleaned

        delimiter = cleaned["delimiter"]
        raw_text = cleaned["team_text"]
        if delimiter == self.DELIMITER_COMMA:
            candidates = raw_text.split(",")
        else:
            candidates = raw_text.splitlines()

        teams = [name.strip() for name in candidates if name.strip()]
        if not teams:
            raise ValidationError("読み込めるチーム名がありません。")
        if len(teams) > 24:
            raise ValidationError("登録できるチームは最大24チームです。")

        duplicates = sorted({name for name in teams if teams.count(name) > 1})
        if duplicates:
            raise ValidationError(f"重複しているチーム名があります: {', '.join(duplicates)}")

        cleaned["teams"] = teams
        return cleaned
