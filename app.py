import logging
import os

import streamlit as st
from pydantic import ValidationError

import ai_service
import database
from importer import MAX_PDF_BYTES, PDFImportError, extract_text_from_pdf
from models import Article
from search import search_articles

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s - %(message)s")

LOCAL_MODE = os.environ.get("KNOWLEDGEBANK_LOCAL") == "1"
LOCAL_USER_ISS = "local"
LOCAL_USER_SUB = "local-user"
LOCAL_USER_EMAIL = "local@knowledgebank"

st.set_page_config(page_title="KnowledgeBank", page_icon="📚", layout="wide")

database.init_db()

USER_SESSION_KEYS = [
    "user_id",
    "edit_id",
    "delete_id",
    "page",
    "ai_suggestions",
    "ai_suggestions_applied",
    "anthropic_api_key",
    "prefill_title",
    "prefill_content",
]


def clear_user_session() -> None:
    for key in USER_SESSION_KEYS:
        st.session_state.pop(key, None)


def require_login() -> None:
    """Show login screen when the user is not authenticated. Does not return in that case."""
    if LOCAL_MODE:
        return
    if not getattr(st.user, "is_logged_in", False):
        st.title("📚 KnowledgeBank")
        st.write("Sign in to access your private library.")
        if st.button("Sign in", type="primary"):
            st.login()
        st.stop()


def current_user_id() -> int:
    """Return the local user id for the signed-in user, creating one if needed."""
    if "user_id" in st.session_state:
        return int(st.session_state["user_id"])

    if LOCAL_MODE:
        iss, sub, email = LOCAL_USER_ISS, LOCAL_USER_SUB, LOCAL_USER_EMAIL
    else:
        iss = getattr(st.user, "iss", None) or ""
        sub = getattr(st.user, "sub", None) or ""
        email = getattr(st.user, "email", "") or ""
        if not iss or not sub:
            st.error("The identity provider did not return a stable user id. Please try again.")
            st.stop()

    user_id = database.get_or_create_user(iss, sub, email)
    st.session_state["user_id"] = user_id
    return user_id


def format_datetime(value) -> str:
    return value.strftime("%Y-%m-%d %H:%M") if value else ""


def parse_tags(text: str):
    return [tag.strip() for tag in text.split(",") if tag.strip()]


def content_preview(content: str, length: int = 200) -> str:
    text = content.strip().replace("\n", " ")
    return text if len(text) <= length else text[:length] + "..."


def article_meta_line(article: Article) -> str:
    parts = []
    if article.category:
        parts.append(f"📂 {article.category}")
    if article.tags:
        parts.append("🏷️ " + ", ".join(article.tags))
    return " · ".join(parts)


def render_article_card(article: Article) -> None:
    st.markdown(f"**{article.title}**")
    meta = article_meta_line(article)
    if meta:
        st.caption(meta)


def page_browse(user_id: int) -> None:
    st.title("📚 My Articles")

    categories = database.list_categories(user_id)
    filter_options = ["All categories"] + categories

    col_filter, col_count = st.columns([3, 1])
    selected = col_filter.selectbox("Filter by category", filter_options)
    category_filter = "" if selected == "All categories" else selected
    articles = database.list_articles(user_id, category_filter)
    col_count.metric("Articles", len(articles))

    st.divider()

    if not articles:
        st.info("No articles found. Create your first one from the sidebar.")
        return

    for article in articles:
        with st.expander(f"{article.title}  —  updated {format_datetime(article.updated_at)}"):
            meta = article_meta_line(article)
            if meta:
                st.caption(meta)
            if article.source:
                st.caption(f"🔗 {article.source}")
            st.caption(f"Created {format_datetime(article.created_at)}")
            st.divider()
            st.write(article.content)

            col1, col2, _ = st.columns([1, 1, 4])
            if col1.button("Edit", key=f"edit-{article.id}", use_container_width=True):
                st.session_state["edit_id"] = article.id
                st.session_state["page"] = "Edit"
                st.rerun()
            if col2.button("Delete", key=f"delete-{article.id}", use_container_width=True):
                st.session_state["delete_id"] = article.id
                st.rerun()

    delete_id = st.session_state.get("delete_id")
    if delete_id is not None:
        article = database.get_article(user_id, delete_id)
        if article is None:
            st.session_state.pop("delete_id", None)
        else:
            st.warning(f"Are you sure you want to delete '{article.title}'?")
            col1, col2 = st.columns(2)
            if col1.button("Yes, delete"):
                database.delete_article(user_id, delete_id)
                st.session_state.pop("delete_id", None)
                st.success("Article deleted.")
                st.rerun()
            if col2.button("Cancel"):
                st.session_state.pop("delete_id", None)
                st.rerun()


def page_search(user_id: int) -> None:
    st.title("🔎 Search")

    query = st.text_input("Search query", placeholder="Type one or more words", label_visibility="collapsed")

    if not query.strip():
        st.info("Enter a search query to see relevance-ranked results.")
        return

    articles = database.list_articles(user_id)
    results = search_articles(articles, query)

    if not results:
        st.warning("No matching articles found.")
        return

    st.caption(f"{len(results)} result(s), sorted by relevance.")
    st.divider()
    for article, score in results:
        with st.expander(f"{article.title}  —  score: {score}"):
            render_article_card(article)
            st.write(content_preview(article.content))
            if st.button("Open article", key=f"open-{article.id}"):
                st.session_state["edit_id"] = article.id
                st.session_state["page"] = "Edit"
                st.rerun()


def page_create(user_id: int) -> None:
    st.title("✍️ Create Article")

    with st.expander("📄 Import text from a PDF (optional)"):
        st.caption(
            "Only PDFs with selectable text are supported (max "
            f"{MAX_PDF_BYTES // (1024 * 1024)} MB). Scanned image PDFs will not work."
        )
        uploaded_pdf = st.file_uploader("Upload PDF", type=["pdf"], label_visibility="collapsed")
        if uploaded_pdf is not None and st.button("Extract text from PDF"):
            try:
                extracted = extract_text_from_pdf(uploaded_pdf)
                st.session_state["prefill_content"] = extracted
                st.session_state["prefill_title"] = uploaded_pdf.name.rsplit(".", 1)[0]
                st.success("Text extracted. You can edit it below before saving.")
            except PDFImportError as error:
                st.error(str(error))

    prefill_title = st.session_state.pop("prefill_title", "")
    prefill_content = st.session_state.pop("prefill_content", "")

    with st.form("create_form", clear_on_submit=True):
        title = st.text_input("Title", value=prefill_title)
        col1, col2 = st.columns(2)
        category = col1.text_input("Category", placeholder="e.g. Python, History")
        tags_text = col2.text_input("Tags", placeholder="Comma separated, e.g. sqlite, tutorial")
        source = st.text_input("Source reference", placeholder="URL or book reference")
        content = st.text_area("Content", value=prefill_content, height=300)
        submitted = st.form_submit_button("Save", type="primary")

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
                user_id,
                article.title,
                article.content,
                article.category,
                article.tags,
                article.source,
            )
            st.success("Article saved.")


def render_ai_analysis(user_id: int, article: Article) -> None:
    api_key = st.session_state.get("anthropic_api_key", "")
    if not ai_service.is_configured(api_key):
        st.info("Enter your Anthropic API key in the sidebar to enable AI analysis.")
        return

    st.warning(
        "Clicking 'Analyze article' will send the article content to an "
        "external AI service (Anthropic). Only click if that is acceptable."
    )

    if ai_service.was_content_truncated(article.content):
        st.caption(
            f"The article is long. Only the first {ai_service.MAX_CONTENT_CHARS} "
            "characters will be analyzed."
        )

    if st.button("Analyze article"):
        with st.spinner("Contacting AI service..."):
            try:
                suggestions = ai_service.analyze_article(article.content, api_key)
                st.session_state["ai_suggestions"] = suggestions.model_dump()
            except ai_service.AIServiceError as error:
                st.error(str(error))
                st.session_state.pop("ai_suggestions", None)

    suggestions = st.session_state.get("ai_suggestions")
    if not suggestions:
        return

    st.markdown("**Review the suggestions before applying them.**")
    summary = st.text_area("Summary", value=suggestions.get("summary", ""), height=120, key="ai_summary")
    key_points_text = st.text_area(
        "Key points (one per line)",
        value="\n".join(suggestions.get("key_points", [])),
        height=120,
        key="ai_key_points",
    )
    tags_text = st.text_input(
        "Suggested tags (comma separated)",
        value=", ".join(suggestions.get("suggested_tags", [])),
        key="ai_tags",
    )

    col1, col2 = st.columns(2)
    if col1.button("Apply to article fields"):
        key_points = [line.strip() for line in key_points_text.splitlines() if line.strip()]
        bullet_block = "\n".join(f"- {point}" for point in key_points)
        new_content = article.content
        if summary.strip():
            new_content = f"Summary: {summary.strip()}\n\n" + new_content
        if bullet_block:
            new_content += "\n\nKey points:\n" + bullet_block
        st.session_state["ai_suggestions_applied"] = {
            "content": new_content,
            "tags": tags_text,
            "title": article.title,
        }
        st.session_state.pop("ai_suggestions", None)
        st.success("Suggestions applied to the form below. Review and press 'Save changes'.")
        st.rerun()
    if col2.button("Discard suggestions"):
        st.session_state.pop("ai_suggestions", None)
        st.rerun()


def page_edit(user_id: int) -> None:
    st.title("🛠️ Edit Article")

    edit_id = st.session_state.get("edit_id")
    if edit_id is None:
        st.info("Select an article to edit from the 'My Articles' page.")
        return

    article = database.get_article(user_id, edit_id)
    if article is None:
        st.error("Article not found.")
        return

    suggested = st.session_state.get("ai_suggestions_applied", {})
    default_title = suggested.get("title", article.title)
    default_tags = suggested.get("tags", ", ".join(article.tags))
    default_content = suggested.get("content", article.content)
    st.session_state.pop("ai_suggestions_applied", None)

    with st.form("edit_form"):
        title = st.text_input("Title", value=default_title)
        col1, col2 = st.columns(2)
        category = col1.text_input("Category", value=article.category)
        tags_text = col2.text_input("Tags", value=default_tags)
        source = st.text_input("Source reference", value=article.source)
        content = st.text_area("Content", value=default_content, height=300)
        submitted = st.form_submit_button("Save changes", type="primary")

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
                user_id,
                edit_id,
                updated.title,
                updated.content,
                updated.category,
                updated.tags,
                updated.source,
            )
            st.success("Article updated.")

    st.divider()
    with st.expander("🤖 AI analysis (optional)"):
        render_ai_analysis(user_id, article)


PAGES = {
    "My Articles": page_browse,
    "Search": page_search,
    "Create": page_create,
    "Edit": page_edit,
}


def main() -> None:
    require_login()
    user_id = current_user_id()

    st.sidebar.title("📚 KnowledgeBank")
    if LOCAL_MODE:
        st.sidebar.caption("Running in local mode")
    else:
        st.sidebar.caption(f"Signed in as {getattr(st.user, 'email', '')}")
        if st.sidebar.button("Log out", use_container_width=True):
            clear_user_session()
            st.logout()
    st.sidebar.divider()

    default_page = st.session_state.get("page", "My Articles")
    page_names = list(PAGES.keys())
    previous_page = st.session_state.get("page", default_page)
    choice = st.sidebar.radio(
        "Navigation",
        page_names,
        index=page_names.index(default_page),
        label_visibility="collapsed",
    )
    if choice != previous_page:
        st.session_state.pop("delete_id", None)
    st.session_state["page"] = choice

    st.sidebar.divider()
    with st.sidebar.expander("🔑 AI settings"):
        st.text_input(
            "Anthropic API key",
            type="password",
            key="anthropic_api_key",
            help="Stored only in this browser session. Get a key at console.anthropic.com.",
        )
        if ai_service.is_configured(st.session_state.get("anthropic_api_key", "")):
            st.caption("✅ AI analysis enabled")

    PAGES[choice](user_id)


main()
