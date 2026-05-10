from datetime import datetime, timedelta


ROUND_ROBIN_PAIRINGS = (
    ((0, 1), (2, 3)),
    ((0, 2), (1, 3)),
    ((0, 3), (1, 2)),
)


def build_two_league_round_robin_preview(tournament):
    teams = list(tournament.teams.all())
    courts = list(tournament.courts.all()[:2])
    if len(teams) < 8 or len(courts) < 2:
        return []

    league_a = teams[:4]
    league_b = teams[4:8]
    team_total_matches = {team.id: 3 for team in league_a + league_b}
    team_played_counts = {team.id: 0 for team in league_a + league_b}
    match_starts_at = datetime.combine(tournament.starts_at.date(), tournament.first_match_start_time)
    slot_delta = timedelta(
        minutes=tournament.match_duration_minutes + tournament.match_interval_minutes
    )

    rows = []
    slot_number = 1
    lunch_offset = timedelta()
    for round_index, pairings in enumerate(ROUND_ROBIN_PAIRINGS, start=1):
        for left_index, right_index in pairings:
            starts_at = match_starts_at + slot_delta * (slot_number - 1) + lunch_offset
            ends_at = starts_at + timedelta(minutes=tournament.match_duration_minutes)
            match_candidates = [
                {
                    "league": "Aリーグ",
                    "court": courts[0],
                    "team_a": league_a[left_index],
                    "team_b": league_a[right_index],
                },
                {
                    "league": "Bリーグ",
                    "court": courts[1],
                    "team_a": league_b[left_index],
                    "team_b": league_b[right_index],
                },
            ]
            for match in match_candidates:
                team_played_counts[match["team_a"].id] += 1
                team_played_counts[match["team_b"].id] += 1

                match["team_a_label"] = match["team_a"].name
                match["team_a_current"] = team_played_counts[match["team_a"].id]
                match["team_a_total"] = team_total_matches[match["team_a"].id]
                match["team_a_count_state"] = count_state(
                    match["team_a_current"], match["team_a_total"]
                )

                match["team_b_label"] = match["team_b"].name
                match["team_b_current"] = team_played_counts[match["team_b"].id]
                match["team_b_total"] = team_total_matches[match["team_b"].id]
                match["team_b_count_state"] = count_state(
                    match["team_b_current"], match["team_b_total"]
                )

            rows.append(
                {
                    "is_break": False,
                    "slot": slot_number,
                    "match_label": f"第{slot_number}試合",
                    "round": round_index,
                    "starts_at": starts_at,
                    "ends_at": ends_at,
                    "matches": match_candidates,
                }
            )
            if tournament.has_lunch_break and slot_number == 3:
                break_starts_at = ends_at + timedelta(minutes=tournament.match_interval_minutes)
                break_ends_at = break_starts_at + timedelta(minutes=tournament.lunch_break_minutes)
                rows.append(
                    {
                        "is_break": True,
                        "slot": None,
                        "match_label": "昼休憩",
                        "round": None,
                        "starts_at": break_starts_at,
                        "ends_at": break_ends_at,
                        "matches": [],
                    }
                )
                lunch_offset += timedelta(minutes=tournament.lunch_break_minutes)
            slot_number += 1

    return rows


def count_state(current, total):
    if current > total:
        return "over"
    if current == total:
        return "complete"
    return "progress"
