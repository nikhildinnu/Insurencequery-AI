import streamlit as st
import os
from dotenv import load_dotenv
from agents.orchestrator_agent import create_orchestrator_agent

load_dotenv()

st.set_page_config(page_title="Insurance Chat Assistant", layout="wide")

if "history" not in st.session_state:
    st.session_state.history = []  # list of (role, text, meta_dict)

def render_message(role, text, meta=None):
    if role == "user":
        st.markdown(f"**You:** {text}")
    else:
        st.markdown(f"**Assistant:** {text}")
        if meta:
            # show extracted IDs and any DB/S3 results
            if meta.get("extracted_ids"):
                st.markdown("**Extracted IDs:**")
                for k, v in meta["extracted_ids"].items():
                    st.markdown(f"- {k}: `{v}`")
            if meta.get("db_results"):
                st.markdown("**DB Results:**")
                for k, v in meta["db_results"].items():
                    if k != "raw_response":
                        st.markdown(f"- {k}: {v}")
            if meta.get("s3_results"):
                st.markdown("**S3 Results:**")
                for k, v in meta["s3_results"].items():
                    if k != "raw_response":
                        st.markdown(f"- {k}: {v}")

st.title("Insurance Chat Assistant")
st.write("Ask about claims, policies, customers or request documents. Type a claim/policy ID or a question.")

with st.form("query_form", clear_on_submit=False):
    user_query = st.text_input("Enter claim/policy number or question", "")
    submitted = st.form_submit_button("Send")

if submitted and user_query.strip():
    # append user message
    st.session_state.history.append(("user", user_query, None))
    # Show spinner while processing
    with st.spinner("Processing with orchestrator..."):
        try:
            orchestrator = create_orchestrator_agent()
            result = orchestrator.process_query(user_query)
            # result expected to be a dict with keys: success, final_response, extracted_ids, db_results, s3_results
            assistant_text = result.get("final_response") or ("(no response)")
            meta = {
                "extracted_ids": result.get("extracted_ids"),
                "db_results": result.get("db_results"),
                "s3_results": result.get("s3_results"),
                "success": result.get("success"),
                "error": result.get("error"),
            }
            st.session_state.history.append(("assistant", assistant_text, meta))
        except Exception as e:
            err_text = f"Error while processing: {str(e)}"
            st.session_state.history.append(("assistant", err_text, {"success": False, "error": str(e)}))

# Render conversation history
for role, text, meta in st.session_state.history:
    render_message(role, text, meta)
