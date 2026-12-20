# EUREKA
The World Is Full of Questions. Explore fascinating discoveries, extraordinary facts and incredible stories.

Article images are optional. Add an `article_images` mapping to a category in `config.yml`, keyed by topic slug. Each placement uses a one-based paragraph number and either an Unsplash photo ID or a direct HTTPS image URL:

```yaml
article_images:
  the-day-the-universe-began:
    - after_paragraph: 3
      image: https://example.com/images/nebula.jpg
      alt: A glowing nebula surrounded by stars
```

To show a styled placeholder for a category that is not ready yet, set its `content_source` to `comming_soon.html`. The category remains visible in the category list and opens a coming-soon page instead of loading a story source.
