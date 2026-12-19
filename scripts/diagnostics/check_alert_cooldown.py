
import time
from backend.alert_cooldown import AlertCooldown

cooldown = AlertCooldown(cooldown_seconds=3)

print("===== ALERT COOLDOWN TEST =====")

print(
    "First alert:",
    cooldown.should_alert(1, "ZONE_ENTRY")
)

print(
    "Immediate repeat:",
    cooldown.should_alert(1, "ZONE_ENTRY")
)

print(
    "Different event:",
    cooldown.should_alert(1, "PPE_MISSING")
)

print("\nWaiting 3 seconds...")
time.sleep(3)

print(
    "After cooldown:",
    cooldown.should_alert(1, "ZONE_ENTRY")
)
