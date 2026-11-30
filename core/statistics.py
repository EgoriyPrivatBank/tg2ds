"""Counters shown on the dashboard."""


class Statistics:
    def __init__(self):
        self.total_sent = 0
        self.total_suitable = 0
        self.total_skipped_size = 0
        self.total_skipped_error = 0
        self.total_skipped_duplicate = 0

    def to_dict(self):
        return {
            "sent": self.total_sent,
            "suitable": self.total_suitable,
            "skipped_size": self.total_skipped_size,
            "skipped_error": self.total_skipped_error,
            "skipped_duplicate": self.total_skipped_duplicate,
        }
