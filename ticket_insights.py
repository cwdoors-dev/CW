#!/usr/bin/env python3
"""Analyze help desk ticket exports for trends, auto-responses, and chatbot opportunities."""

from __future__ import annotations

import argparse
import csv
import math
import os
import re
from collections import Counter, defaultdict
from datetime import datetime
from pathlib import Path
from statistics import median
from typing import Dict, Iterable, List, Optional, Tuple

STOPWORDS = {
    "a",
    "an",
    "and",
    "are",
    "as",
    "at",
    "be",
    "by",
    "for",
    "from",
    "how",
    "i",
    "in",
    "is",
    "it",
    "my",
    "of",
    "on",
    "or",
    "our",
    "that",
    "the",
    "this",
    "to",
    "we",
    "with",
    "you",
    "your",
}

DATE_PATTERNS = [
    "%Y-%m-%d",
    "%Y-%m-%d %H:%M:%S",
    "%Y-%m-%dT%H:%M:%S",
    "%m/%d/%Y",
    "%m/%d/%Y %H:%M",
    "%m/%d/%Y %H:%M:%S",
]

CATEGORY_RULES = {
    "password_access": [
        r"password",
        r"reset",
        r"login",
        r"sign\s?in",
        r"2fa",
        r"mfa",
        r"locked\s?out",
    ],
    "email_communication": [
        r"email",
        r"outlook",
        r"mailbox",
        r"spam",
    ],
    "hardware": [
        r"laptop",
        r"desktop",
        r"keyboard",
        r"monitor",
        r"printer",
        r"dock",
    ],
    "software_app": [
        r"install",
        r"application",
        r"app",
        r"crash",
        r"license",
        r"update",
    ],
    "network_vpn": [
        r"vpn",
        r"network",
        r"wifi",
        r"internet",
        r"connection",
    ],
    "access_permissions": [
        r"permission",
        r"access",
        r"role",
        r"share",
        r"folder",
    ],
}

AUTO_RESPONSE_LIBRARY = {
    "password_access": "Hi {name}, thanks for contacting the help desk. For password/login issues, please first try self-service reset at {reset_portal}. If MFA is failing, confirm the authenticator app clock is set to automatic time. If you are still blocked after 10 minutes, reply with your username and we will prioritize unlocking your account.",
    "email_communication": "Hi {name}, thanks for the ticket. For email issues, please confirm whether this impacts desktop app, mobile app, or webmail. If this is spam-related, forward one sample message with full headers. We will review and apply mailbox/security fixes.",
    "hardware": "Hi {name}, thanks for the report. Please share your device asset tag and current location so we can route replacement or onsite support. If this is a critical outage, include whether you have access to a backup device.",
    "software_app": "Hi {name}, thanks for reporting this application issue. Please provide the app name/version and a screenshot or exact error text. As a quick check, reboot and reopen the app, then confirm whether the issue is reproducible.",
    "network_vpn": "Hi {name}, thanks for reaching out. For VPN/network problems, please confirm whether you are on office Wi-Fi, home network, or hotspot. If VPN fails, share the error code and timestamp so we can trace gateway logs.",
    "access_permissions": "Hi {name}, thanks for your access request. Please include the system/folder name, requested role, and manager approval (if required). We will validate least-privilege access and update you once applied.",
    "other": "Hi {name}, thanks for contacting help desk. We received your request and are reviewing it now. To speed up resolution, please include steps to reproduce, screenshots, and any error message text.",
}


def normalize(text: str) -> str:
    return re.sub(r"\s+", " ", text.strip().lower())


def tokenize(text: str) -> List[str]:
    words = re.findall(r"[a-zA-Z][a-zA-Z0-9_\-]{2,}", text.lower())
    return [w for w in words if w not in STOPWORDS]


def parse_date(value: str) -> Optional[datetime]:
    value = value.strip()
    if not value:
        return None
    for pattern in DATE_PATTERNS:
        try:
            return datetime.strptime(value, pattern)
        except ValueError:
            continue
    return None


def first_match(columns: Iterable[str], options: Iterable[str]) -> Optional[str]:
    normalized = {c.lower(): c for c in columns}
    for option in options:
        if option.lower() in normalized:
            return normalized[option.lower()]
    return None


def detect_category(text: str) -> str:
    t = text.lower()
    for category, patterns in CATEGORY_RULES.items():
        for pattern in patterns:
            if re.search(pattern, t):
                return category
    return "other"


def safe_float(value: str) -> Optional[float]:
    value = value.strip()
    if not value:
        return None
    try:
        return float(value)
    except ValueError:
        return None


def percentile(sorted_vals: List[float], p: float) -> float:
    if not sorted_vals:
        return 0.0
    k = (len(sorted_vals) - 1) * p
    floor = math.floor(k)
    ceil = math.ceil(k)
    if floor == ceil:
        return sorted_vals[int(k)]
    return sorted_vals[floor] * (ceil - k) + sorted_vals[ceil] * (k - floor)


def analyze(csv_path: Path) -> Dict[str, object]:
    with csv_path.open(newline="", encoding="utf-8-sig") as f:
        rows = list(csv.DictReader(f))

    if not rows:
        raise ValueError("CSV has no data rows")

    headers = rows[0].keys()
    id_col = first_match(headers, ["id", "ticket_id", "ticket number", "number"])
    subject_col = first_match(headers, ["subject", "title", "summary"])
    desc_col = first_match(headers, ["description", "details", "body"])
    status_col = first_match(headers, ["status", "state"])
    priority_col = first_match(headers, ["priority", "severity", "impact"])
    created_col = first_match(headers, ["created_at", "created", "open_date", "opened"])
    closed_col = first_match(headers, ["closed_at", "resolved_at", "closed", "resolved"])
    assignee_col = first_match(headers, ["assignee", "owner", "agent", "assigned_to"])
    requester_col = first_match(headers, ["requester", "requestor", "submitter", "customer", "user"])
    resolution_hours_col = first_match(headers, ["resolution_hours", "time_to_resolve_hours", "ttr_hours"])

    category_counts = Counter()
    status_counts = Counter()
    priority_counts = Counter()
    assignee_counts = Counter()
    month_counts = Counter()
    words = Counter()
    resolution_times = []
    category_resolution = defaultdict(list)
    recurring_issue_signatures = Counter()

    categorized_rows = []

    for row in rows:
        subject = row.get(subject_col, "") if subject_col else ""
        desc = row.get(desc_col, "") if desc_col else ""
        full_text = normalize(f"{subject} {desc}")

        category = detect_category(full_text)
        category_counts[category] += 1

        status = normalize(row.get(status_col, "unknown")) if status_col else "unknown"
        priority = normalize(row.get(priority_col, "unspecified")) if priority_col else "unspecified"
        assignee = normalize(row.get(assignee_col, "unassigned")) if assignee_col else "unassigned"

        status_counts[status or "unknown"] += 1
        priority_counts[priority or "unspecified"] += 1
        assignee_counts[assignee or "unassigned"] += 1

        if created_col:
            dt = parse_date(row.get(created_col, ""))
            if dt:
                month_counts[dt.strftime("%Y-%m")] += 1

        for token in tokenize(full_text):
            words[token] += 1

        if resolution_hours_col:
            ttr = safe_float(row.get(resolution_hours_col, ""))
        else:
            opened = parse_date(row.get(created_col, "")) if created_col else None
            closed = parse_date(row.get(closed_col, "")) if closed_col else None
            ttr = ((closed - opened).total_seconds() / 3600.0) if opened and closed else None

        if ttr is not None and ttr >= 0:
            resolution_times.append(ttr)
            category_resolution[category].append(ttr)

        recurring_issue_signatures[" ".join(tokenize(subject)[:6])] += 1 if subject else 0

        categorized_rows.append(
            {
                "ticket_id": row.get(id_col, "") if id_col else "",
                "subject": subject,
                "requester": row.get(requester_col, "") if requester_col else "",
                "category": category,
            }
        )

    sorted_ttr = sorted(resolution_times)
    ttr_stats = {
        "count": len(sorted_ttr),
        "median": round(median(sorted_ttr), 2) if sorted_ttr else None,
        "p75": round(percentile(sorted_ttr, 0.75), 2) if sorted_ttr else None,
        "p90": round(percentile(sorted_ttr, 0.90), 2) if sorted_ttr else None,
    }

    top_categories = category_counts.most_common(5)
    top_issue_signatures = [
        (sig, c)
        for sig, c in recurring_issue_signatures.most_common(10)
        if sig and c > 1
    ]

    chatbot_candidates = []
    for cat, count in top_categories:
        median_ttr = None
        if category_resolution[cat]:
            median_ttr = round(median(sorted(category_resolution[cat])), 2)
        chatbot_candidates.append(
            {
                "category": cat,
                "volume": count,
                "median_ttr_hours": median_ttr,
                "auto_response": AUTO_RESPONSE_LIBRARY.get(cat, AUTO_RESPONSE_LIBRARY["other"]),
            }
        )

    return {
        "total_tickets": len(rows),
        "columns_detected": {
            "id": id_col,
            "subject": subject_col,
            "description": desc_col,
            "status": status_col,
            "priority": priority_col,
            "created": created_col,
            "closed": closed_col,
            "assignee": assignee_col,
            "requester": requester_col,
            "resolution_hours": resolution_hours_col,
        },
        "category_counts": top_categories,
        "status_counts": status_counts.most_common(),
        "priority_counts": priority_counts.most_common(),
        "assignee_counts": assignee_counts.most_common(10),
        "month_counts": sorted(month_counts.items()),
        "top_keywords": words.most_common(20),
        "ttr_stats": ttr_stats,
        "recurring_issues": top_issue_signatures,
        "chatbot_candidates": chatbot_candidates,
        "sample_tagged_tickets": categorized_rows[:20],
    }


def build_recommendations(results: Dict[str, object]) -> List[str]:
    recs = []
    total = results["total_tickets"]
    categories = results["category_counts"]

    if categories:
        leader, leader_count = categories[0]
        pct = leader_count / total * 100
        recs.append(
            f"Prioritize automation for '{leader}' first because it represents {pct:.1f}% of ticket volume."
        )

    ttr = results["ttr_stats"]
    if ttr["median"] is not None and ttr["p90"] is not None:
        recs.append(
            f"Set SLA monitoring on median/p90 resolution time (currently {ttr['median']}h / {ttr['p90']}h). Focus escalations on long-tail tickets."
        )

    top_assignees = results["assignee_counts"]
    if top_assignees:
        assignee, count = top_assignees[0]
        recs.append(
            f"Review load balancing: top assignee '{assignee}' owns {count} tickets in this export."
        )

    recurring = results["recurring_issues"]
    if recurring:
        recs.append(
            "Convert top recurring issue signatures into knowledge-base articles and chatbot intents."
        )

    recs.append(
        "Implement intent triage at intake: classify tickets into password/access, network/VPN, software, hardware, and permissions before assigning."
    )
    return recs


def write_markdown(results: Dict[str, object], output_path: Path) -> None:
    recs = build_recommendations(results)

    lines = [
        "# Help Desk Ticket Analysis",
        "",
        f"- Total tickets analyzed: **{results['total_tickets']}**",
        "",
        "## 1) Trend Snapshot",
        "",
        "### Top Categories",
    ]
    for cat, count in results["category_counts"]:
        lines.append(f"- {cat}: {count}")

    lines.extend(["", "### Status Distribution"])
    for status, count in results["status_counts"]:
        lines.append(f"- {status}: {count}")

    lines.extend(["", "### Priority Distribution"])
    for priority, count in results["priority_counts"]:
        lines.append(f"- {priority}: {count}")

    lines.extend(["", "### Monthly Ticket Volume"])
    if results["month_counts"]:
        for month, count in results["month_counts"]:
            lines.append(f"- {month}: {count}")
    else:
        lines.append("- No parseable created dates found")

    lines.extend(["", "## 2) Resolution Time (hours)"])
    ttr = results["ttr_stats"]
    if ttr["count"]:
        lines.extend(
            [
                f"- Samples: {ttr['count']}",
                f"- Median: {ttr['median']}",
                f"- P75: {ttr['p75']}",
                f"- P90: {ttr['p90']}",
            ]
        )
    else:
        lines.append("- No resolution times could be derived from this file")

    lines.extend(["", "## 3) Recurring Issues", ""])
    if results["recurring_issues"]:
        for sig, count in results["recurring_issues"]:
            lines.append(f"- `{sig}`: {count}")
    else:
        lines.append("- No recurring subject signatures detected")

    lines.extend(["", "## 4) Auto-Response Templates + Chatbot Intents", ""])
    for item in results["chatbot_candidates"]:
        lines.extend(
            [
                f"### Intent: {item['category']}",
                f"- Volume: {item['volume']}",
                f"- Median TTR (hours): {item['median_ttr_hours']}",
                f"- Suggested auto-response: {item['auto_response']}",
                "",
            ]
        )

    lines.extend(["## 5) Recommendations", ""])
    for rec in recs:
        lines.append(f"- {rec}")

    output_path.write_text("\n".join(lines), encoding="utf-8")


def main() -> None:
    parser = argparse.ArgumentParser(description="Analyze help desk ticket CSV export")
    parser.add_argument("csv_path", type=Path, help="Path to CSV export")
    parser.add_argument(
        "--output",
        type=Path,
        default=Path("ticket_analysis_report.md"),
        help="Path to output markdown report",
    )
    args = parser.parse_args()

    if not args.csv_path.exists():
        raise FileNotFoundError(f"CSV not found: {args.csv_path}")

    results = analyze(args.csv_path)
    write_markdown(results, args.output)
    print(f"Report written to {args.output}")


if __name__ == "__main__":
    main()
