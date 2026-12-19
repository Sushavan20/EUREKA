from html import unescape
import re
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import yaml

from app import CATEGORIES, PROJECT_ROOT, _load_site_data, app


class ContentPageTests(unittest.TestCase):
    def setUp(self):
        self.client = app.test_client()

    def test_homepage_links_to_all_configured_categories(self):
        response = self.client.get("/")
        html = unescape(response.get_data(as_text=True))

        self.assertEqual(response.status_code, 200)
        self.assertIn("<title>EUREKA — FROM CURIOSITY TO CLARITY</title>", html)
        self.assertIn('href="/static/eureka-favicon.svg"', html)
        self.assertEqual(html.count('class="category-card search-card"'), len(CATEGORIES))
        for category in CATEGORIES:
            self.assertIn(f"/categories/{category['slug']}/", html)

        icon_response = self.client.get("/static/eureka-favicon.svg")
        self.assertEqual(icon_response.status_code, 200)
        self.assertIn("<svg", icon_response.get_data(as_text=True))

    def test_category_pages_list_their_topics(self):
        for category in CATEGORIES:
            with self.subTest(category=category["slug"]):
                response = self.client.get(f"/categories/{category['slug']}/")
                html = unescape(response.get_data(as_text=True))

                self.assertEqual(response.status_code, 200)
                self.assertEqual(
                    html.count('class="topic-card search-card"'),
                    len(category["topics"]),
                )
                self.assertIn(f"<title>EUREKA — {category['title']}</title>", html)
                self.assertIn(category["title"], html)

    def test_every_enabled_topic_has_a_story_page(self):
        for category in CATEGORIES:
            for topic in category["topics"]:
                with self.subTest(category=category["slug"], topic=topic["slug"]):
                    response = self.client.get(
                        f"/categories/{category['slug']}/{topic['slug']}/"
                    )
                    html = unescape(response.get_data(as_text=True))
                    first_paragraph = next(
                        block["text"] for block in topic["blocks"]
                        if block["type"] == "paragraph"
                    )

                    self.assertEqual(response.status_code, 200)
                    self.assertIn(f"<title>EUREKA — {topic['title']}</title>", html)
                    self.assertIn(topic["title"], html)
                    expected_paragraph = re.sub(r"\*+", "", first_paragraph)
                    visible_text = re.sub(r"<[^>]+>", "", html)
                    self.assertIn(expected_paragraph[:45], visible_text)

    def test_rich_markdown_story_format_renders_metadata_and_emphasis(self):
        if not CATEGORIES:
            self.skipTest("No categories are enabled.")

        category = CATEGORIES[0]
        topic = category["topics"][0]
        response = self.client.get(
            f"/categories/{category['slug']}/{topic['slug']}/"
        )
        html = unescape(response.get_data(as_text=True))

        self.assertEqual(response.status_code, 200)
        self.assertIn(topic["display_title"], html)
        self.assertIn(topic["standfirst"], html)
        self.assertIn(f"{topic['read_minutes']} min read", html)
        for block in topic["blocks"]:
            if block["type"] == "heading":
                self.assertIn(f"<h2>{block['text']}</h2>", html)
            for segment in block.get("segments", []):
                if segment.get("bold"):
                    self.assertIn(f"<strong>{segment['text']}</strong>", html)
                if segment.get("italic"):
                    self.assertIn(f"<em>{segment['text']}</em>", html)

    def test_loader_accepts_arbitrary_sections_and_topic_counts(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            project_root = Path(temporary_directory)
            source_lines = ["# 42. SAMPLE CATEGORY"]
            for topic_number in range(1, 21):
                source_lines.extend(
                    [f"## 42.{topic_number} Topic {topic_number}", "", "A sample story."]
                )
            (project_root / "sample.md").write_text(
                "\n".join(source_lines),
                encoding="utf-8",
            )
            config = {
                "site": {"brand": "EUREKA"},
                "categories": [
                    {
                        "source_section": 42,
                        "content_source": "sample.md",
                        "slug": "sample-category",
                        "title": "Sample Category",
                        "description": "A test category.",
                        "image": "sample-image",
                    }
                ],
            }
            (project_root / "config.yml").write_text(
                yaml.safe_dump(config),
                encoding="utf-8",
            )

            with patch("app.PROJECT_ROOT", project_root):
                _, categories = _load_site_data()

        self.assertEqual(len(categories), 1)
        self.assertEqual(categories[0]["source_section"], 42)
        self.assertEqual(len(categories[0]["topics"]), 20)

    def test_unknown_category_or_topic_returns_404(self):
        self.assertEqual(self.client.get("/categories/not-a-category/").status_code, 404)
        self.assertEqual(
            self.client.get("/categories/space-universe/not-a-topic/").status_code,
            404,
        )


if __name__ == "__main__":
    unittest.main()
