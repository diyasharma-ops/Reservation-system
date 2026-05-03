import streamlit as st
import time
import random
import math

# ================= Configuration & Setup =================
st.set_page_config(page_title="FairQueue Architecture", page_icon="🚆", layout="wide")

# Custom CSS for better UI (similar to the React dark theme)
st.markdown("""
<style>
    .stProgress > div > div > div > div {
        background-color: #10b981;
    }
    .metric-card {
        background-color: #1e293b;
        border: 1px solid #334155;
        border-radius: 10px;
        padding: 20px;
        text-align: center;
    }
    .metric-title {
        font-size: 1.1rem;
        color: #94a3b8;
        margin-bottom: 10px;
    }
    .metric-value {
        font-size: 2rem;
        font-weight: bold;
        color: #f8fafc;
        font-family: monospace;
    }
</style>
""", unsafe_allow_html=True)

# ================= Mock Databases =================
MOCK_IDENTITY_DB = {
    '123456789012': {'name': 'Aarav Sharma', 'age': 32, 'gender': 'Male'},
    '987654321098': {'name': 'Priya Patel', 'age': 28, 'gender': 'Female'},
    '111122223333': {'name': 'Rohan Gupta', 'age': 45, 'gender': 'Male'},
    '555566667777': {'name': 'Ananya Desai', 'age': 24, 'gender': 'Female'}
}

TRAINS = [
    {'id': '1', 'name': 'Vande Bharat Express', 'number': '22436', 'route': 'New Delhi (NDLS) → Varanasi (BSB)', 'time': '06:00 AM', 'capacity': 1128},
    {'id': '2', 'name': 'Mumbai Rajdhani', 'number': '12952', 'route': 'New Delhi (NDLS) → Mumbai (MMCT)', 'time': '04:25 PM', 'capacity': 850},
    {'id': '3', 'name': 'Shatabdi Express', 'number': '12002', 'route': 'New Delhi (NDLS) → Bhopal (RKMP)', 'time': '06:00 AM', 'capacity': 900},
    {'id': '4', 'name': 'Duronto Express', 'number': '12273', 'route': 'Howrah (HWH) → New Delhi (NDLS)', 'time': '08:35 AM', 'capacity': 1050}
]

# ================= Session State Initialization =================
if 'auth' not in st.session_state:
    st.session_state.auth = {'is_authenticated': False, 'type': None, 'id': '', 'details': None}
if 'view' not in st.session_state:
    st.session_state.view = 'login' # login, train_select, passenger, dashboard
if 'selected_train' not in st.session_state:
    st.session_state.selected_train = None
if 'passenger' not in st.session_state:
    st.session_state.passenger = {'name': '', 'age': 18, 'gender': 'Male', 'preference': 'No Preference'}
if 'aadhaar_verified' not in st.session_state:
    st.session_state.aadhaar_verified = False

# Simulation States
if 'sim_config' not in st.session_state:
    st.session_state.sim_config = {'total_traffic': 50000, 'batch_size': 200, 'speed_sec': 0.8}
if 'sim_status' not in st.session_state:
    st.session_state.sim_status = 'idle' # idle, completed
if 'metrics' not in st.session_state:
    st.session_state.metrics = {'incoming': 0, 'in_redis': 0, 'processing': 0, 'booked': 0, 'rejected': 0, 'total_pulled': 0}
if 'user_state' not in st.session_state:
    st.session_state.user_state = {'status': 'idle', 'queue_pos': 0, 'initial_pos': 0, 'seat_number': None}

# ================= Helper Functions =================
def logout():
    for key in list(st.session_state.keys()):
        del st.session_state[key]
    st.rerun()

def reset_simulation():
    st.session_state.sim_status = 'idle'
    st.session_state.metrics = {'incoming': 0, 'in_redis': 0, 'processing': 0, 'booked': 0, 'rejected': 0, 'total_pulled': 0}
    st.session_state.user_state = {'status': 'idle', 'queue_pos': 0, 'initial_pos': 0, 'seat_number': None}
    st.rerun()

# ================= Views =================

def view_login():
    st.title("🛡️ FairQueue Portal")
    st.markdown("Select your preferred login method")
    
    tab1, tab2 = st.tabs(["Aadhaar Login", "Phone Login"])
    
    with tab1:
        st.info("Demo Aadhaar IDs: 123456789012 or 987654321098")
        aadhaar_id = st.text_input("Aadhaar Number", max_chars=12, placeholder="12-digit Aadhaar No.")
        aadhaar_otp = st.text_input("Aadhaar OTP", type="password", max_chars=6, placeholder="6-digit OTP (Any)")
        
        if st.button("Verify & Login (Aadhaar)", use_container_width=True, type="primary"):
            if len(aadhaar_id) != 12:
                st.error("Please enter a valid 12-digit Aadhaar number.")
            elif aadhaar_id in MOCK_IDENTITY_DB:
                identity = MOCK_IDENTITY_DB[aadhaar_id]
                st.session_state.auth = {'is_authenticated': True, 'type': 'aadhaar', 'id': aadhaar_id, 'details': identity}
                st.session_state.aadhaar_verified = True
                st.session_state.passenger.update(identity)
                st.session_state.view = 'train_select'
                st.rerun()
            else:
                st.error("Identity not found in UIDAI DB.")

    with tab2:
        phone_no = st.text_input("Phone Number", placeholder="+91 9876543210")
        phone_otp = st.text_input("Phone OTP", type="password", max_chars=6, placeholder="6-digit OTP (Any)")
        
        if st.button("Verify & Login (Phone)", use_container_width=True, type="primary"):
            if len(phone_no) < 10:
                st.error("Please enter a valid phone number.")
            else:
                st.session_state.auth = {'is_authenticated': True, 'type': 'phone', 'id': phone_no, 'details': None}
                st.session_state.view = 'train_select'
                st.rerun()

def view_train_select():
    col1, col2 = st.columns([3, 1])
    col1.title("🚆 Train Search & Booking")
    col2.button("Logout", on_click=logout, use_container_width=True)
    st.markdown("Select a route to proceed to the reservation gateway.")
    
    for train in TRAINS:
        with st.container(border=True):
            cols = st.columns([3, 2, 2, 2])
            cols[0].markdown(f"**{train['name']}** <br> `{train['number']}`", unsafe_allow_html=True)
            cols[1].markdown(f"📍 {train['route']}")
            cols[2].markdown(f"🕒 {train['time']} <br> 👥 {train['capacity']} Seats", unsafe_allow_html=True)
            if cols[3].button("Proceed", key=f"train_{train['id']}", use_container_width=True):
                st.session_state.selected_train = train
                st.session_state.view = 'passenger'
                st.rerun()

def view_passenger_details():
    train = st.session_state.selected_train
    
    if st.button("← Back to Trains"):
        st.session_state.view = 'train_select'
        st.rerun()
        
    st.title("👤 Passenger Details")
    st.markdown(f"Booking for **{train['name']}** ({train['number']})")
    
    # Aadhaar Fast-Track (For Phone Logins)
    if not st.session_state.aadhaar_verified:
        with st.expander("⚡ Aadhaar Fast-Track Auto-Fill", expanded=True):
            st.info("Try mock IDs: 123456789012 or 987654321098")
            ft_id = st.text_input("Enter 12-digit ID for auto-fill", max_chars=12)
            if st.button("Verify Identity"):
                if ft_id in MOCK_IDENTITY_DB:
                    identity = MOCK_IDENTITY_DB[ft_id]
                    st.session_state.aadhaar_verified = True
                    st.session_state.passenger.update(identity)
                    st.success("Identity verified! Details auto-filled.")
                    st.rerun()
                else:
                    st.error("Identity not found.")
    else:
        st.success("✅ Identity verified via Aadhaar Fast-Track.")
        
    # Manual Form
    with st.form("passenger_form"):
        name = st.text_input("Full Name", value=st.session_state.passenger['name'], disabled=st.session_state.aadhaar_verified)
        col1, col2 = st.columns(2)
        age = col1.number_input("Age", min_value=1, max_value=120, value=int(st.session_state.passenger.get('age', 18)), disabled=st.session_state.aadhaar_verified)
        gender = col2.selectbox("Gender", ["Male", "Female", "Transgender"], 
                                index=["Male", "Female", "Transgender"].index(st.session_state.passenger.get('gender', 'Male')), 
                                disabled=st.session_state.aadhaar_verified)
        pref = st.selectbox("Berth Preference", ["No Preference", "Lower", "Middle", "Upper", "Side Lower", "Side Upper"])
        
        submit = st.form_submit_button("Proceed to Reservation Gateway ➡️", type="primary", use_container_width=True)
        if submit:
            if not st.session_state.aadhaar_verified:
                st.session_state.passenger.update({'name': name, 'age': age, 'gender': gender})
            st.session_state.passenger['preference'] = pref
            st.session_state.view = 'dashboard'
            st.rerun()

def run_simulation(ph_metrics, ph_user, ph_progress):
    # Setup initial simulation state
    train = st.session_state.selected_train
    cfg = st.session_state.sim_config
    total_capacity = train['capacity']
    
    metrics = {
        'incoming': cfg['total_traffic'], 'in_redis': 0, 
        'processing': 0, 'booked': 0, 'rejected': 0, 'total_pulled': 0
    }
    
    user_pos = random.randint(200, 800)
    user_state = {
        'status': 'queued', 'queue_pos': user_pos, 
        'initial_pos': user_pos, 'seat_number': None
    }
    
    st.session_state.sim_status = 'running'
    
    # Render loop
    while True:
        is_complete = False
        
        # Phase 1: Web Traffic -> Redis
        if metrics['incoming'] > 0:
            absorb = min(metrics['incoming'], max(100, math.ceil(cfg['total_traffic'] / 4)))
            metrics['incoming'] -= absorb
            metrics['in_redis'] += absorb
            
        # Phase 2: Redis -> Processing Batch
        elif metrics['processing'] == 0 and metrics['in_redis'] > 0:
            batch = min(metrics['in_redis'], cfg['batch_size'])
            metrics['in_redis'] -= batch
            metrics['processing'] = batch
            metrics['total_pulled'] += batch
            
            if user_state['status'] == 'queued':
                new_pos = user_state['initial_pos'] - metrics['total_pulled']
                user_state['queue_pos'] = max(1, new_pos)
                if metrics['total_pulled'] >= user_state['initial_pos']:
                    user_state['status'] = 'processing'
                    
        # Phase 3: Processing -> Database (Postgres)
        elif metrics['processing'] > 0:
            batch = metrics['processing']
            metrics['processing'] = 0
            
            seats_left = total_capacity - metrics['booked']
            if seats_left > 0:
                new_booked = min(batch, seats_left, max(1, int(batch * 0.35)))
                new_rejected = batch - new_booked
            else:
                new_booked = 0
                new_rejected = batch
                
            metrics['booked'] += new_booked
            metrics['rejected'] += new_rejected
            
            if user_state['status'] == 'processing':
                if seats_left > 0:
                    user_state['status'] = 'confirmed'
                    user_state['seat_number'] = f"S{random.randint(1,10)}-{random.randint(1,70)}"
                else:
                    user_state['status'] = 'rejected'
                    
        else:
            is_complete = True

        # === UPDATE UI PLACEHOLDERS ===
        
        # 1. Update Pipeline Metrics
        with ph_metrics.container():
            cols = st.columns(4)
            cols[0].markdown(f"<div class='metric-card'><div class='metric-title'>1. Incoming Traffic</div><div class='metric-value' style='color:#818cf8;'>{metrics['incoming']:,}</div></div>", unsafe_allow_html=True)
            cols[1].markdown(f"<div class='metric-card'><div class='metric-title'>2. FairQueue (Redis)</div><div class='metric-value' style='color:#60a5fa;'>{metrics['in_redis']:,}</div></div>", unsafe_allow_html=True)
            cols[2].markdown(f"<div class='metric-card'><div class='metric-title'>3. FairSeat Engine</div><div class='metric-value' style='color:#c084fc;'>{metrics['processing']:,}</div></div>", unsafe_allow_html=True)
            
            db_html = f"""<div class='metric-card'><div class='metric-title'>4. PostgreSQL DB</div>
                          <div style='display:flex; justify-content:space-around; margin-top:10px;'>
                            <div><small style='color:#4ade80;'>✅ Booked</small><br><span class='metric-value' style='font-size:1.5rem;'>{metrics['booked']:,}</span></div>
                            <div><small style='color:#f87171;'>❌ Rejected</small><br><span class='metric-value' style='font-size:1.5rem;'>{metrics['rejected']:,}</span></div>
                          </div></div>"""
            cols[3].markdown(db_html, unsafe_allow_html=True)

        # 2. Update Progress Bar
        pct = min(100, int((metrics['booked'] / total_capacity) * 100))
        ph_progress.progress(pct, text=f"Train Occupancy: {pct}% ({metrics['booked']} / {total_capacity})")

        # 3. Update User Journey
        with ph_user.container():
            if user_state['status'] == 'queued':
                st.info(f"⏳ **Waiting in Virtual Queue...** Your Queue Number: **{user_state['queue_pos']}**")
            elif user_state['status'] == 'processing':
                st.warning("🔄 **FairSeat Engine Running...** Calculating probabilistic allocation!")
            elif user_state['status'] == 'confirmed':
                st.success(f"🎉 **Ticket Confirmed!** Seat Number: **{user_state['seat_number']}**")
            elif user_state['status'] == 'rejected':
                st.error("❌ **Waitlisted** - Train sold out before your turn.")
        
        # End loop condition
        if is_complete:
            break
            
        time.sleep(cfg['speed_sec'])
    
    # Save final states to session state so UI doesn't reset when loop ends
    st.session_state.metrics = metrics
    st.session_state.user_state = user_state
    st.session_state.sim_status = 'completed'
    st.rerun()


def view_dashboard():
    train = st.session_state.selected_train
    pass_name = st.session_state.passenger['name'] or 'User'
    
    col1, col2 = st.columns([3, 1])
    with col1:
        st.title(f"🚆 {train['name']} ({train['number']})")
        st.markdown(f"**Route:** {train['route']} | **Departure:** {train['time']}")
    with col2:
        if st.button("← Edit Passenger Details"):
            st.session_state.view = 'passenger'
            st.rerun()
            
    st.divider()

    # Controls
    cfg_col1, cfg_col2, cfg_col3 = st.columns(3)
    st.session_state.sim_config['total_traffic'] = cfg_col1.number_input("Traffic Surge (Users)", value=st.session_state.sim_config['total_traffic'], step=1000, disabled=st.session_state.sim_status != 'idle')
    st.session_state.sim_config['batch_size'] = cfg_col2.number_input("FairSeat Batch Size", value=st.session_state.sim_config['batch_size'], step=50, disabled=st.session_state.sim_status != 'idle')
    cfg_col3.text_input("Available Seats (DB)", value=train['capacity'], disabled=True)

    # Action Buttons
    action_col1, action_col2 = st.columns([1, 3])
    with action_col1:
        if st.session_state.sim_status == 'idle':
            if st.button("🎫 Book Ticket (Simulate Load)", type="primary", use_container_width=True):
                # We need empty placeholders to update dynamically during the loop
                pass 
        elif st.session_state.sim_status == 'completed':
            st.button("🔄 Reset Simulation", on_click=reset_simulation, use_container_width=True)
            
    # Placeholders for dynamic rendering
    ph_progress = st.empty()
    st.markdown("### System Architecture Pipeline")
    ph_metrics = st.empty()
    st.markdown("### Your Personal Journey")
    ph_user = st.empty()

    # If completed, render the final state into placeholders immediately
    if st.session_state.sim_status == 'completed':
        m = st.session_state.metrics
        u = st.session_state.user_state
        pct = min(100, int((m['booked'] / train['capacity']) * 100))
        ph_progress.progress(pct, text=f"Train Occupancy: {pct}% ({m['booked']} / {train['capacity']})")
        
        with ph_metrics.container():
            cols = st.columns(4)
            cols[0].markdown(f"<div class='metric-card'><div class='metric-title'>1. Incoming Traffic</div><div class='metric-value' style='color:#818cf8;'>{m['incoming']:,}</div></div>", unsafe_allow_html=True)
            cols[1].markdown(f"<div class='metric-card'><div class='metric-title'>2. FairQueue (Redis)</div><div class='metric-value' style='color:#60a5fa;'>{m['in_redis']:,}</div></div>", unsafe_allow_html=True)
            cols[2].markdown(f"<div class='metric-card'><div class='metric-title'>3. FairSeat Engine</div><div class='metric-value' style='color:#c084fc;'>{m['processing']:,}</div></div>", unsafe_allow_html=True)
            db_html = f"""<div class='metric-card'><div class='metric-title'>4. PostgreSQL DB</div>
                          <div style='display:flex; justify-content:space-around; margin-top:10px;'>
                            <div><small style='color:#4ade80;'>✅ Booked</small><br><span class='metric-value' style='font-size:1.5rem;'>{m['booked']:,}</span></div>
                            <div><small style='color:#f87171;'>❌ Rejected</small><br><span class='metric-value' style='font-size:1.5rem;'>{m['rejected']:,}</span></div>
                          </div></div>"""
            cols[3].markdown(db_html, unsafe_allow_html=True)
            
        with ph_user.container():
            if u['status'] == 'confirmed':
                st.success(f"🎉 **Ticket Confirmed!** Seat Number: **{u['seat_number']}**")
                
                # Ticket Download logic
                ticket_text = f"""=========================================
         FAIRQUEUE E-TICKET
=========================================
Train:       {train['name']} ({train['number']})
Route:       {train['route']}
Departure:   {train['time']}

Passenger:   {pass_name}
Age/Gender:  {st.session_state.passenger['age']} / {st.session_state.passenger['gender']}
Seat No:     {u['seat_number']}
Status:      CONFIRMED
=========================================
Thank you for using FairQueue Reservation System!
"""
                st.download_button(
                    label="📥 Download E-Ticket",
                    data=ticket_text,
                    file_name=f"Ticket_{train['number']}_{pass_name.replace(' ', '_')}.txt",
                    mime="text/plain",
                    type="primary"
                )
            elif u['status'] == 'rejected':
                st.error("❌ **Waitlisted** - Train sold out before your turn.")

    # Trigger simulation (Put this at the end so placeholders exist)
    if st.session_state.sim_status == 'idle' and '🎫 Book Ticket (Simulate Load)' in st.session_state:
        # Streamlit quirk: button truthiness. 
        # Using a tiny trick here to avoid nested reruns.
        pass

    # A better way to trigger without losing placeholder layout:
    # We check if the button was clicked via a session state variable if needed, 
    # but the simplest way in Streamlit is to just run it when the button returns True.
    # To fix scoping, we re-declare the button here if idle:
    
    with action_col1:
         if st.session_state.sim_status == 'idle':
             if st.button("🎫 Book Ticket (Simulate Load)", type="primary", use_container_width=True, key="start_btn"):
                 run_simulation(ph_metrics, ph_user, ph_progress)

# ================= Router =================
if not st.session_state.auth['is_authenticated']:
    view_login()
elif st.session_state.view == 'train_select':
    view_train_select()
elif st.session_state.view == 'passenger':
    view_passenger_details()
elif st.session_state.view == 'dashboard':
    view_dashboard()
