
import json
import requests
import streamlit as st

API_URL = "http://127.0.0.1:8000"


# ============================================================
# PAGE CONFIGURATION
# ============================================================

st.set_page_config(
    page_title="Autonomous AI Agent",
    page_icon="🤖",
    layout="wide"
)

st.title("Autonomous AI Product & Engineering Agent")
st.caption("AI-powered issue understanding and engineering workflow")


# ============================================================
# SESSION STATE
# ============================================================

if "selected_issue" not in st.session_state:
    st.session_state.selected_issue = None

if "messages" not in st.session_state:
    st.session_state.messages = []

if "investigation_results" not in st.session_state:
    st.session_state.investigation_results = {}
# ============================================================
# API HELPERS
# ============================================================

def get_issues():
    try:
        response = requests.get(
            f"{API_URL}/issues",
            timeout=10
        )
        response.raise_for_status()
        return response.json()

    except requests.RequestException:
        return []


def load_messages(issue_id):
    try:
        response = requests.get(
            f"{API_URL}/issues/{issue_id}/messages",
            timeout=30
        )
        response.raise_for_status()
        st.session_state.messages = response.json()

    except requests.RequestException as error:
        st.error(f"Could not load conversation: {error}")


def create_issue(title, description):
    response = requests.post(
        f"{API_URL}/issues",
        json={
            "title": title,
            "description": description
        },
        timeout=180
    )
    response.raise_for_status()
    return response.json()


def send_message(issue_id, content):
    response = requests.post(
        f"{API_URL}/issues/{issue_id}/messages",
        json={"content": content},
        timeout=180
    )
    response.raise_for_status()
    return response.json()


def get_issue_details(issue_id):
    response = requests.get(
        f"{API_URL}/issues/{issue_id}",
        timeout=15
    )
    response.raise_for_status()
    return response.json()


def get_prd(issue_id):
    response = requests.get(
        f"{API_URL}/issues/{issue_id}/prd",
        timeout=30
    )

    if response.status_code == 404:
        return None

    response.raise_for_status()
    return response.json()


def submit_review(issue_id, reviewer, decision, comments):
    response = requests.post(
        f"{API_URL}/issues/{issue_id}/review",
        json={
            "reviewer": reviewer,
            "decision": decision,
            "comments": comments
        },
        timeout=30
    )
    response.raise_for_status()
    return response.json()


def get_audit_history(issue_id):
    response = requests.get(
        f"{API_URL}/issues/{issue_id}/audit",
        timeout=15
    )
    response.raise_for_status()
    return response.json()

def investigate_bug(issue_id):
    response = requests.post(
        f"{API_URL}/issues/{issue_id}/investigate",
        timeout=60
    )
    response.raise_for_status()
    return response.json()
# ============================================================
# PRD DISPLAY
# ============================================================

def display_list(title, items):
    st.markdown(f"#### {title}")

    if not items:
        st.caption("No information provided yet.")
        return

    for item in items:
        st.markdown(f"- {item}")


def display_prd(prd):

    st.divider()
    st.header("Product Requirements Document")

    st.caption("AI-generated first draft — pending human review")

    st.subheader(prd.get("title", "Product Requirements"))

    st.markdown("### 1. Business Problem")
    st.write(prd.get("business_problem", "Not specified."))

    st.markdown("### 2. Target Users")
    display_list("User Groups", prd.get("target_users", []))

    st.markdown("### 3. Proposed Solution")
    st.write(prd.get("proposed_solution", "Not specified."))

    st.markdown("### 4. Functional Requirements")
    display_list(
        "Required Capabilities",
        prd.get("functional_requirements", [])
    )

    st.markdown("### 5. Non-Functional Requirements")
    display_list(
        "Quality and System Requirements",
        prd.get("non_functional_requirements", [])
    )

    st.markdown("### 6. Acceptance Criteria")
    display_list(
        "Conditions for Acceptance",
        prd.get("acceptance_criteria", [])
    )

    st.markdown("### 7. Success Metrics")
    display_list(
        "Measurable Outcomes",
        prd.get("success_metrics", [])
    )

    st.markdown("### 8. Constraints")
    display_list("Known Constraints", prd.get("constraints", []))

    st.markdown("### 9. Assumptions")
    display_list("Assumptions", prd.get("assumptions", []))

    st.markdown("### 10. Open Questions")
    display_list(
        "Items Requiring Further Clarification",
        prd.get("open_questions", [])
    )

    st.divider()

    st.info(
        "This PRD is an AI-generated draft. "
        "It has not been approved by a human reviewer."
    )

    st.download_button(
        label="Download PRD as JSON",
        data=json.dumps(
            prd,
            indent=4,
            ensure_ascii=False
        ),
        file_name="product_requirements_document.json",
        mime="application/json"
    )


# ============================================================
# SIDEBAR: ISSUE HISTORY
# ============================================================

with st.sidebar:

    st.header("Issue History")

    if st.button("＋ New Issue", use_container_width=True):
        st.session_state.selected_issue = None
        st.session_state.messages = []
        st.rerun()

    issues = get_issues()

    for item in issues:

        label = f"#{item['id']} — {item['title']}"

        if st.button(
            label,
            key=f"issue_{item['id']}",
            use_container_width=True
        ):
            st.session_state.selected_issue = item["id"]
            load_messages(item["id"])
            st.rerun()


# ============================================================
# MAIN APPLICATION: CREATE ISSUE
# ============================================================

if st.session_state.selected_issue is None:

    st.subheader("Describe your problem")

    with st.form("new_issue_form"):

        title = st.text_input(
            "Issue title",
            placeholder="e.g. Collection dashboard shows incorrect values"
        )

        description = st.text_area(
            "Describe the issue or requirement",
            placeholder=(
                "Explain what happened, what you expected, "
                "or what you want to build..."
            ),
            height=160
        )

        submitted = st.form_submit_button(
            "Submit to AI Agent",
            use_container_width=True
        )

        if submitted:

            if len(title.strip()) < 3 or len(description.strip()) < 5:

                st.error(
                    "Please provide a valid title and description."
                )

            else:

                try:

                    with st.spinner(
                        "AI agent is analysing your request..."
                    ):
                        result = create_issue(title, description)

                    st.session_state.selected_issue = result["issue_id"]

                    load_messages(result["issue_id"])

                    st.success("Issue created successfully!")
                    st.rerun()

                except requests.RequestException as error:

                    st.error(
                        f"Could not submit issue: {error}"
                    )


# ============================================================
# MAIN APPLICATION: SELECTED ISSUE
# ============================================================

else:

    issue_id = st.session_state.selected_issue

    # Initialize these variables before any API calls.
    # This prevents NameError even if an API request fails.
    issue = None
    latest_issue = None
    prd_response = None

    # --------------------------------------------------------
    # ISSUE DETAILS
    # --------------------------------------------------------

    try:

        issue = get_issue_details(issue_id)

        st.subheader(f"Issue #{issue_id}")

        st.write(f"**Title:** {issue['title']}")
        st.write(f"**Category:** {issue['category']}")
        st.write(f"**Status:** {issue['status']}")

    except requests.RequestException as error:

        st.error(
            f"Could not retrieve issue details: {error}"
        )

    st.divider()

    # --------------------------------------------------------
    # CONVERSATION
    # --------------------------------------------------------

    st.subheader("Conversation")

    for message in st.session_state.messages:

        role = (
            "assistant"
            if message["role"] == "assistant"
            else "user"
        )

        with st.chat_message(role):
            st.write(message["content"])

    user_message = st.chat_input(
        "Provide more information..."
    )

    if user_message:

        try:

            with st.spinner(
                "Agent is processing your response..."
            ):

                send_message(issue_id, user_message)

            load_messages(issue_id)
            st.rerun()

        except requests.RequestException as error:

            st.error(
                f"Could not send message: {error}"
            )

    # --------------------------------------------------------
    # CURRENT STATUS
    # --------------------------------------------------------

    try:

        latest_issue = get_issue_details(issue_id)

        st.caption(
            f"Current status: {latest_issue['status']}"
        )

    except requests.RequestException:

        latest_issue = issue


    # --------------------------------------------------------
    # BUG INVESTIGATION
    # --------------------------------------------------------

    if latest_issue and latest_issue["category"] == "bug":

        st.divider()
        st.header("Autonomous Bug Investigation")

        st.write(
            "Investigate the issue using the controlled "
            "engineering sandbox."
        )

        if latest_issue["status"] == "ready_for_investigation":

            if st.button(
                "Investigate Bug",
                type="primary"
            ):

                try:
                    with st.spinner(
                        "Inspecting evidence and running tests..."
                    ):
                        result = investigate_bug(issue_id)

                    st.session_state.investigation_results[issue_id] = result
                    st.success("Investigation completed!")

                except requests.RequestException as error:
                    st.error(f"Investigation failed: {error}")

        result = st.session_state.investigation_results.get(issue_id)

        if result:

            st.subheader("Investigation Findings")

            col1, col2, col3 = st.columns(3)

            col1.metric("Actual Total", f"₹{result['actual_total']}")
            col2.metric("Expected Total", f"₹{result['expected_total']}")
            col3.metric("Difference", f"₹{result['difference']}")

            st.markdown("### Root Cause")
            st.write(result["root_cause"])

            st.markdown("### Proposed Fix")
            st.write(result["proposed_fix"])

            st.markdown("### Verification Tests")

            for test in result["tests"]:
                if test["passed"]:
                    st.success(
                        f"{test['name']} — Passed"
                    )
                else:
                    st.error(
                        f"{test['name']} — Failed"
                    )

            with st.expander("View Investigation Evidence"):
                st.json(result["evidence"])

            st.info(
                "No production data or source code was modified. "
                "Human approval is required before implementation."
            )

    # --------------------------------------------------------
    # GENERATED PRD
    # --------------------------------------------------------

    try:

        prd_response = get_prd(issue_id)

        if prd_response:

            display_prd(prd_response["prd"])

        elif latest_issue and latest_issue["status"] in [
            "waiting_for_user",
            "gathering_requirements"
        ]:

            st.info(
                "The agent is still gathering requirements. "
                "The PRD will appear here when sufficient "
                "information has been collected."
            )

        elif latest_issue and latest_issue["status"] == "ready_for_review":

            st.warning(
                "The issue is ready for review, but no PRD "
                "was found in its saved agent state."
            )

    except requests.RequestException as error:

        st.error(
            f"Could not retrieve the PRD: {error}"
        )

    # ========================================================
    # HUMAN REVIEW AND APPROVAL
    # ========================================================

    st.divider()
    st.header("Human Review")

    if prd_response:

        current_status = (
            latest_issue["status"]
            if latest_issue
            else "unknown"
        )

        if current_status == "approved":

            st.success(
                "This PRD has been approved by a human reviewer."
            )

        elif current_status == "changes_requested":

            st.warning(
                "Changes have been requested for this PRD."
            )

        else:

            st.info(
                "This PRD is an AI-generated draft. "
                "It requires human approval before being considered final."
            )

        # ----------------------------------------------------
        # REVIEW FORM
        # ----------------------------------------------------

        if current_status in [
            "ready_for_review",
            "changes_requested"
        ]:

            st.subheader("Review the PRD")

            with st.form("human_review_form"):

                reviewer = st.text_input(
                    "Reviewer Name",
                    placeholder="Enter your name"
                )

                comments = st.text_area(
                    "Review Comments",
                    placeholder="Enter feedback or suggestions..."
                )

                col1, col2 = st.columns(2)

                with col1:

                    approve = st.form_submit_button(
                        "Approve PRD",
                        type="primary",
                        use_container_width=True
                    )

                with col2:

                    request_changes = st.form_submit_button(
                        "Request Changes",
                        use_container_width=True
                    )

                if approve or request_changes:

                    if not reviewer.strip():

                        st.error(
                            "Please enter the reviewer name."
                        )

                    else:

                        decision = (
                            "approved"
                            if approve
                            else "changes_requested"
                        )

                        try:

                            submit_review(
                                issue_id,
                                reviewer.strip(),
                                decision,
                                comments.strip()
                            )

                            st.success(
                                f"Review submitted: "
                                f"{decision.replace('_', ' ').title()}"
                            )

                            st.rerun()

                        except requests.RequestException as error:

                            st.error(
                                f"Could not submit review: {error}"
                            )

        # ----------------------------------------------------
        # AUDIT HISTORY
        # ----------------------------------------------------

        st.subheader("Audit History")

        try:

            audit_logs = get_audit_history(issue_id)

            if audit_logs:

                for log in audit_logs:

                    with st.expander(
                        f"{log['action']} — {log['created_at']}"
                    ):

                        st.write(log["details"])

            else:

                st.caption(
                    "No audit events recorded yet."
                )

        except requests.RequestException as error:

            st.error(
                f"Could not retrieve audit history: {error}"
            )

    else:

        st.info(
            "Human review will become available once the agent "
            "has generated a PRD."
        )
