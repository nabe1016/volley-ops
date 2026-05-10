from django import forms
from django.core.exceptions import ValidationError

from .models import Match


class MatchResultForm(forms.Form):
    score_choices = [(value, value) for value in range(0, 41)]

    team_a_score = forms.ChoiceField(label="Aチーム得点", choices=score_choices)
    team_b_score = forms.ChoiceField(label="Bチーム得点", choices=score_choices)
    winner = forms.ModelChoiceField(
        label="勝利チーム", queryset=None, widget=forms.RadioSelect
    )
    submitted_by = forms.CharField(label="入力者名", max_length=80)
    confirmed = forms.BooleanField(label="対戦カードと得点を確認しました")

    def __init__(self, *args, match: Match, **kwargs):
        super().__init__(*args, **kwargs)
        self.match = match
        self.fields["winner"].queryset = match.tournament.teams.filter(
            id__in=[match.team_a_id, match.team_b_id]
        )
        self.fields["team_a_score"].label = f"{match.team_a.name} 得点"
        self.fields["team_b_score"].label = f"{match.team_b.name} 得点"

    def clean(self):
        cleaned = super().clean()
        if self.errors:
            return cleaned

        team_a_score = int(cleaned["team_a_score"])
        team_b_score = int(cleaned["team_b_score"])
        winner = cleaned["winner"]

        if team_a_score == team_b_score:
            raise ValidationError("同点では送信できません。")
        if winner == self.match.team_a and team_a_score <= team_b_score:
            raise ValidationError("勝利チームと得点が一致していません。")
        if winner == self.match.team_b and team_b_score <= team_a_score:
            raise ValidationError("勝利チームと得点が一致していません。")

        cleaned["team_a_score"] = team_a_score
        cleaned["team_b_score"] = team_b_score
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
