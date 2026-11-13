"""Part of "Download my data": the member's own reports about openings (the reason and when), never anything about the opening's team."""

from apps.accounts import services as accounts

from . import services
from .models import JobReport


@accounts.exporter("jobs")
def export(user):
    return {
        "reports_made": [
            {
                "job": row.job_id,
                "reason": row.reason,
                "reason_words": services.reason_label(row.reason),
                "sent": row.created_at.isoformat(),
            }
            for row in JobReport.objects.filter(reporter=user)
        ]
    }
