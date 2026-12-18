import hashlib
import os
import tempfile
import uuid

import streamlit as st

from doc_analyzer.chroma_store import delete_collection
from doc_analyzer.chat_store import (
    add_message,
    create_chat,
    get_chat,
    initialize_database,
    list_chats,
    list_messages,
    save_document,
    set_chat_title_if_new,
)
from doc_analyzer.document_loader import load_document
from doc_analyzer.rag_pipeline import ask_question, index_document

st.set_page_config(page_title="Document Analyzer", page_icon="📄")
initialize_database()

for key, default in (
    ("profile_name", ""),
    ("profile_email", ""),
    ("is_logged_in", False),
    ("active_chat_id", None),
    ("page", "chat"),
):
    if key not in st.session_state:
        st.session_state[key] = default


@st.dialog("Sign in to Document Analyzer")
def show_login_dialog():
    st.write("Enter your name and email to open your document workspace.")
    st.caption("This profile prompt does not verify your identity.")

    with st.form("login_form"):
        name = st.text_input("Name")
        email = st.text_input("Email")
        submitted = st.form_submit_button("Continue", use_container_width=True)

    if submitted:
        normalized_email = email.strip().casefold()
        if not name.strip() or "@" not in normalized_email:
            st.error("Enter your name and a valid email address.")
        else:
            st.session_state.profile_name = name.strip()
            st.session_state.profile_email = normalized_email
            st.session_state.is_logged_in = True
            st.rerun()


if not st.session_state.is_logged_in:
    show_login_dialog()
    st.stop()

st.markdown(
    """
    <style>
    .top-navbar {
        position: sticky;
        top: 0;
        z-index: 1000;
        margin: -1rem -1rem 1.5rem;
        padding: 1rem 1.5rem;
        background: var(--background-color);
        border-bottom: 1px solid rgba(128, 128, 128, 0.25);
    }

    .top-navbar h1 {
        margin: 0;
        font-size: 1.5rem;
        line-height: 1.4;
    }
    </style>
    <div class="top-navbar">
        <h1>AI Powered Document Analyzer</h1>
    </div>
    """,
    unsafe_allow_html=True,
)

with st.sidebar:
    st.header("Your profile")
    st.caption(st.session_state.profile_name)
    st.caption(st.session_state.profile_email)
    st.caption("Profile only — identity is not verified.")
    if st.button("Log out", use_container_width=True):
        st.session_state.profile_name = ""
        st.session_state.profile_email = ""
        st.session_state.is_logged_in = False
        st.session_state.active_chat_id = None
        st.session_state.page = "chat"
        st.rerun()

    st.divider()
    if st.button("Upload document", use_container_width=True):
        st.session_state.page = "upload"
    if st.button("New chat", use_container_width=True):
        if st.session_state.profile_email:
            st.session_state.active_chat_id = create_chat(
                st.session_state.profile_email
            )
            st.session_state.page = "chat"
        else:
            st.warning("Save your profile before starting a chat.")

    st.subheader("Chat history")
    if st.session_state.profile_email:
        for chat in list_chats(st.session_state.profile_email):
            label = chat["title"]
            if chat["document_name"]:
                label = f"{label} · {chat['document_name']}"
            if st.button(
                label,
                key=f"history_{chat['id']}",
                use_container_width=True,
            ):
                st.session_state.active_chat_id = chat["id"]
                st.session_state.page = "chat"
    else:
        st.caption("Your saved chats will appear here.")

email = st.session_state.profile_email
active_chat_id = st.session_state.active_chat_id

if not email:
    st.info("Save your name and email in the sidebar to use the document analyzer.")
elif st.session_state.page == "upload":
    st.header("Upload a document")
    st.write("Upload a PDF or DOCX file to index it for this chat.")

    with st.form("upload_form"):
        uploaded_file = st.file_uploader("Choose a document", type=["pdf", "docx"])
        upload_submitted = st.form_submit_button("Index document")

    if upload_submitted and uploaded_file is None:
        st.error("Choose a PDF or DOCX file first.")
    elif upload_submitted:
        uploaded_bytes = uploaded_file.getvalue()
        document_hash = hashlib.sha256(uploaded_bytes).hexdigest()
        if active_chat_id is None:
            active_chat_id = create_chat(email)
            st.session_state.active_chat_id = active_chat_id

        chat = get_chat(active_chat_id, email)
        if chat is None:
            st.error("Select or create a chat before uploading a document.")
        elif chat["document_hash"] == document_hash:
            st.success("This document is already indexed in the selected chat.")
        else:
            file_extension = os.path.splitext(uploaded_file.name)[1].lower()
            with tempfile.NamedTemporaryFile(
                delete=False, suffix=file_extension
            ) as tmp:
                tmp.write(uploaded_bytes)
                temp_path = tmp.name

            try:
                text = load_document(temp_path)
            finally:
                os.unlink(temp_path)

            if not text.strip():
                st.error("No text could be extracted from this document.")
            else:
                new_collection_name = f"doc_{uuid.uuid4().hex}"
                index_document(text, new_collection_name)
                save_document(
                    active_chat_id,
                    email,
                    new_collection_name,
                    uploaded_file.name,
                    document_hash,
                )
                if chat["collection_name"]:
                    delete_collection(chat["collection_name"])
                st.success("Document indexed. Open the chat to ask questions.")
                st.session_state.page = "chat"
                st.rerun()
elif email:
    st.header("Chat")
    if active_chat_id is None:
        st.info("Choose **New chat** or open an item from chat history.")
    else:
        chat = get_chat(active_chat_id, email)
        if chat is None:
            st.session_state.active_chat_id = None
            st.warning("That chat is not available for this email.")
        else:
            if chat["document_name"]:
                st.caption(f"Document: {chat['document_name']}")
            else:
                st.info("Upload a document before asking questions.")

            for message in list_messages(active_chat_id):
                with st.chat_message(message["role"]):
                    st.markdown(message["content"])

            question = st.chat_input(
                "Ask a question about the uploaded document",
                disabled=not bool(chat["collection_name"]),
            )
            if question and question.strip():
                clean_question = question.strip()
                add_message(active_chat_id, "user", clean_question)
                set_chat_title_if_new(active_chat_id, clean_question)
                answer = ask_question(clean_question, chat["collection_name"])
                add_message(active_chat_id, "assistant", answer)
                st.rerun()