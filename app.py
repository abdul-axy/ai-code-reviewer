import streamlit as st
import groq
import bcrypt
import os
import random
import smtplib
from email.mime.text import MIMEText
from dotenv import load_dotenv

load_dotenv()

# PAGE CONFIG
st.set_page_config(
    page_title="AI Code Reviewer",
    page_icon="🤖",
    layout="wide"
)

# CUSTOM CSS
st.markdown("""
<style>
    .main { background-color: #0e1117; }
    .stTextInput>div>div>input { background-color: #1e2130; color: white; }
    .stTextArea>div>div>textarea { background-color: #1e2130; color: white; }
    .title-text { font-size: 42px; font-weight: bold; color: #00d4ff; text-align: center; }
    .subtitle-text { font-size: 18px; color: #888; text-align: center; margin-bottom: 30px; }
    .result-box { background-color: #1e2130; padding: 20px; border-radius: 10px; margin: 10px 0; border-left: 4px solid #00d4ff; }
    .success-box { background-color: #1e2130; padding: 20px; border-radius: 10px; border-left: 4px solid #00ff88; }
</style>
""", unsafe_allow_html=True)

# SESSION STATE
if "users_db" not in st.session_state:
    st.session_state.users_db = {}
if "logged_in" not in st.session_state:
    st.session_state.logged_in = False
if "current_user" not in st.session_state:
    st.session_state.current_user = ""
if "otp_store" not in st.session_state:
    st.session_state.otp_store = {}
if "page" not in st.session_state:
    st.session_state.page = "login"

# EMAIL OTP
def send_otp(email):
    otp = str(random.randint(100000, 999999))
    st.session_state.otp_store[email] = otp
    try:
        sender = os.getenv("EMAIL_ADDRESS")
        password = os.getenv("EMAIL_PASSWORD")
        msg = MIMEText(f"Your OTP for AI Code Reviewer is: {otp}\n\nValid for 10 minutes.")
        msg["Subject"] = "Your OTP - AI Code Reviewer"
        msg["From"] = sender
        msg["To"] = email
        with smtplib.SMTP_SSL("smtp.gmail.com", 465) as server:
            server.login(sender, password)
            server.sendmail(sender, email, msg.as_string())
        return True, otp
    except Exception as e:
        print(f"Email error: {str(e)}")
        return False, otp

# AUTH FUNCTIONS
def signup_user(email, password):
    if not email or not password:
        return False, "Please fill in all fields."
    if "@" not in email:
        return False, "Please enter a valid email address."
    if len(password) < 6:
        return False, "Password must be at least 6 characters."
    if email in st.session_state.users_db:
        return False, "This email is already registered. Please login."
    hashed = bcrypt.hashpw(password.encode(), bcrypt.gensalt())
    st.session_state.users_db[email] = hashed
    return True, "Account created successfully!"

def login_user(email, password):
    if not email or not password:
        return False, "Please fill in all fields."
    if email not in st.session_state.users_db:
        return False, "Email not found. Please sign up first."
    stored = st.session_state.users_db[email]
    if bcrypt.checkpw(password.encode(), stored):
        return True, f"Welcome back, {email}!"
    return False, "Incorrect password. Please try again."

# PARSE REVIEW
def parse_review(response):
    bugs, suggestions, score = "", "", ""
    current = ""
    for line in response.split("\n"):
        line_upper = line.upper()
        if "BUGS:" in line_upper:
            current = "bugs"
            inline = line.split(":", 1)[-1].strip()
            if inline:
                bugs += inline + "\n"
        elif "SUGGESTIONS:" in line_upper:
            current = "suggestions"
            inline = line.split(":", 1)[-1].strip()
            if inline:
                suggestions += inline + "\n"
        elif "SCORE:" in line_upper:
            current = "score"
            score = line.split(":", 1)[-1].strip()
        elif current == "bugs" and line.strip():
            bugs += line.strip() + "\n"
        elif current == "suggestions" and line.strip():
            suggestions += line.strip() + "\n"
        elif current == "score" and line.strip() and not score:
            score = line.strip()
    return bugs.strip(), suggestions.strip(), score.strip()

# CODE REVIEW
def review_code(code, language):
    if not code.strip():
        return None
    api_key = os.getenv("GROQ_API_KEY")
    client = groq.Groq(api_key=api_key)

    from rag_engine import retrieve_context
    context = retrieve_context(code, language)
    rag_section = f"\nUse these coding best practices as reference:\n---\n{context}\n---\n" if context else ""

    prompt = f"""You are a senior software engineer conducting a professional code review.
{rag_section}
You are reviewing {language} code. Do NOT treat this as Python. Review strictly based on {language} syntax and best practices only.

Analyze the following {language} code:

{code}

IMPORTANT: Review this as {language} code only. Do not mark valid {language} syntax as bugs.

Respond in EXACTLY this format:

BUGS:
- List each bug or error found
- If no bugs, write "No bugs found"

SUGGESTIONS:
- List 3 specific improvements
- Be specific and actionable

SCORE:
X/10 - One sentence explanation"""

    try:
        response = client.chat.completions.create(
            model="llama-3.1-8b-instant",
            messages=[{"role": "user", "content": prompt}],
            max_tokens=500,
            temperature=0.3
        )
        return response.choices[0].message.content
    except Exception as e:
        return f"Error: {str(e)}"

# LOGIN PAGE
def show_login_page():
    st.markdown('<p class="title-text">AI Code Reviewer</p>', unsafe_allow_html=True)
    st.markdown('<p class="subtitle-text">Professional AI-Powered Code Analysis</p>', unsafe_allow_html=True)

    col1, col2, col3 = st.columns([1, 2, 1])
    with col2:
        tab1, tab2 = st.tabs(["Login", "Sign Up"])

        with tab1:
            st.markdown("### Welcome Back")
            email = st.text_input("Email Address", key="login_email", placeholder="you@example.com")
            password = st.text_input("Password", type="password", key="login_pass", placeholder="Enter your password")
            if st.button("Login", use_container_width=True, type="primary"):
                success, msg = login_user(email, password)
                if success:
                    st.session_state.logged_in = True
                    st.session_state.current_user = email
                    st.session_state.page = "reviewer"
                    st.rerun()
                else:
                    st.error(msg)

        with tab2:
            st.markdown("### Create Account")
            new_email = st.text_input("Email Address", key="signup_email", placeholder="you@example.com")
            new_password = st.text_input("Password", type="password", key="signup_pass", placeholder="Min 6 characters")

            if st.button("Send OTP", use_container_width=True, type="primary"):
                if not new_email or "@" not in new_email:
                    st.error("Please enter a valid email address.")
                elif not new_password or len(new_password) < 6:
                    st.error("Password must be at least 6 characters.")
                elif new_email in st.session_state.users_db:
                    st.error("Email already registered. Please login.")
                else:
                    email_sent, otp = send_otp(new_email)
                    st.session_state.pending_email = new_email
                    st.session_state.pending_password = new_password
                    if email_sent:
                        st.success("OTP sent to your email!")
                    else:
                        st.warning("Could not send email. Use the OTP below for testing.")
                        st.info(f"Your OTP is: {otp}")

            if "pending_email" in st.session_state:
                st.markdown("---")
                otp_input = st.text_input("Enter OTP", key="otp_input", placeholder="6-digit OTP")
                if st.button("Verify OTP and Create Account", use_container_width=True, type="primary"):
                    stored_otp = st.session_state.otp_store.get(st.session_state.pending_email)
                    if otp_input == stored_otp:
                        success, msg = signup_user(st.session_state.pending_email, st.session_state.pending_password)
                        if success:
                            del st.session_state.pending_email
                            del st.session_state.pending_password
                            st.success("Account created! Please go to Login tab.")
                        else:
                            st.error(msg)
                    else:
                        st.error("Invalid OTP. Please try again.")

# REVIEWER PAGE
def show_reviewer_page():
    col1, col2 = st.columns([4, 1])
    with col1:
        st.markdown('<p class="title-text">AI Code Reviewer</p>', unsafe_allow_html=True)
    with col2:
        st.markdown(f"<br>User: {st.session_state.current_user}", unsafe_allow_html=True)
        if st.button("Logout"):
            st.session_state.logged_in = False
            st.session_state.current_user = ""
            st.session_state.page = "login"
            st.rerun()

    st.markdown("---")
    col_left, col_right = st.columns([1, 1])

    with col_left:
        st.markdown("### Submit Your Code")
        language = st.selectbox(
            "Programming Language",
            ["Python", "JavaScript", "Java", "C++", "HTML", "CSS", "TypeScript"]
        )
        code = st.text_area(
            "Paste your code here",
            height=350,
            placeholder="Paste your code here..."
        )
        if st.button("Review My Code", use_container_width=True, type="primary"):
            if not code.strip():
                st.error("Please enter some code before reviewing.")
            else:
                with st.spinner("Analyzing your code... Please wait."):
                    result = review_code(code, language)
                    if result:
                        st.session_state.review_result = result
                    else:
                        st.error("Something went wrong. Please try again.")

    with col_right:
        st.markdown("### Review Results")
        if "review_result" in st.session_state and st.session_state.review_result:
            bugs, suggestions, score = parse_review(st.session_state.review_result)
            st.markdown("#### Bugs Found")
            st.markdown(f'<div class="result-box">{bugs if bugs else "No bugs found"}</div>', unsafe_allow_html=True)
            st.markdown("#### Suggestions")
            st.markdown(f'<div class="result-box">{suggestions if suggestions else "Code looks good!"}</div>', unsafe_allow_html=True)
            st.markdown("#### Score")
            st.markdown(f'<div class="success-box"><h2>{score if score else "N/A"}</h2></div>', unsafe_allow_html=True)
        else:
            st.info("Your code review results will appear here after analysis.")
            st.markdown("""
            **What this reviewer checks:**
            - Bugs and errors
            - Code improvements
            - Overall quality score
            - Best practices
            """)

# MAIN
if st.session_state.page == "login":
    show_login_page()
elif st.session_state.page == "reviewer":
    show_reviewer_page()