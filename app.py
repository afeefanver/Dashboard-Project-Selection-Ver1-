import streamlit as st
import gspread
from oauth2client.service_account import ServiceAccountCredentials
from datetime import datetime
import time
from collections import Counter
from streamlit_sortables import sort_items



# Page config
st.set_page_config(page_title="Project Selection Portal", page_icon="🚀", layout="wide")

# Constants for sheet titles and worksheet names
VERIFICATION_SHEET_TITLE = "HR_AI_Candidate_Project_1"
PROJECTS_SHEET_TITLE = "HR_AI_Candidate_Project_2"
SUBMISSIONS_SHEET_TITLE = "HR_AI_Candidate_Project_3"

VERIFICATION_SHEET_NAME = "Candidate Verification Sheet"
PROJECTS_SHEET_NAME = "Project Configuration Sheet"
SUBMISSIONS_SHEET_NAME = "Candidate Submission Responses"

# --- Google Sheets client setup ---
@st.cache_resource
def get_sheets_client():
    try:
        scope = [
            "https://spreadsheets.google.com/feeds",
            "https://www.googleapis.com/auth/drive"
        ]
        creds = ServiceAccountCredentials.from_json_keyfile_name("credentials.json", scope)
        return gspread.authorize(creds)
    except Exception as e:
        st.error(f"Google Sheets setup error: {str(e)}")
        return None

def get_verification_sheet():
    client = get_sheets_client()
    if not client: return None
    try:
        ss = client.open(VERIFICATION_SHEET_TITLE)
        return ss.worksheet(VERIFICATION_SHEET_NAME)
    except Exception as e:
        st.error(f"Error opening verification sheet: {e}")
        return None

def get_projects_sheet():
    client = get_sheets_client()
    if not client: return None
    try:
        ss = client.open(PROJECTS_SHEET_TITLE)
        return ss.worksheet(PROJECTS_SHEET_NAME)
    except Exception as e:
        st.error(f"Error opening projects sheet: {e}")
        return None

def get_submissions_sheet():
    client = get_sheets_client()
    if not client: return None
    try:
        ss = client.open(SUBMISSIONS_SHEET_TITLE)
        return ss.worksheet(SUBMISSIONS_SHEET_NAME)
    except Exception as e:
        st.error(f"Error opening submissions sheet: {e}")
        return None

@st.cache_data(ttl=300)
def check_eligibility(email):
    sheet = get_verification_sheet()
    if not sheet:
        return False, "Verification sheet unavailable"
    try:
        records = sheet.get_all_records()
        user = next((r for r in records if r.get('Email','').lower().strip() == email), None)
        if not user:
            return False, "Your email is not in the candidate database."
        if user.get('Status', '').strip().lower() != 'selected':
            return False, "You are not selected to proceed."
        return True, "Eligible"
    except Exception as e:
        return False, f"Eligibility check error: {str(e)}"

@st.cache_data(ttl=300)
def check_previous_submission(email):
    sheet = get_submissions_sheet()
    if not sheet:
        return False
    try:
        records = sheet.get_all_records()
        return any(r.get('Email','').lower().strip() == email for r in records)
    except Exception as e:
        st.error(f"Error checking previous submission: {str(e)}")
        return False

@st.cache_data(ttl=60)
def get_current_slots():
    sheet = get_submissions_sheet()
    if not sheet:
        return {}
    try:
        records = sheet.get_all_records()
        counter = Counter()
        for r in records:
            p1 = r.get('Priority_1', '').strip()
            if p1:
                counter[p1] += 1
        return dict(counter)
    except Exception as e:
        st.error(f"Error getting slots: {str(e)}")
        return {}

@st.cache_data(ttl=600)
def get_available_projects():
    sheet = get_projects_sheet()
    if not sheet:
        return []
    try:
        project_rows = sheet.get_all_records()
        slots = get_current_slots()
        projects = []
        for r in project_rows:
            enabled = str(r.get('Enabled', '')).strip().lower()
            if enabled in ['yes', 'true', '1']:
                is_important = str(r.get('Important', '')).strip().lower() == 'yes'

                try:
                    max_slots = int(r.get('Max Slots', 0))
                except:
                    max_slots = 0

                name = r.get('Project Name', '').strip()
                current = slots.get(name, 0)

                projects.append({
                    'name': name,
                    'description': r.get('Description', ''),
                    'tech_stack': r.get('Tech Stack', ''),
                    'duration': r.get('Duration', ''),
                    'difficulty': r.get('Difficulty', ''),
                    'max_slots': max_slots,
                    'current_slots': current,
                    'available_slots': max_slots - current,
                    'is_full': current >= max_slots,
                    'is_important': is_important,
                })
        return projects
    except Exception as e:
        st.error(f"Error loading projects: {str(e)}")
        return []

def get_selectable_projects(projects, exclude=None):
    exclude = exclude or []
    return [p['name'] for p in projects if not p['is_full'] and p['name'] not in exclude]

def submit_preferences(email, p1, p2, p3):
    sheet = get_submissions_sheet()
    if not sheet:
        return False, "Submission sheet unavailable"
    try:
        projects = get_available_projects()
        project_map = {p['name']: p for p in projects}
        if project_map.get(p1, {}).get('is_full', False):
            return False, f"Project '{p1}' is full. Please select another."
        timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        sheet.append_row([email, p1, p2, p3, timestamp])
        get_current_slots.clear()
        get_available_projects.clear()
        return True, "Success"
    except Exception as e:
        return False, f"Submission error: {str(e)}"

def show_project_details(projects):
    st.subheader("📋 Available Projects")
    for project in projects:
        border_color = "#FFB300" if project['is_important'] else "#ddd"
        bg_color = "#fff8e1" if project['is_important'] else "#fafafa"
        
        status_icon = "🔴" if project['is_full'] else "🟢"
        slot_text = f"{project['current_slots']}/{project['max_slots']} slots filled"
        status_text = "FULL" if project['is_full'] else "AVAILABLE"

        with st.expander(f"{status_icon} {project['name']} — {status_text} ({slot_text})"):
            st.markdown(
                f"""
                <div style="
                    border: 2px solid {border_color};
                    background-color:{bg_color};
                    border-radius: 12px;
                    padding: 15px;
                    margin-bottom: 10px;
                ">
                    <p><b>Description:</b> {project['description']}</p>
                    <p><b>Tech Stack:</b> {project['tech_stack']}</p>
                    <p><b>Duration:</b> {project['duration']}</p>
                    <p><b>Difficulty:</b> {project['difficulty']}</p>
                    {"<p style='color:red; font-weight:bold;'>⚠️ Important Project</p>" if project['is_important'] else ""}
                    {("<p style='color:red; font-weight:bold;'>🔴 This project is currently full.</p>" if project['is_full'] else "")}
                </div>
                """,
                unsafe_allow_html=True,
            )

# --- Google OAuth login/logout ---
def oauth_login():
    try:
        from streamlit_google_auth import Authenticate
        
        # Check if user clicked logout
        if st.session_state.get("logout_requested"):
            show_logout_page()
            return False
            
        authenticator = Authenticate(
            secret_credentials_path='google_oauth_client_secret.json',
            cookie_name='oauth-cookie',
            cookie_key='oauth_cookie_secret_key_12345',
            redirect_uri='http://localhost:8501',
        )
        
        # Check authentication status
        authenticator.check_authentification()
        
        if not st.session_state.get("connected"):
            st.markdown("<h1 style='text-align:center; color:#1f2937;'>Welcome To Samran AI</h1>", unsafe_allow_html=True)
            st.markdown("<p style='text-align:center; font-size:18px;'>Please sign in with your Google account to continue.</p>", unsafe_allow_html=True)
            authenticator.login()
            st.stop()
        
        if st.session_state.get("connected"):
            with st.sidebar:
                if st.button("🚪 Log Out", use_container_width=True):
                    # Set logout flag instead of immediate logout
                    st.session_state["logout_requested"] = True
                    st.rerun()
        
        return True
        
    except ImportError:
        st.error("Please install streamlit-google-auth:\n\n`pip install streamlit-google-auth`")
        st.stop()
    except Exception as e:
        st.error(f"Authentication error: {str(e)}")
        st.stop()

def show_logout_page():
    """Show logout confirmation and perform cleanup"""
    st.markdown("<h1 style='text-align:center; color:#1f2937;'>Logging Out...</h1>", unsafe_allow_html=True)
    
    col1, col2, col3 = st.columns([1, 2, 1])
    with col2:
        st.info("🔄 Clearing your session...")
        
        # Perform logout cleanup
        try:
            from streamlit_google_auth import Authenticate
            authenticator = Authenticate(
                secret_credentials_path='google_oauth_client_secret.json',
                cookie_name='oauth-cookie',
                cookie_key='oauth_cookie_secret_key_12345',
                redirect_uri='http://localhost:8501',
            )
            authenticator.logout()
        except:
            pass
        
        # Clear all session state
        keys_to_clear = list(st.session_state.keys())
        for key in keys_to_clear:
            if key != "logout_requested":  # Keep this for now
                try:
                    del st.session_state[key]
                except:
                    pass
        
        # Clear query parameters
        st.query_params.clear()
        
        st.success("✅ Successfully logged out!")
        st.markdown("---")
        
        if st.button("🏠 Return to Login", use_container_width=True, type="primary"):
            # Final cleanup
            if "logout_requested" in st.session_state:
                del st.session_state["logout_requested"]
            st.rerun()
        
        st.markdown("""
        <p style='text-align:center; color:#666; margin-top:20px;'>
        If you're still seeing your profile, please refresh the page manually.
        </p>
        """, unsafe_allow_html=True)

#Gettin name from sheets
def get_candidate_name(email):
    sheet = get_verification_sheet()
    if not sheet:
        return None
    try:
        records = sheet.get_all_records()
        user = next((r for r in records if r.get('Email','').lower().strip() == email), None)
        if user:
            return user.get('Name', None)
        return None
    except Exception as e:
        st.error(f"Error fetching candidate name: {str(e)}")
        return None



# --- Main app ---
def main():
    # OAuth login (assumes this sets st.session_state['user_info'])
    if not oauth_login():
        return
    
    # Check if user_info exists in session state
    if 'user_info' not in st.session_state:
        st.error("❌ Authentication failed. Please refresh the page and try again.")
        return
    
    # Check if email exists in user_info
    user_info = st.session_state.get('user_info', {})
    if not user_info or 'email' not in user_info:
        st.error("❌ User information not found. Please refresh the page and try again.")
        return
    
    user_email = user_info['email'].lower().strip()
    candidate_name = get_candidate_name(user_email) or "Candidate"
    
    # Eligibility check
    eligible, msg = check_eligibility(user_email)
    if not eligible:
        st.error(f"❌ {msg}")
        return
    
    st.title(f"🚀 Welcome to the Project Preference Portal, {candidate_name}!")
    st.write("Please select your preferred projects from the list below.")
    
    if st.session_state.get('has_submitted', False) or check_previous_submission(user_email):
        st.warning("⚠️ You have already submitted your preferences. Thank you!")
        st.balloons()
        return
    
    projects = get_available_projects()
    if not projects:
        st.error("❌ No available projects right now.")
        return
    
    max_select = 3
    
    # Set up state on first run
    if 'selected_projects' not in st.session_state:
        st.session_state.selected_projects = set()
    
    def update_selection(proj_name):
        checked = st.session_state.get(f"chk_{proj_name}", False)
        if checked:
            st.session_state.selected_projects.add(proj_name)
        else:
            st.session_state.selected_projects.discard(proj_name)
        # No rerun needed, will update reactively
    
    st.subheader("📋 Available Projects")
    selection_count = len(st.session_state.selected_projects)
    
    for project in projects:
        is_selected = project['name'] in st.session_state.selected_projects
        # Disable if already 3 selected and not this project, or project is full
        disable_checkbox = (selection_count >= max_select and not is_selected) or project['is_full']
        
        col_cb, col_hd = st.columns([1, 12])
        with col_cb:
            st.checkbox(
                "", key=f"chk_{project['name']}",
                value=is_selected, disabled=disable_checkbox,
                on_change=update_selection, args=(project['name'],)
            )
        
        with col_hd:
            stat_icon = "🔴" if project['is_full'] else "🟢"
            stat = "FULL" if project['is_full'] else "AVAILABLE"
            filled = f"{project['current_slots']}/{project['max_slots']} slots"
            st.markdown(f"**{stat_icon} {project['name']} — {stat} ({filled})**")
            with st.expander("Show details"):
                st.markdown(
                    f"""
                    <b>Description:</b> {project['description']}  
                    <b>Tech Stack:</b> {project['tech_stack']}  
                    <b>Duration:</b> {project['duration']}  
                    <b>Difficulty:</b> {project['difficulty']}  
                    {"<p style='color:red; font-weight:bold;'>⚠️ Important Project</p>" if project['is_important'] else ""}
                    {("<p style='color:red; font-weight:bold;'>🔴 This project is currently full.</p>" if project['is_full'] else "")}
                    """,
                    unsafe_allow_html=True,
                )
    
    # Handle selection limits and messaging
    if selection_count == max_select:
        st.success(f"✅ You have selected the maximum {max_select} projects. Remove one to select a different project.")
    elif selection_count > max_select:
        st.error(f"❌ You have selected too many projects. Please remove {selection_count - max_select} project(s).")
    
    # Convert to list for processing
    selected_list = list(st.session_state.selected_projects)
    
    # Show ranking interface based on selection count
    if selection_count == 1:
        # Only 1 project selected - no ranking needed
        st.info("📝 You have selected 1 project. No priority ranking needed.")
        ranked_projects = selected_list
        can_submit = True
    
    elif selection_count == 2:
        # 2 projects selected - show ranking for both
        st.markdown("---")
        st.markdown("### 🔄 Drag to rank your 2 selected projects:")
        st.markdown("*Arrange from highest priority (top) to lowest priority (bottom)*")
    
        ranked_projects = sort_items(
            items=selected_list, 
            key="project_ranking_2items"
        )
    
        can_submit = len(ranked_projects) == 2
    
    elif selection_count == 3:
        # 3 projects selected - show ranking for all three
        st.markdown("---")
        st.markdown("### 🔄 Drag to rank your 3 selected projects:")
        st.markdown("*Arrange from highest priority (top) to lowest priority (bottom)*")
    
        ranked_projects = sort_items(
            items=selected_list, 
            key="project_ranking_3items"
        )
    
        can_submit = len(ranked_projects) == 3
    
    else:
        # 0 projects or more than 3 projects selected
        if selection_count == 0:
            st.info("👆 Please select at least 1 project to continue.")
    
        ranked_projects = []
        can_submit = False
    
    # Show current ranking if applicable
    if selection_count >= 2 and ranked_projects:
        st.markdown("#### Current Priority Order:")
        for i, project in enumerate(ranked_projects, 1):
            st.write(f"**Priority {i}:** {project}")
    
    # Submit button
    if can_submit and selection_count > 0:
        if st.button("Submit Preferences", disabled=False, type="primary"):
            # Refresh projects for live validation
            fresh_projects = get_available_projects()
            project_map = {p['name']: p for p in fresh_projects}
        
            # Check if any ranked project has become full meanwhile
            validation_failed = False
            for i, proj_name in enumerate(ranked_projects, 1):
                if project_map.get(proj_name, {}).get('is_full', False):
                    st.error(f"❌ Priority {i} project '{proj_name}' is now full. Please select another project.")
                    validation_failed = True
        
            if not validation_failed:
                # Pad with empty strings for missing selections
                p1 = ranked_projects[0] if len(ranked_projects) > 0 else ""
                p2 = ranked_projects[1] if len(ranked_projects) > 1 else ""
                p3 = ranked_projects[2] if len(ranked_projects) > 2 else ""
            
                success, msg = submit_preferences(user_email, p1, p2, p3)
            
                if success:
                    st.session_state['has_submitted'] = True
                    st.success("🎉 Preferences submitted successfully!")
                    st.balloons()
                
                    # Clear selected projects and related session state keys
                    st.session_state.selected_projects.clear()
                    for key in list(st.session_state.keys()):
                        if key.startswith("chk_") or key.startswith("project_ranking"):
                            del st.session_state[key]
                
                    # Clear authentication state to log out
                    for k in ['connected', 'user_info', 'oauth_token', 'access_token']:
                        st.session_state.pop(k, None)
                    st.query_params.clear()
                    get_current_slots.clear()
                    get_available_projects.clear()
                    st.rerun()
                else:
                    st.error(f"❌ {msg}")
    else:
        # Show disabled submit button with helpful message
        button_text = "Submit Preferences"
        help_text = ""
    
        if selection_count == 0:
            help_text = "Select at least 1 project"
        elif selection_count > max_select:
            help_text = f"Remove {selection_count - max_select} project(s)"
        elif selection_count >= 2 and len(ranked_projects) != selection_count:
            help_text = "Complete the priority ranking"
    
        st.button(button_text, disabled=True, help=help_text)



# Adjust caching TTLs on these functions for fresher data:

@st.cache_data(ttl=10)
def get_current_slots():
    sheet = get_submissions_sheet()
    if not sheet:
        return {}
    try:
        records = sheet.get_all_records()
        counter = Counter()
        for r in records:
            for k in ['Priority_1', 'Priority_2', 'Priority_3']:
                proj_name = r.get(k, '').strip()
                if proj_name:
                    counter[proj_name] += 1
        return dict(counter)
    except Exception as e:
        st.error(f"Error getting slots: {str(e)}")
        return {}

@st.cache_data(ttl=10)
def get_available_projects():
    sheet = get_projects_sheet()
    if not sheet:
        return []
    try:
        project_rows = sheet.get_all_records()
        slots = get_current_slots()
        projects = []
        for r in project_rows:
            enabled = str(r.get('Enabled', '')).strip().lower()
            if enabled in ['yes', 'true', '1']:
                is_important = str(r.get('Important', '')).strip().lower() == 'yes'

                try:
                    max_slots = int(r.get('Max Slots', 0))
                except:
                    max_slots = 0

                name = r.get('Project Name', '').strip()
                current = slots.get(name, 0)

                projects.append({
                    'name': name,
                    'description': r.get('Description', ''),
                    'tech_stack': r.get('Tech Stack', ''),
                    'duration': r.get('Duration', ''),
                    'difficulty': r.get('Difficulty', ''),
                    'max_slots': max_slots,
                    'current_slots': current,
                    'available_slots': max_slots - current,
                    'is_full': current >= max_slots,
                    'is_important': is_important,
                })
        return projects
    except Exception as e:
        st.error(f"Error loading projects: {str(e)}")
        return []



if __name__ == "__main__":
    main()
