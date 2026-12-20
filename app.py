import math
import re
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

import yaml
from flask import Flask, abort, render_template

app = Flask(__name__)
PROJECT_ROOT = Path(__file__).resolve().parent
CATEGORY_HEADING = re.compile(r"^#\s+(\d+)\.\s+(.+)$")
TOPIC_HEADING = re.compile(r"^##\s+(\d+)\.(\d+)\s+(.+)$")
INLINE_MARKUP = re.compile(r"\*\*(.+?)\*\*|\*([^*]+?)\*")
READ_TIME = re.compile(r"(\d+)\s+min(?:ute)?s?\s+read", re.IGNORECASE)
COMING_SOON_SOURCE = "comming_soon.html"


def _slugify(value: str) -> str:
    return re.sub(r"-+", "-", re.sub(r"[^a-z0-9]+", "-", value.casefold())).strip("-")


def _normalise_title(value: str) -> str:
    return re.sub(r"[^a-z0-9]+", "", value.casefold())


def _resolve_image_url(
    image: str,
    *,
    width: int,
    quality: int,
    https_error: str,
) -> str:
    parsed_image = urlsplit(image)
    if parsed_image.scheme or image.startswith("//"):
        if parsed_image.scheme.lower() != "https" or not parsed_image.netloc:
            raise ValueError(https_error)
        return image
    return (
        f"https://images.unsplash.com/{image}"
        f"?auto=format&fit=crop&w={width}&q={quality}"
    )


def _inline_segments(text: str) -> list[dict[str, Any]]:
    segments: list[dict[str, Any]] = []
    cursor = 0

    for match in INLINE_MARKUP.finditer(text):
        if match.start() > cursor:
            segments.append({"text": text[cursor:match.start()]})
        if match.group(1) is not None:
            segments.append({"text": match.group(1), "bold": True})
        else:
            segments.append({"text": match.group(2), "italic": True})
        cursor = match.end()

    if cursor < len(text):
        segments.append({"text": text[cursor:]})
    return segments


def _parse_story(lines: list[str], title: str) -> dict[str, Any]:
    display_title = title
    standfirst = ""
    read_minutes: int | None = None
    content_start = 0

    for index, line in enumerate(lines):
        text = line.strip()
        if not text:
            continue
        if text == "**Story script**":
            content_start = index + 1
            break

        read_match = READ_TIME.search(text)
        if "|" in text and read_match:
            metadata = text.strip("*").split("|")
            display_title = metadata[0].strip()
            read_minutes = int(read_match.group(1))
            content_start = index + 1
            continue

        if text.startswith("*") and text.endswith("*") and not text.startswith("**"):
            standfirst = text[1:-1].strip()
            content_start = index + 1
            continue

        content_start = index
        break
    else:
        content_start = len(lines)

    blocks: list[dict[str, Any]] = []
    current: list[str] = []

    def finish_paragraph() -> None:
        if not current:
            return
        text = " ".join(current)
        text = re.sub(r"\s+---\s+", " — ", text)
        blocks.append({"type": "paragraph", "text": text, "segments": _inline_segments(text)})
        current.clear()

    for line in lines[content_start:]:
        text = line.strip().rstrip("\\").strip()
        if not text:
            finish_paragraph()
        elif text.startswith("### "):
            finish_paragraph()
            blocks.append({"type": "heading", "text": text[4:].strip()})
        elif text == "---" or text.startswith("# "):
            finish_paragraph()
            break
        else:
            current.append(text)

    finish_paragraph()
    if not any(block["type"] == "paragraph" for block in blocks):
        raise ValueError(f"Topic '{title}' has an empty story.")

    story_text = " ".join(block["text"] for block in blocks)
    words = story_text.split()
    first_paragraph = next(block["text"] for block in blocks if block["type"] == "paragraph")
    excerpt_source = standfirst or first_paragraph
    excerpt_words = excerpt_source.split()
    excerpt = " ".join(excerpt_words[:34])
    if len(excerpt_words) > 34:
        excerpt += "..."

    return {
        "display_title": display_title,
        "standfirst": standfirst,
        "blocks": blocks,
        "excerpt": excerpt,
        "read_minutes": read_minutes or max(1, math.ceil(len(words) / 200)),
    }


def _apply_article_images(
    topics: list[dict[str, Any]],
    image_config: Any,
    category_title: str,
) -> None:
    if image_config is None:
        return
    if not isinstance(image_config, dict):
        raise ValueError(f"Category '{category_title}' article_images must be a mapping.")

    topics_by_slug = {topic["slug"]: topic for topic in topics}
    for topic_slug, placements in image_config.items():
        topic = topics_by_slug.get(topic_slug)
        if topic is None:
            raise ValueError(
                f"Category '{category_title}' has article images for unknown topic '{topic_slug}'."
            )
        if not isinstance(placements, list):
            raise ValueError(
                f"Article images for topic '{topic_slug}' must be a list."
            )

        paragraph_count = sum(block["type"] == "paragraph" for block in topic["blocks"])
        images_after: dict[int, list[dict[str, str]]] = {}
        for placement in placements:
            if not isinstance(placement, dict):
                raise ValueError(f"Article image placements for '{topic_slug}' must be mappings.")
            paragraph_number = placement.get("after_paragraph")
            image = placement.get("image")
            alt = placement.get("alt")
            if (
                type(paragraph_number) is not int
                or paragraph_number < 1
                or paragraph_number > paragraph_count
            ):
                raise ValueError(
                    f"Article image for '{topic_slug}' must follow a valid paragraph number."
                )
            if not isinstance(image, str) or not image.strip():
                raise ValueError(
                    f"Article images for '{topic_slug}' must define an image ID or URL."
                )
            if not isinstance(alt, str) or not alt.strip():
                raise ValueError(f"Article images for '{topic_slug}' must define alt text.")
            image = image.strip()
            image_url = _resolve_image_url(
                image,
                width=1200,
                quality=85,
                https_error=f"Article image URLs for '{topic_slug}' must use HTTPS.",
            )
            images_after.setdefault(paragraph_number, []).append(
                {
                    "type": "image",
                    "image": image,
                    "image_url": image_url,
                    "alt": alt.strip(),
                }
            )

        blocks: list[dict[str, Any]] = []
        paragraph_number = 0
        for block in topic["blocks"]:
            blocks.append(block)
            if block["type"] == "paragraph":
                paragraph_number += 1
                blocks.extend(images_after.get(paragraph_number, []))
        topic["blocks"] = blocks


def _load_topic_source(path: Path) -> tuple[dict[int, str], dict[int, list[dict[str, Any]]]]:
    lines = path.read_text(encoding="utf-8").splitlines()
    source_categories: dict[int, str] = {}
    topic_headers: list[tuple[int, int, int, str]] = []
    current_category: int | None = None

    for line_number, line in enumerate(lines):
        category_match = CATEGORY_HEADING.match(line)
        if category_match:
            current_category = int(category_match.group(1))
            source_categories[current_category] = category_match.group(2).strip()
            continue

        topic_match = TOPIC_HEADING.match(line)
        if topic_match:
            category_number = int(topic_match.group(1))
            topic_number = int(topic_match.group(2))
            if current_category != category_number:
                raise ValueError(f"Topic heading on line {line_number + 1} is outside its category.")
            topic_headers.append(
                (line_number, category_number, topic_number, topic_match.group(3).strip())
            )

    topics_by_category: dict[int, list[dict[str, Any]]] = {}
    for line_number, category_number, topic_number, title in topic_headers:
        section_end = next(
            (
                index
                for index in range(line_number + 1, len(lines))
                if lines[index].startswith("# ")
                or lines[index].startswith("## ")
            ),
            len(lines),
        )
        section = lines[line_number + 1:section_end]
        story = _parse_story(section, title)

        topics_by_category.setdefault(category_number, []).append(
            {
                "number": topic_number,
                "title": title,
                "slug": _slugify(title),
                **story,
            }
        )

    return source_categories, topics_by_category


def _load_site_data() -> tuple[dict[str, Any], list[dict[str, Any]]]:
    config_path = PROJECT_ROOT / "config.yml"
    config = yaml.safe_load(config_path.read_text(encoding="utf-8"))
    if not isinstance(config, dict) or not isinstance(config.get("site"), dict):
        raise ValueError("config.yml must define a site mapping.")
    if not isinstance(config.get("categories"), list):
        raise ValueError("config.yml must define a categories list.")

    categories: list[dict[str, Any]] = []
    configured_sections: set[int] = set()
    content_cache: dict[
        str, tuple[dict[int, str], dict[int, list[dict[str, Any]]]]
    ] = {}

    for item in config["categories"]:
        if not isinstance(item, dict):
            raise ValueError("Each category in config.yml must be a mapping.")

        content_source = item.get("content_source")
        if not isinstance(content_source, str):
            raise ValueError(f"Category '{item.get('title', '')}' must define content_source.")

        source_section = item.get("source_section")
        if not isinstance(source_section, int) or source_section in configured_sections:
            raise ValueError("Each category must have a unique integer source_section.")
        configured_sections.add(source_section)

        is_coming_soon = content_source == COMING_SOON_SOURCE
        if is_coming_soon:
            topics: list[dict[str, Any]] = []
        else:
            if content_source not in content_cache:
                content_cache[content_source] = _load_topic_source(PROJECT_ROOT / content_source)
            source_categories, topics_by_category = content_cache[content_source]

            source_title = source_categories.get(source_section)
            if source_title is None or _normalise_title(source_title) != _normalise_title(item["title"]):
                raise ValueError(f"Category '{item['title']}' does not match the topic source.")

            topics = sorted(
                topics_by_category.get(source_section, []),
                key=lambda topic: topic["number"],
            )
            if len({topic["slug"] for topic in topics}) != len(topics):
                raise ValueError(f"Category '{item['title']}' contains duplicate topic slugs.")
            _apply_article_images(topics, item.get("article_images"), item["title"])

        category = dict(item)
        category["topics"] = topics
        category["is_coming_soon"] = is_coming_soon
        category_image = item.get("image")
        if not isinstance(category_image, str) or not category_image.strip():
            raise ValueError(f"Category '{item['title']}' must define an image ID or URL.")
        category["image_card_url"] = _resolve_image_url(
            category_image.strip(),
            width=900,
            quality=85,
            https_error=f"Category image URLs for '{item['title']}' must use HTTPS.",
        )
        category["image_hero_url"] = _resolve_image_url(
            category_image.strip(),
            width=2000,
            quality=90,
            https_error=f"Category image URLs for '{item['title']}' must use HTTPS.",
        )
        categories.append(category)

    return config["site"], categories


SITE, CATEGORIES = _load_site_data()
_CATEGORY_BY_SLUG = {category["slug"]: category for category in CATEGORIES}


@app.context_processor
def inject_site_config() -> dict[str, Any]:
    return {"site": SITE}


@app.route("/")
def home():
    return render_template("index.html", categories=CATEGORIES)


@app.route("/categories/<category_slug>/")
def category_page(category_slug: str):
    category = _CATEGORY_BY_SLUG.get(category_slug)
    if category is None:
        abort(404)
    if category["is_coming_soon"]:
        return render_template("comming_soon.html", category=category)
    return render_template("category.html", category=category)


@app.route("/categories/<category_slug>/<topic_slug>/")
def topic_page(category_slug: str, topic_slug: str):
    category = _CATEGORY_BY_SLUG.get(category_slug)
    if category is None:
        abort(404)

    topic_index = next(
        (index for index, topic in enumerate(category["topics"]) if topic["slug"] == topic_slug),
        None,
    )
    if topic_index is None:
        abort(404)

    topics = category["topics"]
    return render_template(
        "topic.html",
        category=category,
        topic=topics[topic_index],
        previous_topic=topics[topic_index - 1] if topic_index > 0 else None,
        next_topic=topics[topic_index + 1] if topic_index + 1 < len(topics) else None,
    )


if __name__ == "__main__":
    app.run()
