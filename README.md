# KnowledgeBank

A personal knowledge management application for collecting and organizing
articles and notes. Built with Python, Streamlit and SQLite.

This is Phase 1 of a Python course exam project.

## Features

- Create new articles with a title and content.
- Browse all saved articles, sorted by most recently updated.
- Search articles by title or content.
- Edit existing articles.
- Delete articles with a confirmation step.
- Permanent storage in a local SQLite database.

## Requirements

- Python 3.11 or newer
- [uv](https://github.com/astral-sh/uv) for dependency management

## Installation

```bash
cd knowledgebank
uv sync
```

## Running the app

```bash
uv run streamlit run app.py
```

Then open the URL that Streamlit prints (usually http://localhost:8501).

## Project structure

```
knowledgebank/
    app.py            # Streamlit user interface
    models.py         # Pydantic Article model
    database.py       # SQLite setup and CRUD operations
    pyproject.toml    # Project configuration and dependencies
    .gitignore
    README.md
```

The SQLite database file `knowledgebank.db` is created automatically the
first time the app starts.
