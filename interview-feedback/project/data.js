// Sample data modeled on the PRD's schema + the Tilda Research example from the screenshots
window.DATA = {
  user: { initials: "YK", name: "You" },

  stats: {
    total: 21,
    avg_score: 62,
    improving: "+8",
    weakest_area: "Product case",
  },

  interviews: [
    {
      id: "int_9f2",
      role: "Product Manager",
      company: "Tilda Research",
      seniority: "Senior",
      date: "Apr 18, 2026",
      dateRel: "today",
      duration: 2520, // 42 min
      score: 55,
      label: "needs",
      questions: 8,
      status: "complete",
      talkRatio: 0.63,
      signals: { clarity: 62, structure: 48, specificity: 58, confidence: 71, conciseness: 44 },
      strengths: [
        "Hands-on experience with AI tools in past PM roles connected naturally to Tilda's direction.",
        "Personal story about clinical trial reduction demonstrated genuine mission fit.",
        "Reached out to Tilda team on LinkedIn — signals initiative and real curiosity."
      ],
      gaps: [
        "Answers often lacked a clean problem → action → outcome structure.",
        "Missing quantitative results across resume questions — 'significantly' is not a metric.",
        "Low confidence on 3 of 8 questions due to filler words and false starts."
      ],
      improvementPlan: [
        { title: "Rehearse STAR structure for resume questions", detail: "Every resume answer should end on a quantified outcome. Drill this on 3 projects before your next round." },
        { title: "Clarify before solving on product cases", detail: "You jumped to solutions on 2 of 2 product cases. Spend 45–60 seconds clarifying user + goal first." },
        { title: "Tighten behavioural answers to 90s", detail: "Your 'why this company' answer ran 1:45 with several repeats. Trim the personal story to one beat." }
      ],
    },
    { id: "int_8d1", role: "Product Manager", company: "Highlevel", date: "Apr 14, 2026", duration: 1380, score: 45, label: "needs", questions: 1, status: "complete" },
    { id: "int_7a3", role: "PM", company: "Cred", date: "Apr 11, 2026", duration: 300, score: 32, label: "weak", questions: 4, status: "complete" },
    { id: "int_6b2", role: "Growth PM", company: "Shopflo", date: "Apr 11, 2026", duration: 420, score: 38, label: "weak", questions: 7, status: "complete" },
    { id: "int_5e9", role: "Senior PM", company: "Rippling", date: "Apr 06, 2026", duration: 2700, score: 71, label: "good", questions: 9, status: "complete" },
    { id: "int_4c4", role: "PM II", company: "Notion", date: "Apr 02, 2026", duration: 2100, score: 64, label: "good", questions: 7, status: "complete" },
    { id: "int_3k2", role: "Product Manager", company: "Linear", date: "Mar 28, 2026", duration: 1980, score: 58, label: "needs", questions: 6, status: "complete" },
  ],

  // Companies you're actively interviewing at — rounds stitched together
  companies: [
    {
      id: "tilda",
      name: "Tilda Research",
      role: "Senior Product Manager",
      stage: "Mid-stage Series B · Bangalore",
      status: "active",
      nextRound: { label: "Round 3 · Case + cross-functional", when: "Tue, Apr 22 · 10:00am", with: "VP Product + 2 PMs" },
      rounds: [
        { n: 1, id: "int_t1", title: "Recruiter + hiring manager", date: "Apr 10, 2026", duration: 1800, label: "good", interviewer: "Priya (HM)", type: "Behavioural" },
        { n: 2, id: "int_9f2", title: "Product case + resume deep-dive", date: "Apr 17, 2026", duration: 2520, label: "needs", interviewer: "Marcus (Staff PM)", type: "Mixed" },
        { n: 3, id: null, title: "Final: case + cross-functional", date: "Apr 22, 2026", duration: 0, label: "upcoming", interviewer: "VP Product + 2 PMs", type: "Case" },
      ],
      // Patterns that appear across rounds 1 + 2
      consistency: {
        themes: [
          { kind: "gap", title: "Jumping to solutions on product cases", note: "Flagged in R2 — but also surfaced briefly in R1 when Priya asked about prioritisation. Expect VP to probe this in R3.", rounds: [1, 2] },
          { kind: "gap", title: "Answers lack quantified outcomes", note: "R1 used 'significantly better'; R2 used 'much faster'. Marcus explicitly asked 'by how much?' twice.", rounds: [1, 2] },
          { kind: "strength", title: "Clear mission fit comes through", note: "Tilda appears genuinely interesting to you — R1 and R2 both landed strong on 'why this company'.", rounds: [1, 2] },
          { kind: "strength", title: "Confident on AI tooling questions", note: "Your hands-on experience reads well. Keep leaning on concrete product anecdotes.", rounds: [1, 2] },
          { kind: "watch", title: "You contradicted yourself on team size", note: "Told Priya the Kiwi team was 'around 8'; told Marcus 'about 12'. Pick one number — R3 panel will compare notes.", rounds: [1, 2] },
        ],
        expectedQuestions: [
          { q: "Walk us through how you'd prioritise the next quarter for Tilda's clinical trials product.", why: "VP almost always opens with strategy — and your case structure is the weakest thread." },
          { q: "Tell me about a time you disagreed with an engineering lead.", why: "Cross-functional panel; they haven't probed conflict yet." },
          { q: "What's a metric you'd kill, and what would you replace it with?", why: "Marcus flagged your metrics instinct as underdeveloped in R2." },
          { q: "What do you want to know from me?", why: "Your R1 + R2 questions were generic. This is the round to ask about strategy and what 'good' looks like in 90 days." },
        ],
      },
    },
    {
      id: "rippling",
      name: "Rippling",
      role: "Senior PM",
      status: "active",
      nextRound: { label: "Awaiting feedback", when: "R1 completed Apr 06", with: "—" },
      rounds: [
        { n: 1, id: "int_5e9", title: "Phone screen", date: "Apr 06, 2026", duration: 2700, label: "good", interviewer: "Jay (Recruiter)", type: "Behavioural" },
      ],
      consistency: null,
    },
    {
      id: "notion",
      name: "Notion",
      role: "PM II",
      status: "paused",
      nextRound: null,
      rounds: [
        { n: 1, id: "int_4c4", title: "Hiring manager", date: "Apr 02, 2026", duration: 2100, label: "good", interviewer: "—", type: "Behavioural" },
      ],
      consistency: null,
    },
  ],

  // 8 questions for the Tilda interview
  questions: [
    {
      id: "q1",
      index: 1,
      text: "Why did you leave your last job, and what have you been doing since then?",
      type: "general",
      typeLabel: "General",
      score: 50, label: "needs",
      start: 45, end: 228,
      transcript: [
        { speaker: "interviewer", text: "So to start — why did you leave your last job, and what have you been doing since?" },
        { speaker: "candidate", text: "So, after Kiwi, I, um, took a break for a few months. Mostly because the team I joined was going through a restructure and the PM role I was hired for kind of dissolved. Since then I've been doing some freelance work, mostly advisory, and also working on a side project around AI evals." },
        { speaker: "interviewer", text: "Got it. What kind of advisory?" },
        { speaker: "candidate", text: "Mostly early-stage fintech. Helping them think through their onboarding flows." },
      ],
      good: [
        "Acknowledged the restructure candidly without blame.",
        "Bridged the gap with concrete work — freelance + side project — not a vague 'I've been learning'.",
      ],
      bad: [
        "Didn't name the side project or what you shipped — a missed chance to turn a weak moment into a signal.",
        "Filler words ('so', 'um', 'kind of') clustered in the first 15 seconds, setting a hesitant tone.",
      ],
      rewrite: "I left Kiwi after a restructure dissolved the PM role I was hired for. Since then I've done two things: advised three early-stage fintech teams on their onboarding — one of them saw activation jump from 41% to 56% — and I've been building an AI eval tool called LoopCheck, which now has 200 weekly active users. Both gave me a sharper sense of what kind of PM problem I want to work on next, and Tilda fits that cleanly.",
      subscores: { clarity: 55, structure: 42, specificity: 40, confidence: 48, conciseness: 65 },
    },
    {
      id: "q2",
      index: 2,
      text: "Why are you interested in working for Tilda Research?",
      type: "behavioural",
      typeLabel: "Behavioural",
      score: 65, label: "good",
      start: 245, end: 355,
      transcript: [
        { speaker: "interviewer", text: "And what's got you interested in working for Tilda Research?" },
        { speaker: "candidate", text: "So, after, after, after Kiwi, right. I worked on, I worked on my product. I called it Actions. But then I realized I needed to be very picky about where I work next when I came across Tilda Research. Right. So that is when. So I think one thing that hit me, I think was, I was 15 years old, my grandfather was diagnosed with lung cancer. That was pretty hard on us for, from our family's point of view." },
        { speaker: "interviewer", text: "Oh, yeah." },
        { speaker: "candidate", text: "Yeah, so that. And then when I came across Tilda Research, I was like, you guys are working towards solving for clinical trials, if. So that is when I realized if, if, because, and, and like you guys work with them. If, so that is when I realized solving 70% of clinical time for clinical trials. That would mean key. A life saving drug. A life saving, yeah. And then I reached out to a few people on LinkedIn just to get a sense of the culture." }
      ],
      good: [
        "Personal grandfather story created a real emotional anchor for the mission fit.",
        "Mentioned Tilda's specific 70% reduction claim — evidence of actual research.",
        "Reaching out to team members on LinkedIn signals initiative beyond the application.",
      ],
      bad: [
        "Severe fluency breakdown — 'after, after, after' at the opening undercuts the entire answer.",
        "No mention of a specific Tilda product or strategic direction beyond 'clinical trials'.",
        "Ran 1:50 — 25s over the 90s behavioural target, with several filler loops.",
      ],
      rewrite: "Two things. First — Tilda's mission is personal. My grandfather died of lung cancer when I was 15, and the idea of cutting clinical trial time by 70% is, frankly, the kind of work I want my decade of PM craft to go into. Second — I reached out to three people on your team on LinkedIn before applying, and every conversation came back to the same thing: you're building quickly but carefully. That balance is rare, and it's where I do my best work.",
      subscores: { clarity: 48, structure: 55, specificity: 72, confidence: 52, conciseness: 40 },
    },
    {
      id: "q3",
      index: 3,
      text: "Have you used AI tools like Claude or ChatGPT in product management roles?",
      type: "resume",
      typeLabel: "Resume",
      score: 68, label: "good",
      start: 380, end: 520,
      transcript: [
        { speaker: "interviewer", text: "Have you used AI tools — Claude, ChatGPT — in your PM work?" },
        { speaker: "candidate", text: "Yeah, all the time. I mostly use Claude for writing PRDs and Cursor for building prototypes. On my last team I built an internal assistant that turned support tickets into bug reports — it cut triage time roughly in half." }
      ],
      good: [
        "Concrete tools mentioned (Claude, Cursor) not just 'AI tools'.",
        "Actual built artifact with a measured outcome — cut triage time by ~50%.",
        "Answer was tight — under 40 seconds.",
      ],
      bad: [
        "'Roughly in half' is softer than it needs to be — if you measured it, name the number.",
        "No mention of what made the assistant good vs. a naive wrapper — lost a chance to show taste.",
      ],
      rewrite: "Constantly. Claude for spec and PRD drafting, Cursor for prototyping. Most relevant example — at Kiwi I built an internal tool that turned support tickets into triage-ready bug reports. It dropped median triage time from 22 minutes to 9 and caught one pricing bug that was losing us ~$4K a day. The trick was not the LLM — it was the schema I wrote so the output was always actionable.",
      subscores: { clarity: 75, structure: 72, specificity: 58, confidence: 70, conciseness: 78 },
    },
    {
      id: "q4",
      index: 4,
      text: "How do you collaborate with engineering teams and manage sprints effectively?",
      type: "resume",
      typeLabel: "Resume",
      score: 45, label: "needs",
      start: 540, end: 730,
      transcript: [
        { speaker: "interviewer", text: "How do you collaborate with engineering and manage sprints?" },
        { speaker: "candidate", text: "So we do two-week sprints. I write tickets in Linear, we have standups every day, and I try to make sure the engineers are unblocked. Usually I do sprint planning on Monday and a retro on Friday. I also do 1:1s with the engineering lead." }
      ],
      good: [
        "Covered the mechanics — sprint cadence, tooling, rituals.",
      ],
      bad: [
        "Process description, not a story. No specific situation, no decision, no outcome.",
        "'Make sure engineers are unblocked' is a platitude — what did you actually do?",
        "No mention of a hard call you made with engineering — tradeoffs are the real signal here.",
      ],
      rewrite: "Tactically — two-week sprints in Linear, Monday planning, Friday retro. More interesting is how I handle tradeoffs: last quarter our staff eng wanted to migrate our billing service before a launch; I pushed back and we shipped the launch first, then did the migration. I was wrong twice and right once — happy to walk through any of those. The thing I've learned is engineers trust PMs who can be specific about risk, not PMs who are nice.",
      subscores: { clarity: 58, structure: 40, specificity: 32, confidence: 52, conciseness: 55 },
    },
    {
      id: "q5",
      index: 5,
      text: "Can you describe your experience with building and designing MVPs?",
      type: "resume",
      typeLabel: "Resume",
      score: 42, label: "weak",
      start: 750, end: 990,
      transcript: [
        { speaker: "interviewer", text: "Tell me about building and designing MVPs." },
        { speaker: "candidate", text: "Yeah so I've built a few. At Kiwi I built an MVP for the merchant dashboard, and before that at Actions I built basically the whole product from scratch. I tend to ship quickly, then iterate based on feedback." }
      ],
      good: [
        "Two concrete projects surfaced — good starting point.",
      ],
      bad: [
        "Pure name-drop — no scope, no user, no metric, no decision.",
        "'Ship fast, iterate' is the most common PM cliché. Strong candidates have a specific philosophy.",
        "Answer was 18 seconds — shorter than the question deserved.",
      ],
      rewrite: "Pick one — the Kiwi merchant dashboard MVP. The problem: merchants were churning in their first 14 days because they couldn't find their payout history. Instead of building a full dashboard, I shipped a single-screen MVP — three numbers and a CSV export. It took 4 days, cut week-1 churn from 31% to 19%, and told us payouts were the whole job to be done. We built the full dashboard around that insight over the next quarter.",
      subscores: { clarity: 52, structure: 35, specificity: 28, confidence: 58, conciseness: 48 },
    },
    {
      id: "q6",
      index: 6,
      text: "What is your superpower that you could bring to our team in this role?",
      type: "behavioural",
      typeLabel: "Behavioural",
      score: 54, label: "needs",
      start: 1010, end: 1160,
      transcript: [
        { speaker: "interviewer", text: "What's the superpower you'd bring to this team?" },
        { speaker: "candidate", text: "I think my superpower is that I'm very user-obsessed. I do a lot of user research, I talk to users every week. I also think I'm good at communication across teams." },
      ],
      good: [
        "Named a clear trait and tied it to a habit (weekly user conversations).",
      ],
      bad: [
        "'User-obsessed' is the single most common self-described PM superpower.",
        "No story, no evidence of impact — the interviewer has no way to believe the claim.",
        "Listed two things; 'superpower' implies one — pick.",
      ],
      rewrite: "Turning messy customer input into specs engineers actually want to build. Concrete example — at Kiwi, our support inbox was the most under-used signal in the company. I ran a 4-week study where I personally tagged 600 tickets, clustered them into 9 patterns, and turned 3 of those into shipped work that moved retention by 6 points. That's the shape of the work — listening at scale, then making it actionable. I'd do the same thing in week one at Tilda.",
      subscores: { clarity: 60, structure: 50, specificity: 38, confidence: 64, conciseness: 58 },
    },
    {
      id: "q7",
      index: 7,
      text: "How would you improve Tilda's current clinical trial matching product?",
      type: "product_case",
      typeLabel: "Product case",
      score: 52, label: "needs",
      start: 1180, end: 1540,
      transcript: [
        { speaker: "interviewer", text: "If you were dropped in tomorrow — how would you improve our clinical trial matching product?" },
        { speaker: "candidate", text: "Okay so I would probably start by making the search faster, and maybe adding filters for location. I think also the UI could be simpler. And maybe some kind of notification when a new trial opens up that matches you." },
      ],
      good: [
        "Generated multiple ideas — search speed, filters, notifications.",
      ],
      bad: [
        "Jumped straight to solutions with zero clarifying questions — the textbook product-case failure mode.",
        "No user segment defined. Are we improving for patients? Oncologists? Trial coordinators?",
        "No prioritisation — four ideas, no framework, no reasoning for why any of them matter.",
        "No success metric for any proposed change.",
      ],
      rewrite: "Before I pick a direction — two clarifying questions. Who are we improving for: patients searching, oncologists referring, or trial coordinators matching? And what's the current primary pain — low match quality, low response rate, or drop-off during enrollment? Assuming patients and low match quality — I'd focus on eligibility transparency. Today patients apply blind; many are rejected after hours of paperwork. I'd prototype an eligibility pre-check that shows likelihood before applying. Success metric: rejected-applications / total-applications. Guardrail: we don't want to over-filter promising candidates.",
      subscores: { clarity: 55, structure: 30, specificity: 42, confidence: 60, conciseness: 58 },
    },
    {
      id: "q8",
      index: 8,
      text: "Do you have any questions for us?",
      type: "candidate_questions",
      typeLabel: "Your questions",
      score: 58, label: "needs",
      start: 1600, end: 1780,
      transcript: [
        { speaker: "interviewer", text: "Anything you want to ask us?" },
        { speaker: "candidate", text: "Yeah — what does a typical day look like on the team? And what tools do you use?" },
      ],
      good: [
        "Asked questions — many candidates don't, and that's a red flag.",
      ],
      bad: [
        "Both questions are generic — could be asked of any company.",
        "'What tools do you use?' leaves value on the table — signals low research depth.",
        "No question about strategy, team challenges, or what 'good' looks like in the role.",
      ],
      rewrite: "Three, if you'll indulge me. One — what's the biggest bet Tilda has on the roadmap in the next 6 months that you're least sure about? Two — you've published the 70% trial-time figure; what's the number inside the team that nobody outside knows about? Three — what would the first PM you hired six months ago tell me about the first 90 days that isn't in the job description?",
      subscores: { clarity: 68, structure: 60, specificity: 48, confidence: 70, conciseness: 72 },
    },
  ],

  progressTrend: [
    { date: "Mar 10", score: 38 },
    { date: "Mar 18", score: 44 },
    { date: "Mar 28", score: 58 },
    { date: "Apr 02", score: 64 },
    { date: "Apr 06", score: 71 },
    { date: "Apr 11", score: 38 },
    { date: "Apr 14", score: 45 },
    { date: "Apr 18", score: 55 },
  ],

  typeBreakdown: [
    { type: "Resume", score: 58, count: 24, trend: "+4" },
    { type: "Behavioural", score: 66, count: 18, trend: "+11" },
    { type: "Product case", score: 48, count: 12, trend: "-2" },
    { type: "Your questions", score: 55, count: 8, trend: "+6" },
  ],
};

// Shared helpers
window.fmtDuration = function(sec) {
  const m = Math.floor(sec / 60);
  const s = Math.floor(sec % 60);
  return `${m}:${String(s).padStart(2, "0")}`;
};
window.fmtMin = function(sec) {
  return Math.round(sec / 60) + " min";
};
window.labelColorClass = function(label) {
  return { strong: "dial-strong", good: "dial-good", needs: "dial-needs", weak: "dial-weak" }[label] || "dial-needs";
};
window.labelBadgeClass = function(label) {
  return { strong: "badge-strong", good: "badge-good", needs: "badge-needs", weak: "badge-weak" }[label] || "badge-neutral";
};
window.labelText = function(label) {
  return { strong: "Strong", good: "Good", needs: "Needs work", weak: "Weak" }[label] || "—";
};
