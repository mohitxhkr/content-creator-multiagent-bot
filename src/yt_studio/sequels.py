"""Associate explicit requests for a second episode with the original YouTube upload."""
import re
from typing import Any

MIN_VIEWS = 1000


def requests_part_two(text: str) -> bool:
    """Recognize requests in Hindi, Hinglish and English. A mention alone is ambiguous."""
    value = " ".join(text.casefold().replace("’", "'").split())
    if re.search(r"\b(?:no|not|don'?t|won'?t|never|stop|nahi+n?|nhi|mat|fake|bakwas|skip|without|"
                 r"boring|bad|hate|worst|bekaar|bekar)\b|नहीं|नही|मत\s|बेकार|न बन", value):
        return False
    if re.search(r"\b(?:part|pt|p)\s*[-.:#]?\s*(?:[3-9]|three)\b|(?:पार्ट|भाग)\s*(?:३|3|तीन)", value):
        return False
    target = re.search(
        r"\b(?:(?:part|pt|p)\s*[-.:#]?\s*(?:2|two|do|ii)|second part|next part|sequel)\b"
        r"|(?:पार्ट|भाग)\s*(?:२|2|दो|टू)(?![०-९0-9])|(?:दूसरा|अगला)\s*(?:भाग|पार्ट)", value,
    )
    if not target:
        return False
    if not (value[:target.start()] + value[target.end():]).strip(" ?.!,🙏❤️🔥"):
        return True
    return bool(re.search(
        r"\b(?:please|pl[sz]+|plz+|when|want|need|waiting|make|post|upload|bring|kab|kb|chahiye|chaiye|"
        r"bana+o|bnao|lao|jaldi|bhejo|daalo|dalo|aayega|ayega)\b|चाहिए|बनाओ|बनाइए|जल्दी|लाओ|कब|भेजो|डालो|प्लीज|प्लीज़",
        value,
    ))


def viewer_requests(videos: list[dict[str, Any]], comments: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Keep evidence IDs, never channel-wide question text or scores from another platform."""
    demand: dict[str, str] = {}
    for comment in comments:
        video_id = comment.get("video_id")
        if (video_id and comment.get("comment_id") and comment.get("is_viewer") is True
                and requests_part_two(str(comment.get("text") or ""))):
            demand[video_id] = comment["comment_id"]
    requests = []
    for video in videos:
        video_id = video.get("id")
        if video_id not in demand:
            continue
        try:
            views = int(video.get("views") or 0)
        except (ValueError, TypeError):
            continue
        if views >= MIN_VIEWS:
            requests.append({"video_id": video_id, "views": views, "comment_id": demand[video_id]})
    return requests
