# Unit tests generated with OpenAI Codex assistance.
"""Unit tests for the student-authored event filter, with in-memory records."""

import unittest

from api.fopl_event_filter import select_upcoming_events


class UpcomingEventFilterTests(unittest.TestCase):
    def setUp(self):
        self.today = '2026-12-07'
        self.events = [
            {'date': '2026-12-06', 'title': 'Earlier Book Sale'},
            {'date': self.today, 'title': 'Book Sale Today'},
            {'date': '2026-12-08', 'title': 'Volunteer Meeting'},
            {'date': '2026-12-09', 'title': 'Book Sale Tomorrow'},
        ]

    def test_excludes_past_includes_today_and_matches_case_insensitively(self):
        self.assertEqual(
            select_upcoming_events(self.events, 5, '  BOOK sale  ', self.today),
            [self.events[1], self.events[3]],
        )

    def test_limit_keeps_first_matching_event(self):
        self.assertEqual(
            select_upcoming_events(self.events, 1, 'sale', self.today),
            self.events[1:2],
        )

    def test_blank_search_accepts_any_upcoming_title(self):
        self.assertEqual(
            select_upcoming_events(self.events, 5, '', self.today),
            self.events[1:],
        )

    def test_seven_day_window_includes_today_and_cutoff(self):
        events = [
            self.events[0],
            self.events[1],
            {'date': '2026-12-14', 'title': 'Cutoff Sale'},
            {'date': '2026-12-15', 'title': 'Later Sale'},
        ]
        self.assertEqual(
            select_upcoming_events(events, 5, '', self.today, next_seven_days=True),
            events[1:3],
        )
        self.assertEqual(
            select_upcoming_events(events, 5, '', self.today, next_seven_days=False),
            events[1:],
        )

    def test_seven_day_window_combines_with_search_and_limit(self):
        self.assertEqual(
            select_upcoming_events(
                self.events, 1, 'BoOk SaLe', self.today, next_seven_days=True
            ),
            [self.events[1]],
        )

    def test_no_matches(self):
        self.assertEqual(
            select_upcoming_events(self.events, 5, 'zebra', self.today),
            [],
        )

    def test_empty_event_list(self):
        self.assertEqual(select_upcoming_events([], 5, '', self.today), [])
