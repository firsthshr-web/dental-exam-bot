# Dental Exam Bot — Database foundation (Step 1)

This is the first implementation step for the dentistry end-of-term Telegram bot.
It keeps the existing `python-telegram-bot` approach and adds a PostgreSQL schema.

## Files

- `schema.sql`: creates the four core tables (`courses`, `exam_info`, `resources`, `media`).
- `database.py`: creates an asyncpg connection pool and applies the schema on startup.
- `config.py`: reads the Telegram token, database URL, and admin Telegram IDs from environment variables.
- `bot_legacy.py`: a copy of the original bot for reference; it is not yet connected to the new database.

## Environment variables

Set these in Railway Variables (or in a local `.env` file):

- `TOKEN`: Telegram bot token.
- `DATABASE_URL`: PostgreSQL connection URL supplied by Railway.
- `ADMIN_IDS`: comma-separated numeric Telegram user IDs allowed to use the admin panel.

For local development, install dependencies and load `.env` with `python-dotenv` from the eventual bot entry point.

## Data model

- One row in `courses` per course.
- At most one main exam record per course in `exam_info`. `exam_date` is nullable until announced; `exam_time` is optional and cannot be set without a date.
- `resources.kind` is either `notes` or `summary`; files are referenced by Telegram `file_id`, not stored in PostgreSQL or the Git repository.
- `media.kind` is either `movie` or `series`.

The student-facing overall exam schedule and each course's detailed exam page will both read from `courses` + `exam_info`, so an admin edit is reflected in both places automatically.

## Current status

This is the database foundation only. The bot has not yet been wired to PostgreSQL, and the admin conversation flow is the next implementation step. No real course dates or sample exam data are inserted.
