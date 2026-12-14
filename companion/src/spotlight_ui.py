"""Presentation-only spotlight navigation for the demo and live toolbar."""
from contextlib import nullcontext
from typing import NamedTuple
from functools import lru_cache
from pathlib import Path
import re
import os
from uuid import uuid4

from .tour_ui import DEMO_HINTS_HIDDEN

POSITION_KEY = "public_demo_position"
SPOTLIGHT_KEY = "public_demo_spotlight"
BRIDGE_KEY = "public_demo_spotlight_bridge"
TOOLBAR_KEY = "public_toolbar_spotlight"
TOOLBAR_BRIDGE_KEY = "public_toolbar_spotlight_bridge"
ASSETS = Path(__file__).resolve().parents[1] / "assets" / "spotlight"

# Instructional steps are independent of the six observed prompts.
class Step(NamedTuple):
    prompt: int
    view: str
    section: str
    title: str
    description: str
    required_view: str | None = None
    action: str | None = None
    intelligence: str = "historical"
    mode: str = "advisory"


# The step's prompt is the number of completed exchanges, not the pending prompt.
STEPS = (
    Step(0, "Overview", "composer", "Start a conversation",
         "Click the up arrow in the message box to send the prepared prompt and begin exploring a go-to-market strategy.", action="submit"),
    Step(1, "Overview", "tactics", "Discover how you guide AI",
         "The Companion identifies your goal and requirements and offers research-informed ideas for your next prompt."),
    Step(1, "Overview", "composer", "Build on the suggestions",
         "Click the up arrow in the message box to add business context and budget. This develops the earlier guidance.", action="submit"),
    Step(2, "Overview", "navigation", "Explore your steering profile",
         "Open the Companion dropdown and select Your Steering Profile.", "Steering Profile"),
    Step(2, "Steering Profile", "profile", "Discover your steering profile",
         "See how frequently different steering tactics appear, alongside patterns from our research."),
    Step(2, "Steering Profile", "composer", "Explore alternatives",
         "Click the up arrow to send this follow-up comparing three customer acquisition strategies.", action="submit"),
    Step(3, "Steering Profile", "navigation", "Explore steering over time",
         "Open the Companion dropdown and select Steering Over Time.", "Steering Trajectory"),
    Step(3, "Steering Trajectory", "trajectory", "See how your approach evolves",
         "Follow how the use of different steering tactics changes as the conversation develops."),
    Step(3, "Steering Trajectory", "composer", "Redirect the conversation",
         "The answer was too generic. Click the up arrow to request a concrete plan with budget and milestones.", action="submit"),
    Step(4, "Steering Trajectory", "navigation", "Explore dissatisfaction over time",
         "Select Dissatisfaction Over Time to see the increase in estimated dissatisfaction after the critical prompt.", "Outcome Trajectory"),
    Step(4, "Outcome Trajectory", "outcomes", "Recognize when a conversation goes off track",
         "Estimated dissatisfaction rises to 0.751 after the user criticizes the previous answer."),
    Step(4, "Outcome Trajectory", "composer", "Check the assumptions",
         "Click the up arrow to verify the estimates in the revised plan.", action="submit"),
    Step(5, "Outcome Trajectory", "composer", "Plan the next steps together",
         "The latest estimate has fallen to 0.094. Click the up arrow to organize the remaining work into stages.", action="submit"),
    Step(6, "Outcome Trajectory", "outcome_chart", "Get back on track",
         "The latest estimate and Recent Dissatisfaction both decline. Recent Dissatisfaction reflects the two most recent prompts. Revisit Your Steering Profile to see all eight tactics."),
)
ADVANCED_STEPS = (
    Step(6, "Overview", "recommendation_style", "Personalize your guidance",
         "Select Tailored Guidance. Watch the recommendation cards adapt to this conversation.", action="style"),
    Step(6, "Overview", "guidance_comparison", "Compare the guidance",
         "Tailored Guidance can keep, adapt or replace research-based suggestions. Compare the captured advice and its rationale below.", intelligence="contextual"),
    Step(6, "Overview", "guidance_mode", "Bring guidance into the chat",
         "Select Companion + Chat to bring relevant guidance into the AI's next response.", action="mode", intelligence="contextual"),
    Step(6, "Overview", "composer", "Try both features together",
         "Click the up arrow to send the next prompt and see how the AI includes a suggestion alongside its answer.", action="submit", intelligence="contextual", mode="augmented"),
    Step(7, "Overview", "guided_response", "See guidance in action",
         "Here is the steering suggestion at the top of the AI response. Open How this response was guided just below it to inspect the extra instructions sent to the AI.", intelligence="contextual", mode="augmented"),
    Step(7, "Overview", "chat_actions", "Make it your own",
         "New Chat starts a fresh conversation. Start New Task keeps the conversation and begins a new steering analysis for a new objective. Finish the tour and exit the demo to use these controls in your own chat.", intelligence="contextual", mode="augmented"),
)
STYLE_KEY = "demo_recommendation_style"
MODE_KEY = "demo_guidance_mode"
NOTICE_KEY = "demo_composer_notice"
# Native widgets keep the same container and widget identities through all steps.
NATIVE_ANCHORS = {"navigation": "demo_native_navigation",
                  "recommendation_style": "demo_native_style",
                  "guidance_mode": "demo_native_mode"}


def trace_tour(session, event, **details):
    """Opt-in local diagnostics; no prompts, responses, IDs or credentials."""
    if os.environ.get("COMPANION_TOUR_TRACE", "").lower() == "true":
        tour = session.get(SPOTLIGHT_KEY) or {}
        print("[DEMO TOUR]", event, "step=", tour.get("step"),
              "active=", tour.get("active"), details, flush=True)


def native_anchor(st, section):
    return st.container(key=NATIVE_ANCHORS[section], gap="xsmall")


def steps_for(session):
    return ADVANCED_STEPS if (session.get(SPOTLIGHT_KEY) or {}).get("advanced") else STEPS


def is_gate(step):
    return bool(step.required_view or step.action)


# The live introduction is a separate, optional continuation. It never changes
# a conversation, a provider setting, a task or the recommendation selection.
TOOLBAR_STEPS = (
    Step(0, "", "new_chat", "Start a fresh conversation",
         "New Chat starts a fresh conversation and a new steering profile. Use it when you want to begin again."),
    Step(0, "", "new_task", "Move to a new objective",
         "Start New Task keeps the conversation while beginning a new steering analysis for your next objective."),
    Step(0, "", "recommendation_style", "Choose your recommendation style",
         "General Guidance uses patterns from our research. Tailored Guidance adapts suggestions to your specific conversation."),
    Step(0, "", "guidance_mode", "Choose where guidance appears",
         "Companion Only shows suggestions alongside the chat. Companion + Chat also incorporates relevant guidance into the AI's responses."),
)


def next_label(position, steps=STEPS):
    if position == len(steps):
        return "Finish"
    return "Next"


def toolbar_transition(session, action, *, token=None):
    current = session.get(TOOLBAR_KEY) or {}
    active = current.get("active", False)
    if token is not None and (not active or token != current.get("token")):
        return False
    position = current.get("step", 1)
    if action == "start":
        active, position = True, 1
    elif action == "next" and active:
        if position == len(TOOLBAR_STEPS):
            active = False
        else:
            position += 1
    elif action == "previous" and active and position > 1:
        position -= 1
    elif action in ("skip", "error") and active:
        active = False
    else:
        return False
    session[TOOLBAR_KEY] = {"active": active, "step": position, "token": uuid4().hex}
    return True


def toolbar_destination(session, *, eligible):
    if not eligible:
        session.pop(TOOLBAR_KEY, None)
        return None
    tour = session.get(TOOLBAR_KEY) or {}
    if not tour.get("active"):
        return None
    return TOOLBAR_STEPS[tour["step"] - 1].section, "toolbar_focus_" + tour["token"]


def current_step(position, steps=STEPS):
    if type(position) is not int or not 1 <= position <= len(steps):
        raise ValueError("Invalid guided demo step")
    return steps[position - 1]


def prepared_prompt(position):
    from .demo_fixture import EXCHANGES
    from .demo_advanced import PROMPT
    return EXCHANGES[position][0] if 0 <= position < len(EXCHANGES) else PROMPT if position == 6 else None


def transition(session, action, *, token=None, selected_view=None, submitted=None, advanced=False):
    """The native composer or selector must confirm each required action."""
    current = session.get(SPOTLIGHT_KEY) or {}
    active = current.get("active", False)
    if token is not None and (not active or current.get("token") != token):
        trace_tour(session, "ignored stale event", action=action)
        return False
    trace_tour(session, "transition requested", action=action, selected_view=selected_view)
    enabled = bool(advanced) if action == "start" else bool(current.get("advanced"))
    steps = ADVANCED_STEPS if enabled else STEPS
    step_number = current.get("step", 1)
    restore = False
    status = ""
    if action == "start":
        step_number, active, restore = 1, True, True
    elif action == "resume" and not active and current.get("paused"):
        active, restore = True, True
    elif action == "next" and active:
        if is_gate(current_step(step_number, steps)):
            return False
        if step_number == len(steps):
            active = False
            status = "Tour complete. Start your own conversation when you are ready."
        else:
            step_number += 1
    elif action == "select" and active:
        required = current_step(step_number, steps).required_view
        if not token or not required or selected_view != required:
            return False
        step_number += 1
    elif action in ("submit", "style", "mode") and active:
        step = current_step(step_number, steps)
        if not token or action != step.action:
            return False
        expected = {"submit": prepared_prompt(step.prompt), "style": "contextual", "mode": "augmented"}[action]
        if submitted != expected:
            if action == "submit":
                session[NOTICE_KEY] = "This example uses a prepared prompt. Send that prompt to see its captured response."
                current["token"] = uuid4().hex
                session[SPOTLIGHT_KEY] = current
            return False
        session.pop(NOTICE_KEY, None)
        step_number += 1
    elif action == "previous" and active and step_number > 1:
        step_number, restore = step_number - 1, True
    elif action == "error" and active:
        # A presentation failure must not end the tour.
        # Keep the same step, token, count and actual selection. Use an inline
        # instruction until the visitor advances the lesson.
        session[SPOTLIGHT_KEY] = {**current, "visual_failed": True}
        trace_tour(session, "inline fallback; lesson remains active")
        return True
    elif action == "skip" and active:
        active = False
        status = "Explore the example at your own pace."
    else:
        return False
    if not active:
        session[DEMO_HINTS_HIDDEN] = action != "error"
    session[POSITION_KEY] = current_step(step_number, steps).prompt
    session[SPOTLIGHT_KEY] = {"active": active, "token": uuid4().hex, "status": status,
                              "step": step_number, "restore_view": restore,
                              "advanced": enabled, "paused": action == "error",
                              "completed": action == "next" and not active}
    if restore:
        step = current_step(step_number, steps)
        session[STYLE_KEY] = step.intelligence
        session[MODE_KEY] = step.mode
    trace_tour(session, "transition committed", action=action)
    return True


def confirm_native_view(session, selected_view):
    """Use the value returned by the real selectbox, not a DOM or JS event."""
    tour = session.get(SPOTLIGHT_KEY) or {}
    if not tour.get("active"):
        return False
    step = current_step(tour["step"], steps_for(session))
    if not step.required_view:
        return False
    trace_tour(session, "native view", selected_view=selected_view, required=step.required_view)
    return transition(session, "select", token=tour["token"], selected_view=selected_view)


def view_selected(session, navigation_key, token):
    return transition(session, "select", token=token, selected_view=session.get(navigation_key))


def reconcile_view_selection(session, conversation_id):
    """Consume native widget state before any demo layout is rendered."""
    tour = session.get(SPOTLIGHT_KEY) or {}
    if not tour.get("active") or tour.get("restore_view"):
        return False
    step = current_step(tour["step"], steps_for(session))
    key = f"companion_view_{conversation_id}"
    if step.required_view and session.get(key) == step.required_view:
        return confirm_native_view(session, session[key])
    return False


def reconcile_native_controls(session, conversation_id):
    """Streamlit updates widget state before its ordinary rerun. Consume
    the selection at the top of that rerun, not halfway through rendering.
    The restore flag excludes programmatic Start/Previous selections.
    """
    tour = session.get(SPOTLIGHT_KEY) or {}
    if not tour.get("active") or tour.get("restore_view"):
        return False
    step = current_step(tour["step"], steps_for(session))
    if step.required_view:
        return reconcile_view_selection(session, conversation_id)
    if step.action in ("style", "mode"):
        key = STYLE_KEY if step.action == "style" else MODE_KEY
        return transition(session, step.action, token=tour["token"], submitted=session.get(key))
    return False


def mode_selected(session, key, token, action):
    return transition(session, action, token=token, submitted=session.get(key))


def guided_render_view(session, native_view):
    """Keep the chart consistent with a confirmed lesson, even if a widget
    briefly returns its default during registration. Never bypass a gate."""
    tour = session.get(SPOTLIGHT_KEY) or {}
    if not tour.get("active"):
        return native_view
    step = current_step(tour["step"], steps_for(session))
    return native_view if step.required_view else step.view


def guided_render_settings(session):
    """Confirmed lesson settings, independent of transient widget defaults.

    Call before rendering either selector. Native changes are reconciled first;
    this does not complete a gate or generate recommendations.
    """
    tour = session.get(SPOTLIGHT_KEY) or {}
    if not tour.get("active"):
        return session.get(STYLE_KEY, "historical"), session.get(MODE_KEY, "advisory")
    step = current_step(tour["step"], steps_for(session))
    for key, value in ((STYLE_KEY, step.intelligence), (MODE_KEY, step.mode)):
        if session.get(key) != value:
            session[key] = value
    return step.intelligence, step.mode


def can_send_prepared(session, position, total, *, intelligence, mode, view):
    tour = session.get(SPOTLIGHT_KEY) or {}
    if position >= total:
        return False
    if tour.get("active"):
        step = current_step(tour["step"], steps_for(session))
        if step.action != "submit":
            return False
    return position < 6 or (intelligence == "contextual" and mode == "augmented" and view == "Overview")


def select_destination(session, conversation_id, *, mobile=False):
    tour = session[SPOTLIGHT_KEY]
    step = current_step(tour["step"], steps_for(session))
    key = f"companion_view_{conversation_id}"
    restore = tour.pop("restore_view", False)
    # A confirmed navigation gate owns the destination of the following lesson.
    # Reassert it if Streamlit discarded/reset the selector during its rerun.
    if restore or key not in session or (not step.required_view and session.get(key) != step.view):
        session[key] = step.view
    if mobile:
        session["demo_workspace_tab"] = "Conversation" if step.section in ("composer", "guided_response", "chat_actions") else "Companion"
    return step.section, NATIVE_ANCHORS.get(step.section, "demo_focus_" + tour["token"])


def anchor_context(st, target, section):
    """Use a keyed native container only for the active tour's real component."""
    return st.container(key=target[1], gap="xsmall") if target and target[0] == section else nullcontext()


def module_source(vendor):
    vendor = re.sub(r"(?m)^\s*//[#@] sourceMappingURL=.*$", "", vendor).rstrip()
    match = re.search(r"\bexport\s*\{\s*([A-Za-z_$][\w$]*)(?:\s+as\s+(driver))?\s*,?\s*\}\s*;?\s*$", vendor)
    if not match or (match.group(2) is None and match.group(1) != "driver"):
        raise ValueError("Unsupported Driver.js module export")
    return vendor[:match.start()] + "\nconst companionSpotlightFactory = " + match.group(1) + ";\n"


@lru_cache(maxsize=1)
def load_assets():
    """Offline only; missing/malformed local assets are nonfatal to the demo."""
    try:
        vendor = module_source((ASSETS / "driver.js.mjs").read_text(encoding="utf-8"))
        css = (ASSETS / "driver.css").read_text(encoding="utf-8")
        if not css.strip() or not (ASSETS / "license").is_file():
            return None
        return vendor, css
    except (OSError, ValueError, UnicodeError):
        return None


BRIDGE = r'''
export default function (component) {
  const {data, setTriggerValue} = component;
  const debug = (event, extra = {}) => {
    if (data.trace) console.info('[DEMO TOUR browser]', data.position, event, extra);
  };
  debug('mount', {section: data.section, selector: data.selector});
  // Streamlit may mount the next render before invoking the previous cleanup.
  // Own the single tour for this document, rather than relying on that order.
  const ownerKey = '__companionGuidedDemoDispose';
  if (typeof window[ownerKey] === 'function') window[ownerKey]();
  let cancelled = false, sent = false, instance = null, timer = null, gateCleanup = null;
  const destroy = () => { if (gateCleanup) { gateCleanup(); gateCleanup = null; } if (instance) { const old = instance; instance = null; old.destroy(); } };
  const send = (action) => {
    if (cancelled || sent) return;
    sent = true;
    debug('event', {action});
    try { dispose(); } finally { setTriggerValue('action', {action, token: data.token}); }
  };
  // For native selectboxes, a nonmodal coach mark avoids trapping the menu
  // behind Driver.js's overlay or focus handling. Python owns the action gate.
  const showGate = (target) => {
    const pop = document.createElement('div');
    pop.className = 'companion-action-popover';
    pop.setAttribute('role', 'region');
    pop.setAttribute('aria-label', 'Guided tour navigation');
    const title = document.createElement('div');
    title.className = 'companion-action-title'; title.textContent = data.title;
    const description = document.createElement('div');
    description.textContent = data.description;
    const footer = document.createElement('div'); footer.className = 'companion-action-footer';
    const progress = document.createElement('span');
    progress.textContent = `${data.position} of ${data.total}`;
    const button = (label, action) => {
      const b = document.createElement('button'); b.type = 'button'; b.textContent = label;
      b.addEventListener('click', () => send(action)); return b;
    };
    const next = document.createElement('button'); next.type = 'button';
    next.textContent = data.requiredView ? 'Next' : (data.nextLabel || 'Next'); next.disabled = !!data.requiredView;
    if (!next.disabled) next.addEventListener('click', () => send('next'));
    const previous = button('Previous', 'previous'); previous.disabled = data.position === 1;
    footer.append(progress, button('Skip tour', 'skip'), previous, next);
    pop.append(title, description, footer);
    target.classList.add('companion-action-target');
    document.body.appendChild(pop);
    const place = () => {
      if (!target.isConnected) return;
      const r = target.getBoundingClientRect(), p = pop.getBoundingClientRect();
      const left = r.left - p.width - 12;
      const above = r.top - p.height - 12;
      const side = window.innerWidth >= 1024 && left >= 8 ? 'left' :
                   above >= 8 ? 'top' : 'bottom';
      pop.dataset.side = side;
      const x = side === 'left' ? left : r.left + (r.width - p.width) / 2;
      const y = side === 'left' ? r.top + (r.height - p.height) / 2 :
                side === 'top' ? above : r.bottom + 12;
      pop.style.left = `${Math.max(8, Math.min(x, window.innerWidth - p.width - 8))}px`;
      pop.style.top = `${Math.max(8, Math.min(y, window.innerHeight - p.height - 8))}px`;
    };
    // Remove the coach mark even when exiting the demo detaches its anchor
    // without mounting a replacement bridge.
    const observer = new MutationObserver(() => {
      if (!target.isConnected) dispose();
    });
    gateCleanup = () => {
      observer.disconnect();
      window.removeEventListener('resize', place);
      window.removeEventListener('scroll', place, true);
      target.classList.remove('companion-action-target'); pop.remove();
    };
    place();
    debug('coachmark visible', {section: data.section});
    window.addEventListener('resize', place);
    window.addEventListener('scroll', place, true);
    observer.observe(document.body, {childList: true, subtree: true});
  };
  const deadline = performance.now() + 15000;
  let stable = 0, scrolledTarget = null, lastRect = null, retries = 0;
  const schedule = () => { timer = setTimeout(show, 100); };
  // Only the augmented-response lesson needs to wait for a full answer.
  // The captured answer is rendered in a separate, final keyed container.
  // Wait for the answer and the enclosing scroll surfaces to stop changing,
  // then scroll exactly once. Never enter the ordinary repeated-scroll loop.
  let responseSignature = null, responseStableSince = 0, responseScrolled = false;
  const showResponse = (target) => {
    const now = performance.now();
    const answer = document.querySelector('.st-key-demo_guided_answer');
    if (!target || !target.offsetWidth || !target.offsetHeight ||
        !answer || !answer.offsetHeight || !answer.textContent.trim()) {
      responseSignature = null; responseStableSince = now;
      if (now < deadline) { schedule(); return; }
      debug('response readiness timeout'); send('error'); return;
    }
    if (!responseScrolled) {
      const r = target.getBoundingClientRect(), a = answer.getBoundingClientRect();
      const parts = [r.top, r.left, r.width, r.height, a.top, a.height, a.width,
                     answer.textContent.length, window.scrollY];
      for (let el = target.parentElement; el; el = el.parentElement) {
        if (el.scrollHeight > el.clientHeight) parts.push(el.scrollTop, el.scrollHeight, el.clientHeight);
      }
      const sig = parts.map(Math.round).join(',');
      if (sig !== responseSignature || (document.fonts && document.fonts.status === 'loading')) {
        responseSignature = sig; responseStableSince = now;
      }
      if (now - responseStableSince < 600) {
        if (now < deadline) { schedule(); return; }
        debug('response layout did not settle'); send('error'); return;
      }
      responseScrolled = true;
      target.scrollIntoView({block: 'center', inline: 'nearest', behavior: 'instant'});
      debug('response settled; single scroll');
      schedule(); return;
    }
    // A second scroll would reintroduce the competing-scroll loop. If the
    // target is unexpectedly missing from view, keep native recovery available.
    const r = target.getBoundingClientRect();
    const header = document.querySelector('[data-testid="stHeader"]');
    const safeTop = Math.max(12, header ? header.getBoundingClientRect().bottom + 8 : 12);
    if (r.bottom <= safeTop || r.top >= window.innerHeight - 24) {
      debug('response anchor outside viewport after scroll'); send('error'); return;
    }
    showGate(target);
  };
  const show = () => {
    if (cancelled || sent) return;
    const target = document.querySelector(data.selector);
    if (data.section === 'guided_response') { showResponse(target); return; }
    if (!target || !target.getClientRects().length || !target.offsetWidth || !target.offsetHeight) {
      stable = 0; scrolledTarget = null; lastRect = null;
      if (performance.now() < deadline) { schedule(); return; }
      debug('anchor missing or hidden');
      send('error'); return;
    }
    // Scroll BOTH the page and any enclosing scrollable panel before measuring.
    // A composer gate may have left the page at the bottom; the next lesson
    // must not place its popover against a clipped or off-screen anchor.
    if (scrolledTarget !== target) {
      scrolledTarget = target; stable = 0; lastRect = null;
      target.scrollIntoView({block: target.offsetHeight > window.innerHeight - 100 ? 'start' : 'center', inline: 'nearest', behavior: 'instant'});
      schedule(); return;
    }
    const r = target.getBoundingClientRect();
    const signature = [r.top, r.left, r.width, r.height].map(Math.round).join(',');
    if (signature !== lastRect) { lastRect = signature; stable = 0; }
    const header = document.querySelector('[data-testid="stHeader"]');
    const safeTop = Math.max(12, header ? header.getBoundingClientRect().bottom + 8 : 12);
    const tall = r.height > window.innerHeight - safeTop - 24;
    const chartLesson = ['profile', 'trajectory', 'outcomes', 'outcome_chart', 'guidance_comparison'].includes(data.section);
    // A chart in a fixed-height scrolling panel can legitimately extend
    // under the header. Requiring the whole chart to fit makes it impossible
    // to attach on shorter screens. Any visible part is enough for a coachmark.
    if ((!chartLesson && !tall && r.top < safeTop) || r.top >= window.innerHeight - 24 || r.bottom <= safeTop) {
      if (performance.now() < deadline) {
        target.scrollIntoView({block: target.offsetHeight > window.innerHeight - 100 ? 'start' : 'center', inline: 'nearest', behavior: 'instant'});
        stable = 0; schedule(); return;
      }
      debug('anchor outside viewport', {top:r.top, bottom:r.bottom, safeTop});
      send('error'); return;
    }
    if (++stable < 3 && performance.now() < deadline) { schedule(); return; }
    try {
      // Use the same nonmodal coachmark that already works for native
      // dropdowns when explaining a chart. It has no Driver.js focus/overlay
      // lifecycle to interfere with the chart's asynchronous mount.
      if (data.requiredView || chartLesson || ['guided_response', 'chat_actions'].includes(data.section)) { showGate(target); return; }
      const wide = window.innerWidth >= 1024;
      const step = {element: target, popover: {title: data.title, description: data.description,
        side: wide ? (data.section === 'conversation' ? 'right' : 'left') : 'bottom', align: 'center'}};
      instance = companionSpotlightFactory({
        animate: false, overlayOpacity: 0.32, stagePadding: 5, stageRadius: 8,
        allowClose: true, allowKeyboardControl: false, disableActiveInteraction: true,
        popoverClass: 'companion-demo-popover', popoverOffset: 12,
        showProgress: true, progressText: '{{current}} of {{total}}',
        nextBtnText: data.nextLabel || 'Next', prevBtnText: 'Previous', doneBtnText: 'Finish',
        steps: Array.from({length: data.total}, () => step),
        onNextClick: () => send('next'), onPrevClick: () => send('previous'),
        onCloseClick: () => send('skip'),
        onDestroyed: () => {
          // A renderer teardown is not a user's decision to skip. Reattach
          // once if the active step loses its spotlight during a DOM update.
          if (sent || cancelled) return;
          instance = null;
          if (retries++ < 1 && performance.now() < deadline) {
            scrolledTarget = null; lastRect = null; stable = 0; schedule();
          } else { send('error'); }
        },
        onPopoverRender: (popover) => {
          const skip = document.createElement('button');
          skip.type = 'button'; skip.textContent = 'Skip tour';
          skip.className = 'companion-spotlight-skip';
          skip.addEventListener('click', () => send('skip'));
          popover.footerButtons.prepend(skip);
        },
      });
      instance.drive(data.position - 1);
      debug('driver spotlight visible');
      // Driver positions its popover after the page/panel scroll. Refresh
      // after layout has painted, but never touch an already disposed step.
      requestAnimationFrame(() => {
        if (!cancelled && !sent && instance && target.isConnected && typeof instance.refresh === 'function') instance.refresh();
      });
    } catch (error) { console.error('Companion guided tour:', error); send('error'); }
  };
  const escape = (event) => {
    if (event.key !== 'Escape' || data.requiredView) return;
    // Native widgets own Escape during action gates; only explicit Skip ends them.
    event.preventDefault(); send('skip');
  };
  const dispose = () => {
    if (cancelled) return;
    debug('dispose', {sent});
    cancelled = true; clearTimeout(timer);
    document.removeEventListener('keydown', escape, true);
    try { destroy(); } finally {
      // A late cleanup from an old mount must never dispose its successor.
      if (window[ownerKey] === dispose) delete window[ownerKey];
    }
  };
  window[ownerKey] = dispose;
  document.addEventListener('keydown', escape, true);
  timer = setTimeout(show, 80);
  return dispose;
}
'''
STYLE = '''
.companion-action-target { outline: 2px solid #38a7be; outline-offset: 4px; border-radius: 7px; }
.companion-action-popover { position: fixed; z-index: 9999; box-sizing: border-box;
  width: min(340px, calc(100vw - 24px)); padding: 16px; border-radius: 10px;
  background: white; color: #333; font: 14px/1.5 system-ui, sans-serif;
  box-shadow: 0 8px 26px #0005; pointer-events: none; }
.companion-action-popover:after { content: ''; position: absolute; border: 8px solid transparent; }
.companion-action-popover[data-side=left]:after { left: 100%; top: calc(50% - 8px); border-left-color: white; }
.companion-action-popover[data-side=top]:after { top: 100%; left: calc(50% - 8px); border-top-color: white; }
.companion-action-popover[data-side=bottom]:after { bottom: 100%; left: calc(50% - 8px); border-bottom-color: white; }
.companion-action-title { font-size: 18px; font-weight: 700; line-height: 1.3; margin-bottom: 6px; }
.companion-action-footer { display: flex; flex-wrap: wrap; align-items: center; gap: 6px; margin-top: 12px; }
.companion-action-footer span { margin-right: auto; color: #666; font-size: 12px; }
.companion-action-footer button { pointer-events: auto; font: 12px system-ui, sans-serif;
  color: #333; background: white; border: 1px solid #ccc; border-radius: 4px; padding: 7px 8px; cursor: pointer; }
.companion-action-footer button:disabled { pointer-events: none; color: #888; background: #eee; cursor: default; }

.driver-popover.companion-demo-popover { box-sizing: border-box; min-width: 0;
  max-width: min(340px, calc(100vw - 24px)); border-radius: 10px;
  padding: 16px; font-family: system-ui, sans-serif; box-shadow: 0 8px 26px #0003; }
.companion-demo-popover .driver-popover-title { font-size: 18px; line-height: 1.3; }
.companion-demo-popover .driver-popover-description { font-size: 14px; line-height: 1.5; }
.companion-demo-popover .driver-popover-footer { flex-wrap: wrap; gap: 8px; }
.companion-demo-popover .driver-popover-footer button { padding: 7px 8px; font-size: 12px; }
.companion-demo-popover .driver-popover-next-btn { background: #126b80; color: white;
  text-shadow: none; border-color: #126b80; }
.companion-demo-popover .companion-spotlight-skip { background: transparent; border: 0; color: #555; }
@media (max-width: 600px) {
 .driver-popover.companion-demo-popover { padding: 12px; max-width: calc(100vw - 24px); }
 .companion-demo-popover .driver-popover-title { font-size: 16px; }
 .companion-demo-popover .driver-popover-description { font-size: 13px; }
}
'''


def step_description(step, *, mobile=False):
    """Explain mobile navigation on the first analytical lesson only."""
    if mobile and step.section == "tactics" and step.prompt == 1:
        return step.description + " Switch between Conversation and Companion using the tabs above."
    return step.description


def _render_bridge(st, target, assets, *, state_key, bridge_key, steps, next_text, handler, mobile=False):
    tour = st.session_state[state_key]
    position = tour["step"]
    step = steps[position - 1]
    token = tour["token"]
    vendor, css = assets
    bridge = st.components.v2.component(
        "companion_guided_demo", html='<span aria-hidden="true"></span>',
        js=vendor + "\n;\n" + BRIDGE, css=css + "\n" + STYLE, isolate_styles=False,
    )

    # Use the step token in the widget identity, not just its data payload.
    # A native dropdown rerun must mount a fresh bridge for the new anchor.
    instance_key = f"{bridge_key}_{token}"

    def receive():
        event = st.session_state.get(instance_key, {}).get("action")
        if isinstance(event, dict) and isinstance(event.get("token"), str):
            handler(st.session_state, event.get("action"), token=event["token"])

    trace_tour(st.session_state, "mount spotlight", section=step.section, position=position)
    bridge(key=instance_key, data={"selector": ".st-key-" + target[1], "title": step.title,
                                "description": step_description(step, mobile=mobile), "position": position,
                                "total": len(steps), "token": token, "section": step.section,
                                "nextLabel": next_text, "requiredView": step.required_view or step.action,
                                "trace": os.environ.get("COMPANION_TOUR_TRACE", "").lower() == "true"},
           on_action_change=receive, height=1)


def render_spotlight(st, target, assets, *, mobile=False):
    _render_bridge(st, target, assets, state_key=SPOTLIGHT_KEY, bridge_key=BRIDGE_KEY,
                   steps=steps_for(st.session_state), next_text=next_label(st.session_state[SPOTLIGHT_KEY]["step"], steps_for(st.session_state)),
                   handler=transition, mobile=mobile)


def render_toolbar_spotlight(st, target, assets):
    _render_bridge(st, target, assets, state_key=TOOLBAR_KEY, bridge_key=TOOLBAR_BRIDGE_KEY,
                   steps=TOOLBAR_STEPS, next_text="Next", handler=toolbar_transition)
