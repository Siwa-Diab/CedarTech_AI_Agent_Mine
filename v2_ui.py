import os
import streamlit as st
import requests
from enterprise import login,verify,session_token,headers,SERVICE_ROUTES
from database import get_connection
from contextlib import closing

def authenticate_ui():
    if os.getenv('CEDARTECH_SECURE_MODE')!='1': return None
    token=st.session_state.get('v2_token',''); identity=verify(token)
    if not identity:
        st.markdown("""<div class="main-header"><h1>CedarTech AI</h1><p>Secure access to intelligent customer support and enterprise operations.</p></div>""", unsafe_allow_html=True)
        st.subheader("Sign in to your workspace")
        with st.form('login_v2'):
            username=st.text_input('Username'); password=st.text_input('Password',type='password')
            if st.form_submit_button('Sign in'):
                token=login(username,password)
                if token: st.session_state.clear(); st.session_state['v2_token']=token; st.rerun()
                st.error('Invalid credentials')
        st.stop()
    session_token.set(token)
    if st.sidebar.button('Sign out'):
        st.session_state.clear(); session_token.set(''); st.rerun()
    return identity

def render_business():
    st.markdown("""<div class="main-header"><h1>Enterprise Readiness</h1><p>Service integration, resilience, business impact and staff activity.</p></div>""", unsafe_allow_html=True)
    with closing(get_connection()) as c:
        counts={t:c.execute(f'SELECT COUNT(*) FROM {t}').fetchone()[0] for t in ['products','customers','orders','promotions']}
    for col,(name,n) in zip(st.columns(4),counts.items()): col.metric(name.title(),n)
    st.caption('Synthetic business data; original demonstration records retained.')
    st.subheader('Enterprise service contracts'); st.table([{'System':k,'Local API':v} for k,v in SERVICE_ROUTES.items()])
    st.subheader('Incident status')
    try:
        r=requests.get(os.getenv('API_BASE_URL','http://127.0.0.1:8000')+'/incidents',headers=headers(),timeout=5); r.raise_for_status(); st.json(r.json())
    except requests.RequestException: st.warning('Incident service unavailable or access denied.')
    st.caption('Circuit breaker: three consecutive 503 responses; 15-second cooldown before a new request probes recovery. In-memory, single-process state.')
    st.subheader('Hypothetical business impact')
    n=st.number_input('Daily requests',0,100000,500); rate=st.slider('Assumed automatic resolution (%)',0,100,65); minutes=st.number_input('Manual minutes per request',0,60,4)
    st.metric('Potential staff hours saved per day',round(n*rate/100*minutes/60,2)); st.caption('Scenario estimate, not measured savings; excludes review and operating costs.')

    st.subheader('Staff activity audit')
    with closing(get_connection()) as c:
        exists=c.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='staff_audit'").fetchone()
        rows=c.execute('SELECT timestamp,actor,role,customer_id,method,path,status_code FROM staff_audit ORDER BY id DESC LIMIT 200').fetchall() if exists else []
    if rows:
        st.dataframe([dict(row) for row in rows],hide_index=True,use_container_width=True)
        st.caption('Status 0 records the attempted action; other codes record its outcome.')
    else:
        st.info('No staff customer-specific API actions recorded yet.')
