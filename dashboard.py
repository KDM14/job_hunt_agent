from __future__ import annotations

import json
import os
from urllib.parse import quote_plus

import streamlit as st

from database.db import SessionLocal, init_db
from database.models import Job, Application

try:
    from config import config

    _threshold = getattr(config, "match_score_threshold", None) or 65
except Exception:
    _threshold = 65


def _inject_styles():
    st.markdown(
        """
<style>
@import url('https://fonts.googleapis.com/css2?family=Outfit:wght@300;500;600;700&family=JetBrains+Mono:wght@400&display=swap');

#root > div:first-child {
  background: radial-gradient(1200px 800px at 10% -10%, rgba(99, 102, 241, 0.35), transparent 60%),
              radial-gradient(900px 600px at 90% 0%, rgba(236, 72, 153, 0.25), transparent 55%),
              linear-gradient(165deg, #070b14 0%, #0c1224 45%, #0a0f1c 100%) !important;
}

html, body, [class*="css"]  {
  font-family: 'Outfit', sans-serif;
}

.stApp {
  color: #e8edf7;
}

.hero-wrap {
  perspective: 1200px;
  margin-bottom: 1.25rem;
}

.hero-card {
  background: linear-gradient(135deg, rgba(99,102,241,0.15) 0%, rgba(236,72,153,0.08) 100%);
  border: 1px solid rgba(255,255,255,0.12);
  border-radius: 20px;
  padding: 1.75rem 1.5rem;
  box-shadow: 0 25px 80px rgba(0,0,0,0.45), inset 0 1px 0 rgba(255,255,255,0.06);
  transform-style: preserve-3d;
  animation: hero-float 8s ease-in-out infinite;
}

@keyframes hero-float {
  0%, 100% { transform: rotateX(6deg) translateY(0); }
  50% { transform: rotateX(2deg) translateY(-6px); }
}

.hero-title {
  font-size: 2.1rem;
  font-weight: 700;
  letter-spacing: -0.03em;
  background: linear-gradient(90deg, #c7d2fe, #f472b6, #93c5fd);
  -webkit-background-clip: text;
  -webkit-text-fill-color: transparent;
  margin: 0 0 0.35rem 0;
}

.hero-sub {
  color: rgba(232,237,247,0.72);
  font-size: 1.05rem;
  margin: 0;
}

.metric-deck {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(160px, 1fr));
  gap: 0.75rem;
  margin: 1rem 0 1.25rem;
}

.metric-pill {
  background: rgba(15, 23, 42, 0.65);
  border: 1px solid rgba(148, 163, 184, 0.15);
  border-radius: 14px;
  padding: 0.85rem 1rem;
  backdrop-filter: blur(12px);
  animation: pulse-glow 4s ease-in-out infinite;
}

@keyframes pulse-glow {
  0%, 100% { box-shadow: 0 0 0 rgba(99,102,241,0); }
  50% { box-shadow: 0 0 28px rgba(99,102,241,0.15); }
}

.metric-pill strong {
  display: block;
  font-size: 1.55rem;
  font-weight: 700;
  color: #f8fafc;
}

.metric-pill span {
  font-size: 0.82rem;
  color: rgba(226,232,240,0.65);
}

.job-shell {
  background: rgba(15, 23, 42, 0.55);
  border: 1px solid rgba(148, 163, 184, 0.12);
  border-radius: 16px;
  padding: 1rem 1.1rem;
  margin-bottom: 0.75rem;
  backdrop-filter: blur(10px);
  transition: transform 0.25s ease, border-color 0.25s ease;
}

.job-shell:hover {
  transform: translateY(-2px) scale(1.005);
  border-color: rgba(129, 140, 248, 0.35);
}

.badge {
  display: inline-block;
  padding: 0.2rem 0.55rem;
  border-radius: 999px;
  font-size: 0.72rem;
  font-weight: 600;
  letter-spacing: 0.04em;
  text-transform: uppercase;
}

.badge-ready { background: rgba(34, 197, 94, 0.2); color: #86efac; border: 1px solid rgba(34,197,94,0.35); }
.badge-skip { background: rgba(248, 113, 113, 0.15); color: #fecaca; border: 1px solid rgba(248,113,113,0.25); }
.badge-applied { background: rgba(59, 130, 246, 0.2); color: #93c5fd; border: 1px solid rgba(59,130,246,0.35); }

.link-row a {
  display: inline-block;
  margin: 0.2rem 0.35rem 0.2rem 0;
  padding: 0.35rem 0.65rem;
  border-radius: 10px;
  font-size: 0.78rem;
  font-weight: 600;
  text-decoration: none !important;
  background: rgba(99, 102, 241, 0.18);
  color: #c7d2fe !important;
  border: 1px solid rgba(129, 140, 248, 0.35);
  transition: background 0.2s, transform 0.15s;
}

.link-row a:hover {
  background: rgba(129, 140, 248, 0.35);
  transform: translateY(-1px);
}

h3 { color: #f1f5f9 !important; }
</style>
        """,
        unsafe_allow_html=True,
    )


def _web_search_links(title: str, company: str, location: str | None):
    """Open web searches on major boards (opens in browser)."""
    loc = (location or "India").strip()
    role_co = f"{title} {company}".strip()
    q_jobs = quote_plus(f"{title} {company} jobs")
    return [
        ("LinkedIn Jobs", f"https://www.linkedin.com/jobs/search/?keywords={quote_plus(role_co)}"),
        ("Naukri", f"https://www.naukri.com/job-listings?keywords={quote_plus(title + ' ' + company)}"),
        ("Indeed (IN)", f"https://in.indeed.com/jobs?q={quote_plus(title)}&l={quote_plus(loc)}"),
        ("Glassdoor", f"https://www.glassdoor.co.in/Job/jobs.htm?sc.keyword={quote_plus(title)}"),
        ("Google Jobs", f"https://www.google.com/search?q={q_jobs}&ibp=htl;jobs"),
    ]


def _file_download_button(label: str, path: str, key: str):
    if not path or not os.path.exists(path):
        st.caption(f"{label}: file not found")
        return
    with open(path, "rb") as f:
        st.download_button(
            label=label,
            data=f,
            file_name=os.path.basename(path),
            mime="application/pdf",
            key=key,
        )


def _parse_json_list(raw: str | None) -> list:
    if not raw:
        return []
    try:
        out = json.loads(raw)
        return out if isinstance(out, list) else []
    except json.JSONDecodeError:
        return []


def _job_card(
    job: Job,
    app: Application | None,
    *,
    expanded_default: bool = False,
    db=None,
):
    score = job.match_score if job.match_score is not None else 0
    status = job.status or "found"
    if status == "manual" and app and getattr(app, "status", None) == "ready":
        badge = '<span class="badge badge-ready">Ready to apply</span>'
    elif status == "applied":
        badge = '<span class="badge badge-applied">Emailed</span>'
    elif status == "skip":
        badge = '<span class="badge badge-skip">Below threshold</span>'
    else:
        badge = f'<span class="badge badge-ready">{status}</span>'

    title_html = f"""
<div class="job-shell">
  <div style="display:flex;justify-content:space-between;align-items:flex-start;gap:12px;flex-wrap:wrap;">
    <div>
      <div style="font-size:1.15rem;font-weight:700;color:#f8fafc;">{job.title}</div>
      <div style="color:rgba(226,232,240,0.75);font-size:0.95rem;margin-top:2px;">{job.company}</div>
    </div>
    <div>{badge}</div>
  </div>
  <div style="margin-top:10px;font-size:0.85rem;color:rgba(203,213,225,0.85);">
    Match <strong style="color:#a5b4fc">{score:.0f}</strong>
    &nbsp;·&nbsp; {job.location or "—"}
    &nbsp;·&nbsp; {job.source or "—"}
  </div>
</div>
"""
    st.markdown(title_html, unsafe_allow_html=True)

    with st.expander("Details, tailored files & web search", expanded=expanded_default):
        c1, c2 = st.columns([1.2, 1])
        with c1:
            st.markdown("**Listing**")
            if job.url:
                st.link_button("Original job link", job.url, use_container_width=True)
            if job.apply_url and job.apply_url != job.url:
                st.link_button("Apply / portal", job.apply_url, use_container_width=True)
            if job.apply_email:
                st.caption(f"Apply email: {job.apply_email}")
            st.caption(f"Found: {job.found_date}")
            if job.match_score_before is not None:
                st.caption(f"Match before → after: {job.match_score_before:.0f} → {score:.0f}")

        with c2:
            st.markdown("**Search this role on the web**")
            links = _web_search_links(job.title, job.company, job.location)
            cols = st.columns(3)
            for i, (name, url) in enumerate(links):
                with cols[i % 3]:
                    st.link_button(name, url, use_container_width=True)

        kw = _parse_json_list(job.keywords_added_json)
        gap = _parse_json_list(job.skills_gap_json)
        rec = _parse_json_list(job.recommendations_json)
        if kw:
            st.markdown("**Keywords emphasized**")
            st.caption(", ".join(kw[:24]) + ("…" if len(kw) > 24 else ""))
        if gap:
            st.markdown("**Skills gap**")
            st.caption(", ".join(gap[:16]))
        if rec:
            st.markdown("**AI suggestions**")
            for r in rec[:8]:
                st.write(f"- {r}")

        st.markdown("**Job description (excerpt)**")
        jd = (job.jd_text or "")[:3500]
        st.text_area("JD", jd + ("…" if job.jd_text and len(job.jd_text) > 3500 else ""), height=160, disabled=True, label_visibility="collapsed", key=f"jd_{job.id}")

        if app:
            st.markdown("**Tailored downloads**")
            dc1, dc2 = st.columns(2)
            with dc1:
                _file_download_button("Tailored resume (PDF)", app.resume_path, key=f"dl_r_{job.id}")
            with dc2:
                _file_download_button("Cover letter (PDF)", app.cover_letter_path, key=f"dl_c_{job.id}")
            if app.method == "dashboard":
                st.success("Auto-apply is off — use the buttons above and apply on the board or company site.")
        else:
            st.info("No tailored PDFs for this row (usually below match threshold).")

        if db is not None:
            st.markdown("**Your tracking**")
            u1, u2 = st.columns([2, 1])
            with u1:
                opts = ["found", "applied", "manual", "skip"]
                cur = job.status if job.status in opts else "found"
                new_status = st.selectbox(
                    "Status",
                    options=opts,
                    index=opts.index(cur),
                    key=f"status_{job.id}",
                    label_visibility="collapsed",
                )
            with u2:
                if st.button("Save", key=f"save_{job.id}"):
                    job.status = new_status
                    db.commit()
                    st.success("Saved.")


def main():
    st.set_page_config(
        page_title="Job Command Center",
        layout="wide",
        initial_sidebar_state="expanded",
    )

    with st.sidebar:
        st.header("Filters")
        st.caption("Leave **Status** empty to show **all** jobs (recommended).")
        status_filter = st.multiselect(
            "Status (optional)",
            options=["found", "applied", "manual", "skip"],
            default=[],
            help="If you pick statuses here, jobs with other statuses are hidden — often why the list looks empty.",
        )
        company_filter = st.text_input("Company contains", value="")
        source_filter = st.text_input("Source contains", value="")

    _inject_styles()

    init_db()
    db = SessionLocal()

    try:
        jobs_in_db = db.query(Job).count()

        q = db.query(Job).order_by(Job.found_date.desc())
        if status_filter:
            q = q.filter(Job.status.in_(status_filter))
        if source_filter.strip():
            q = q.filter(Job.source.ilike(f"%{source_filter.strip()}%"))
        if company_filter.strip():
            q = q.filter(Job.company.ilike(f"%{company_filter.strip()}%"))
        all_jobs = q.limit(500).all()

        recommended = [
            j
            for j in all_jobs
            if j.status in ("manual", "applied")
            and (j.match_score or 0) >= _threshold
        ]
        skipped = [j for j in all_jobs if j.status == "skip"]
        other = [j for j in all_jobs if j not in recommended and j not in skipped]

        st.markdown(
            """
<div class="hero-wrap">
  <div class="hero-card">
    <h1 class="hero-title">Job Command Center</h1>
    <p class="hero-sub">Recommended roles, tailored PDFs, and one-click searches on LinkedIn, Naukri, Indeed & more — automatic email apply only if you enable it in <code>.env</code>.</p>
  </div>
</div>
            """,
            unsafe_allow_html=True,
        )

        if jobs_in_db == 0:
            st.error(
                "**No jobs in the database yet.** After starting Ollama, run: "
                "`cd` into this project → `source .venv/bin/activate` → `python main.py`"
            )
        elif len(all_jobs) == 0 and (status_filter or company_filter.strip() or source_filter.strip()):
            st.warning(
                "Filters hide every job. Clear **Status** (show all) or loosen company/source filters. "
                f"Database actually has **{jobs_in_db}** job(s)."
            )

        m1, m2, m3, m4 = st.columns(4)
        with m1:
            st.markdown(
                f'<div class="metric-pill"><strong>{len(recommended)}</strong><span>Apply queue</span></div>',
                unsafe_allow_html=True,
            )
        with m2:
            st.markdown(
                f'<div class="metric-pill"><strong>{len(skipped)}</strong><span>Below threshold</span></div>',
                unsafe_allow_html=True,
            )
        with m3:
            st.markdown(
                f'<div class="metric-pill"><strong>{len(all_jobs)}</strong><span>Shown (after filters)</span></div>',
                unsafe_allow_html=True,
            )
            if jobs_in_db != len(all_jobs):
                st.caption(f"{jobs_in_db} jobs stored total")
        with m4:
            st.markdown(
                f'<div class="metric-pill"><strong>{_threshold}</strong><span>Match threshold</span></div>',
                unsafe_allow_html=True,
            )

        tab_q, tab_all, tab_skip = st.tabs(
            ["Apply queue", "All jobs", "Below threshold"]
        )

        def apps_by_job():
            out = {}
            for a in db.query(Application).all():
                out[a.job_id] = a
            return out

        apps_map = apps_by_job()

        with tab_q:
            st.caption("Jobs that meet your match score — tailored resume & cover letter PDFs when generation succeeded.")
            if not recommended:
                st.warning("No jobs in the queue yet. Run `python main.py` after starting Ollama.")
            for job in recommended:
                _job_card(job, apps_map.get(job.id), expanded_default=False, db=db)

        with tab_all:
            st.caption("Everything stored locally.")
            if not all_jobs:
                st.info("No jobs yet.")
            for job in all_jobs:
                _job_card(job, apps_map.get(job.id), expanded_default=False, db=db)

        with tab_skip:
            st.caption(f"Match score under {_threshold} or blocklisted — no tailored PDFs generated.")
            if not skipped:
                st.info("No skipped rows.")
            for job in skipped:
                _job_card(job, None, expanded_default=False, db=db)

            if other:
                st.markdown("---")
                st.caption("Other statuses (e.g. legacy `found` without materials)")
                for job in other:
                    _job_card(job, apps_map.get(job.id), expanded_default=False, db=db)

    finally:
        db.close()


if __name__ == "__main__":
    main()
