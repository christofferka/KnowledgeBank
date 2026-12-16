import streamlit as st
from pydantic import ValidationError

import database
from models import Article
from search import search_articles

st.set_page_config(page_title="KnowledgeBank", page_icon="📚", layout="wide")

database.init_db()


def format_datetime(value) -> str:
    return value.strftime("%Y-%m-%d %H:%M") if value else ""


def parse_tags(text: str):
    return [tag.strip() for tag in text.split(",") if tag.strip()]


def content_preview(content: str, length: int = 200) -> str:
    text = content.strip().replace("\n", " ")
    return text if len(text) <= length else text[:length] + "..."


def render_article_card(article: Article) -> None:
    st.markdown(f"**{article.title}**")
    meta_parts = []
    if article.category:
        meta_parts.append(f"📂 {article.category}")
    if article.tags:
        meta_parts.append("🏷️ " + ", ".join(article.tags))
    if meta_parts:
        st.caption(" · ".join(meta_parts))


def page_browse() -> None:
    st.title("📚 My Articles")

    categories = database.list_categories()
    filter_options = ["All categories"] + categories
    selected = st.selectbox("Filter by category", filter_options)
    category_filter = "" if selected == "All categories" else selected

    articles = database.list_articles(category_filter)

    if not articles:
        st.info("No articles found. Create your first one from the sidebar.")
        return

    for article in articles:
        with st.expander(f"{article.title}  —  updated {format_datetime(article.updated_at)}"):
            if article.category:
                st.caption(f"📂 Category: {article.category}")
            if article.tags:
                st.caption("🏷️ Tags: " + ", ".join(article.tags))
            if article.source:
                st.caption(f"🔗 Source: {article.source}")
            st.caption(f"Created: {format_datetime(article.created_at)}")
            st.write(article.content)

            col1, col2 = st.columns(2)
            if col1.button("Edit", key=f"edit-{article.id}"):
                st.session_state["edit_id"] = article.id
                st.session_state["page"] = "Edit"
                st.rerun()
            if col2.button("Delete", key=f"delete-{article.id}"):
                st.session_state["delete_id"] = article.id
                st.rerun()

    delete_id = st.session_state.get("delete_id")
    if delete_id is not None:
        article = database.get_article(delete_id)
        if article:
            st.warning(f"Are you sure you want to delete '{article.title}'?")
            col1, col2 = st.columns(2)
            if col1.button("Yes, delete"):
                database.delete_article(delete_id)
                st.session_state.pop("delete_id", None)
                st.success("Article deleted.")
                st.rerun()
            if col2.button("Cancel"):
                st.session_state.pop("delete_id", None)
                st.rerun()


def page_search() -> None:
    st.title("🔎 Search")

    query = st.text_input("Search query", placeholder="Type one or more words")

    if not query.strip():
        st.info("Enter a search query to see relevance-ranked results.")
        return

    articles = database.list_articles()
    results = search_articles(articles, query)

    if not results:
        st.warning("No matching articles found.")
        return

    st.caption(f"{len(results)} result(s), sorted by relevance.")
    for article, score in results:
        with st.expander(f"{article.title}  —  score: {score}"):
            render_article_card(article)
            st.write(content_preview(article.content))
            if st.button("Open article", key=f"open-{article.id}"):
                st.session_state["edit_id"] = article.id
                st.session_state["page"] = "Edit"
                st.rerun()


def page_create() -> None:
    st.title("✍️ Create Article")

    with st.form("create_form", clear_on_submit=True):
        title = st.text_input("Title")
        category = st.text_input("Category", placeholder="e.g. Python, History")
        tags_text = st.text_input("Tags", placeholder="Comma separated, e.g. sqlite, tutorial")
        source = st.text_input("Source reference", placeholder="URL or book reference")
        content = st.text_area("Content", height=300)
        submitted = st.form_submit_button("Save")

        if submitted:
            try:
                article = Article(
                    title=title.strip(),
                    content=content.strip(),
                    category=category.strip(),
                    tags=parse_tags(tags_text),
                    source=source.strip(),
                )
            except ValidationError:
                st.error("Title and content are required.")
                return
            database.create_article(
                article.title,
                article.content,
                article.category,
                article.tags,
                article.source,
            )
            st.success("Article saved.")


def page_edit() -> None:
    st.title("🛠️ Edit Article")

    edit_id = st.session_state.get("edit_id")
    if edit_id is None:
        st.info("Select an article to edit from the 'My Articles' page.")
        return

    article = database.get_article(edit_id)
    if article is None:
        st.error("Article not found.")
        return

    with st.form("edit_form"):
        title = st.text_input("Title", value=article.title)
        category = st.text_input("Category", value=article.category)
        tags_text = st.text_input("Tags", value=", ".join(article.tags))
        source = st.text_input("Source reference", value=article.source)
        content = st.text_area("Content", value=article.content, height=300)
        submitted = st.form_submit_button("Save changes")

        if submitted:
            try:
                updated = Article(
                    title=title.strip(),
                    content=content.strip(),
                    category=category.strip(),
                    tags=parse_tags(tags_text),
                    source=source.strip(),
                )
            except ValidationError:
                st.error("Title and content are required.")
                return
            database.update_article(
                edit_id,
                updated.title,
                updated.content,
                updated.category,
                updated.tags,
                updated.source,
            )
            st.success("Article updated.")


PAGES = {
    "My Articles": page_browse,
    "Search": page_search,
    "Create": page_create,
    "Edit": page_edit,
}

st.sidebar.title("KnowledgeBank")
default_page = st.session_state.get("page", "My Articles")
page_names = list(PAGES.keys())
choice = st.sidebar.radio("Navigation", page_names, index=page_names.index(default_page))
st.session_state["page"] = choice

PAGES[choice]()
