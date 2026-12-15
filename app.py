"""Streamlit entry point and visual shell for the productivity assistant."""

import streamlit as st


st.set_page_config(
    page_title="AI Productivity Assistant",
    page_icon="✳",
    layout="wide",
    initial_sidebar_state="collapsed",
)

st.html(
    """
    <style>
      :root { color-scheme: light; }
      .stApp { background: #f7f6f2; color: #263b35; }
      .block-container { max-width: 1320px; padding-top: 2.1rem; padding-bottom: 4rem; }
      header[data-testid="stHeader"] { background: transparent; }
      .assistant-shell { font-family: Arial, Helvetica, sans-serif; color: #263b35; }
      .assistant-topbar { display: flex; align-items: center; justify-content: space-between; padding: 0 0 2.8rem; }
      .assistant-brand { display: flex; align-items: center; gap: .65rem; font-size: 1.18rem; font-weight: 750; letter-spacing: -.04em; }
      .assistant-mark { display: grid; place-items: center; width: 34px; height: 34px; border-radius: 11px; background: #dcebb7; color: #254b38; font-size: 1.35rem; }
      .assistant-topright { display: flex; align-items: center; gap: 1rem; color: #6d7c73; font-size: .83rem; }
      .assistant-avatar { width: 34px; height: 34px; border-radius: 50%; background: #d8dfd4; color: #405248; display: grid; place-items: center; font-weight: 700; }
      .assistant-kicker { color: #718176; text-transform: uppercase; letter-spacing: .17em; font-size: .7rem; font-weight: 750; margin-bottom: .75rem; }
      .assistant-hero h1 { font-size: clamp(2.5rem, 5vw, 4.6rem); line-height: 1.02; letter-spacing: -.068em; max-width: 790px; margin: 0; font-weight: 720; }
      .assistant-hero h1 span { color: #7b9b67; }
      .assistant-hero p { color: #718077; font-size: 1.03rem; line-height: 1.55; max-width: 570px; margin: 1.25rem 0 2rem; }
      .assistant-section-label { font-size: .71rem; font-weight: 750; color: #849187; text-transform: uppercase; letter-spacing: .13em; margin-bottom: .8rem; }
      .assistant-card { background: #fff; border: 1px solid #e8ebe2; border-radius: 23px; box-shadow: 0 14px 40px rgba(43, 67, 48, .04); }
      .assistant-chat { min-height: 420px; padding: 1.6rem; display: flex; flex-direction: column; }
      .assistant-chat-head { display: flex; align-items: center; gap: .8rem; padding-bottom: 1.2rem; border-bottom: 1px solid #eef0eb; }
      .assistant-agent-icon { width: 42px; height: 42px; border-radius: 14px; display: grid; place-items: center; background: #e6efd7; color: #46624b; font-size: 1.35rem; }
      .assistant-chat-head strong { display: block; font-size: .92rem; }
      .assistant-chat-head small { color: #819087; font-size: .76rem; }
      .assistant-online { width: 7px; height: 7px; border-radius: 50%; background: #8baa70; display: inline-block; margin-right: .3rem; }
      .assistant-message { max-width: 590px; background: #f4f7ef; border-radius: 18px 18px 18px 5px; padding: 1.1rem 1.25rem; color: #425449; line-height: 1.55; margin: 2.5rem 0 1.1rem; font-size: .94rem; }
      .assistant-suggestions { display: flex; flex-wrap: wrap; gap: .55rem; }
      .assistant-suggestion { border: 1px solid #e4e9df; border-radius: 99px; color: #63746a; padding: .55rem .85rem; font-size: .78rem; }
      .assistant-chat-spacer { flex: 1; min-height: 3rem; }
      .assistant-composer { display: flex; align-items: center; justify-content: space-between; border: 1px solid #e5e9e2; border-radius: 15px; padding: .9rem 1rem; color: #9ca79e; font-size: .86rem; }
      .assistant-composer-icon { display: grid; place-items: center; background: #d8e8b6; color: #39533c; width: 29px; height: 29px; border-radius: 9px; font-size: 1rem; }
      .assistant-composer-note { color: #97a398; font-size: .72rem; margin-top: .65rem; }
      .assistant-side { padding: 1.5rem; min-height: 420px; }
      .assistant-side-head { display: flex; align-items: center; justify-content: space-between; margin-bottom: 1.6rem; }
      .assistant-side-head strong { font-size: 1.05rem; letter-spacing: -.03em; }
      .assistant-preview-tag { background: #f0f3ed; color: #809083; border-radius: 99px; padding: .35rem .65rem; font-size: .68rem; font-weight: 700; }
      .assistant-date { color: #8d9b90; font-size: .73rem; text-transform: uppercase; letter-spacing: .12em; margin-bottom: .6rem; }
      .assistant-task { border: 1px solid #e8ebe4; border-radius: 16px; padding: 1rem; margin-top: .8rem; }
      .assistant-task-top { display: flex; gap: .75rem; align-items: flex-start; }
      .assistant-check { width: 21px; height: 21px; border: 1.5px solid #b6c6ad; border-radius: 7px; flex: none; margin-top: .1rem; }
      .assistant-task strong { display: block; font-size: .84rem; line-height: 1.4; }
      .assistant-task small { color: #91a095; font-size: .73rem; }
      .assistant-progress { height: 5px; background: #edf1e8; border-radius: 20px; margin-top: 1rem; overflow: hidden; }
      .assistant-progress span { display: block; height: 100%; width: 40%; background: #9fc67a; border-radius: 20px; }
      .assistant-empty { margin-top: 1.5rem; padding: 1.1rem; background: #f7f9f4; border-radius: 15px; color: #6e7d71; font-size: .8rem; line-height: 1.5; }
      @media (max-width: 700px) { .assistant-topbar { padding-bottom: 2rem; } .assistant-topright span { display: none; } .assistant-hero p { font-size: .95rem; } .assistant-chat { min-height: 380px; } }
    </style>
    """
)

st.html(
    """
    <div class="assistant-shell">
      <div class="assistant-topbar">
        <div class="assistant-brand"><span class="assistant-mark">✳</span> AI Productivity Assistant</div>
        <div class="assistant-topright"><span>Your space to make progress</span><div class="assistant-avatar">A</div></div>
      </div>
      <div class="assistant-hero">
        <div class="assistant-kicker">Your AI productivity companion</div>
        <h1>Big plans, <span>smaller steps.</span></h1>
        <p>Turn what is on your mind into a clear plan. The assistant helps you break down tasks and stay on track, one step at a time.</p>
      </div>
    </div>
    """
)

main, side = st.columns([1.8, 1], gap="large")

with main:
    st.html(
        """
        <div class="assistant-shell">
          <div class="assistant-section-label">Your workspace</div>
          <section class="assistant-card assistant-chat" aria-label="Assistant preview">
            <div class="assistant-chat-head">
              <div class="assistant-agent-icon">✳</div>
              <div><strong>AI Productivity Assistant</strong><small><span class="assistant-online"></span>Here to help you get started</small></div>
            </div>
            <div class="assistant-message">Hi! Tell me what you are working on. We can turn it into a few manageable steps together.</div>
            <div class="assistant-suggestions" aria-label="Example prompts">
              <span class="assistant-suggestion">Plan a project</span>
              <span class="assistant-suggestion">Break down a task</span>
              <span class="assistant-suggestion">Find my next step</span>
            </div>
            <div class="assistant-chat-spacer"></div>
            <div class="assistant-composer" aria-hidden="true"><span>Ask anything about your tasks...</span><span class="assistant-composer-icon">↑</span></div>
            <div class="assistant-composer-note">Interface preview · Chat functionality will be connected next.</div>
          </section>
        </div>
        """
    )

with side:
    st.html(
        """
        <div class="assistant-shell">
          <div class="assistant-section-label">A little clarity for today</div>
          <section class="assistant-card assistant-side" aria-label="Tasks preview">
            <div class="assistant-side-head"><strong>Today's focus</strong><span class="assistant-preview-tag">PREVIEW</span></div>
            <div class="assistant-date">Example tasks</div>
            <div class="assistant-task">
              <div class="assistant-task-top"><span class="assistant-check"></span><div><strong>Prepare final presentation</strong><small>2 of 5 steps completed</small></div></div>
              <div class="assistant-progress"><span></span></div>
            </div>
            <div class="assistant-task">
              <div class="assistant-task-top"><span class="assistant-check"></span><div><strong>Review project requirements</strong><small>Ready to start</small></div></div>
            </div>
            <div class="assistant-empty">✦ &nbsp; Your real tasks will appear here once task storage is connected.</div>
          </section>
        </div>
        """
    )

# Tristan: replace the chat preview in the main column with the real chat and upload UI.
# Evan: replace the example tasks in the side column with stored task data.
