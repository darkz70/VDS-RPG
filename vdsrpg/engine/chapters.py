"""Открытие глав."""

from .. import data as D


def chapter_unlocked(player: dict, chapter: int) -> bool:
    """Глава доступна после победы над боссом предыдущей главы."""
    try:
        chapter = int(chapter)
    except (TypeError, ValueError):
        return False
    if not 1 <= chapter <= D.MAX_CHAPTERS:
        return False
    if chapter == 1:
        return True
    return player.get("progress", {}).get(f"{chapter - 1}:{D.LOCS_PER_CHAPTER}", 0) > 0


def unlocked_chapters(player: dict) -> list[int]:
    return [chapter for chapter in range(1, D.MAX_CHAPTERS + 1) if chapter_unlocked(player, chapter)]
