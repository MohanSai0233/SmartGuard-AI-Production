
import time


class AlertCooldown:

    def __init__(self, cooldown_seconds=10):
        self.cooldown_seconds = cooldown_seconds
        self.last_alerts = {}

    def should_alert(self, person_id, event_type):

        key = (person_id, event_type)
        current_time = time.monotonic()

        last_time = self.last_alerts.get(key)

        if last_time is None:
            self.last_alerts[key] = current_time
            return True

        if current_time - last_time >= self.cooldown_seconds:
            self.last_alerts[key] = current_time
            return True

        return False
