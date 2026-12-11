---
name: blog-post-prep
description: Prepare a draft blog post for publishing by measuring its length and reading time and producing a clean URL slug. Use when someone shares a draft and asks if it is ready to post.
allowed-tools: text_stats slugify
---

# Blog post prep

Use this when a user hands you a draft post and wants it ready to publish.

## Steps

1. Call `text_stats` on the full body (not the title).
2. Call `slugify` on the title. Keep the default `max_length` of 60.
3. Report back in this shape:

   ```
   Slug: <slug>
   Length: <words> words, about <reading_time_minutes> min read
   Verdict: <one line>
   ```

## Verdict rules

- Under 300 words: say it reads as a short note, and suggest adding one concrete example.
- 300 to 2,000 words: say it is a good length.
- Over 2,000 words: suggest splitting it into a series, and name a natural break point.
- If any paragraph is longer than about 150 words, point to it and suggest splitting it.

Do not rewrite the post unless the user asks for it.
