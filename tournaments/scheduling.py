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
    match_starts_at = datetime.combine(tournament.starts_at.date(), tournament.first_match_start_time)
    slot_delta = timedelta(
        minutes=tournament.match_duration_minutes + tournament.match_interval_minutes
    )

    rows = []
    slot_number = 1
    lunch_offset = timedelta()
    for round_index, pairings in enumerate(ROUND_ROBIN_PAIRINGS, start=1):
        for pairing_index, (left_index, right_index) in enumerate(pairings, start=1):
            starts_at = match_starts_at + slot_delta * (slot_number - 1) + lunch_offset
            ends_at = starts_at + timedelta(minutes=tournament.match_duration_minutes)
            rows.append(
                {
                    "is_break": False,
                    "slot": slot_number,
                    "round": round_index,
                    "starts_at": starts_at,
                    "ends_at": ends_at,
                    "matches": [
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
                    ],
                }
            )
            if tournament.has_lunch_break and slot_number == 3:
                break_starts_at = ends_at + timedelta(minutes=tournament.match_interval_minutes)
                break_ends_at = break_starts_at + timedelta(minutes=tournament.lunch_break_minutes)
                rows.append(
                    {
                        "is_break": True,
                        "slot": None,
                        "round": None,
                        "starts_at": break_starts_at,
                        "ends_at": break_ends_at,
                        "matches": [],
                    }
                )
                lunch_offset += timedelta(minutes=tournament.lunch_break_minutes)
            slot_number += 1

    return rows
