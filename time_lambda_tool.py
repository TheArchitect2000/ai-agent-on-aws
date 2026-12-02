from datetime import datetime
from zoneinfo import ZoneInfo, available_timezones


def lambda_handler(event, context):            # AWS calls this
    timezone = event.get("timezone", "")
    if timezone not in available_timezones():
        return {"error": f"unknown time zone: {timezone}"}
    now = datetime.now(ZoneInfo(timezone))
    return {"time": now.strftime("%A %H:%M")}


if __name__ == "__main__":                     # test on your laptop first
    print(lambda_handler({"timezone": "Asia/Tokyo"}, None))
    print(lambda_handler({"timezone": "Mars/Base"}, None))
