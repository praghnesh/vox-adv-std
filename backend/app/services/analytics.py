from datetime import datetime, timedelta, timezone
from io import BytesIO

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from motor.motor_asyncio import AsyncIOMotorCollection  # noqa: E402

from app.models.document import DailyUploadPoint, DocumentStatsResponse, FileType, ProcessingStatus  # noqa: E402


async def compute_document_stats(collection: AsyncIOMotorCollection) -> DocumentStatsResponse:
    """Aggregate summary counts, storage metrics, and distributions from MongoDB."""
    pipeline = [
        {
            "$facet": {
                "totals": [
                    {
                        "$group": {
                            "_id": None,
                            "total_documents": {"$sum": 1},
                            "total_storage_bytes": {"$sum": {"$ifNull": ["$file_size", 0]}},
                            "total_words_extracted": {"$sum": {"$ifNull": ["$word_count", 0]}},
                        }
                    }
                ],
                "by_status": [
                    {"$group": {"_id": "$processing_status", "count": {"$sum": 1}}}
                ],
                "by_file_type": [
                    {"$group": {"_id": "$file_type", "count": {"$sum": 1}}}
                ],
                "recent": [
                    {
                        "$match": {
                            "upload_date": {
                                "$gte": datetime.now(timezone.utc) - timedelta(days=6)
                            }
                        }
                    },
                    {
                        "$group": {
                            "_id": {
                                "$dateToString": {"format": "%Y-%m-%d", "date": "$upload_date"}
                            },
                            "count": {"$sum": 1},
                        }
                    },
                ],
            }
        }
    ]

    aggregated = await collection.aggregate(pipeline).to_list(length=1)
    result = aggregated[0] if aggregated else {}

    totals = (result.get("totals") or [{}])[0]
    total_documents = int(totals.get("total_documents", 0))
    total_storage_bytes = int(totals.get("total_storage_bytes", 0))
    total_words_extracted = int(totals.get("total_words_extracted", 0))

    status_counts = {status.value: 0 for status in ProcessingStatus}
    for row in result.get("by_status") or []:
        key = row.get("_id")
        if key in status_counts:
            status_counts[key] = int(row.get("count", 0))

    type_counts = {ftype.value: 0 for ftype in FileType}
    for row in result.get("by_file_type") or []:
        key = row.get("_id")
        if key in type_counts:
            type_counts[key] = int(row.get("count", 0))

    processed_count = status_counts[ProcessingStatus.PROCESSED.value]
    failed_count = status_counts[ProcessingStatus.FAILED.value]
    pending_count = (
        status_counts[ProcessingStatus.PENDING.value]
        + status_counts[ProcessingStatus.PROCESSING.value]
    )

    recent_map = {row["_id"]: int(row["count"]) for row in (result.get("recent") or []) if row.get("_id")}
    today = datetime.now(timezone.utc).date()
    recent_uploads = [
        DailyUploadPoint(
            date=(today - timedelta(days=offset)).isoformat(),
            count=recent_map.get((today - timedelta(days=offset)).isoformat(), 0),
        )
        for offset in range(6, -1, -1)
    ]

    return DocumentStatsResponse(
        total_documents=total_documents,
        processed_count=processed_count,
        failed_count=failed_count,
        pending_count=pending_count,
        failed_or_pending_count=failed_count + pending_count,
        total_storage_bytes=total_storage_bytes,
        total_words_extracted=total_words_extracted,
        by_file_type=type_counts,
        by_status=status_counts,
        recent_uploads=recent_uploads,
    )


def generate_stats_chart_png(stats: DocumentStatsResponse) -> bytes:
    """Render a clean Matplotlib summary chart PNG for dashboard visualization."""
    fig, axes = plt.subplots(1, 2, figsize=(9.6, 3.8), dpi=140)
    fig.patch.set_facecolor("#ffffff")

    # Left: Processing Status Breakdown
    ax1 = axes[0]
    status_labels = ["Processed", "Pending", "Failed"]
    status_values = [stats.processed_count, stats.pending_count, stats.failed_count]
    status_colors = ["#10b981", "#f59e0b", "#ef4444"]
    bars1 = ax1.bar(status_labels, status_values, color=status_colors, width=0.52, edgecolor="none")
    ax1.set_title("Processing Status", fontsize=11, fontweight="bold", color="#0f172a", pad=10)
    ax1.set_ylabel("Documents", fontsize=9, color="#475569")
    ax1.grid(axis="y", linestyle="--", alpha=0.35, color="#cbd5e1")
    ax1.set_axisbelow(True)
    ax1.spines["top"].set_visible(False)
    ax1.spines["right"].set_visible(False)
    ax1.yaxis.get_major_locator().set_params(integer=True)
    for bar, val in zip(bars1, status_values):
        ax1.text(
            bar.get_x() + bar.get_width() / 2,
            val + max(status_values + [1]) * 0.03,
            str(val),
            ha="center",
            va="bottom",
            fontsize=9,
            fontweight="bold",
            color="#1e293b",
        )

    # Right: File Type Breakdown
    ax2 = axes[1]
    type_labels = [k.upper() for k in stats.by_file_type.keys()]
    type_values = list(stats.by_file_type.values())
    type_colors = ["#3b82f6", "#6366f1", "#0ea5e9", "#8b5cf6"]
    bars2 = ax2.bar(type_labels, type_values, color=type_colors, width=0.52, edgecolor="none")
    ax2.set_title("Documents by Format", fontsize=11, fontweight="bold", color="#0f172a", pad=10)
    ax2.grid(axis="y", linestyle="--", alpha=0.35, color="#cbd5e1")
    ax2.set_axisbelow(True)
    ax2.spines["top"].set_visible(False)
    ax2.spines["right"].set_visible(False)
    ax2.yaxis.get_major_locator().set_params(integer=True)
    for bar, val in zip(bars2, type_values):
        ax2.text(
            bar.get_x() + bar.get_width() / 2,
            val + max(type_values + [1]) * 0.03,
            str(val),
            ha="center",
            va="bottom",
            fontsize=9,
            fontweight="bold",
            color="#1e293b",
        )

    max_y = max(status_values + type_values + [1])
    for ax in axes:
        ax.set_ylim(0, max_y * 1.22 + 0.5)
        ax.tick_params(colors="#475569", labelsize=9)

    plt.tight_layout(pad=1.6)
    buffer = BytesIO()
    fig.savefig(buffer, format="png", bbox_inches="tight", facecolor=fig.get_facecolor())
    plt.close(fig)
    buffer.seek(0)
    return buffer.getvalue()
