---
title: Demo Screen Flows & UX Wireframes
date: 2026-04-12
tags: [demo, ux, wireframes, interaction, hackathon]
status: active
---

# Demo Screen Flows: Visual & Interaction Guide

> [!info]
> This document provides wireframe descriptions, state flows, and interaction sequences for the hackathon demo. Use these to prepare live demo or animated screenshots.

---

## Screen 1: Landing / Empty State

### Purpose
Establish context. Show "your AI knows about you" immediately.

### Layout Description
```
┌─────────────────────────────────────────────────────────┐
│ [Logo]  TrueTechHack                          [Menu] [?] │  ← Header
├─────────────────────────────────────────────────────────┤
│ SIDEBAR                 │  MAIN CHAT AREA              │
│ ┌───────────────────┐   │  ┌──────────────────────────┐ │
│ │ Your Profile      │   │  │ "Hi George! 👋           │ │
│ │ ─────────────────│   │  │                          │ │
│ │ 📋 Role:         │   │  │ Your AI is ready to help:│ │
│ │    Product PM    │   │  │                          │ │
│ │ 🎯 Interests:    │   │  │ 🧠 I remember you       │ │
│ │    • AI/ML       │   │  │ 📚 I read your docs     │ │
│ │    • Product     │   │  │ 🌐 I search the web    │ │
│ │ 📚 Recent Docs:  │   │  │                          │ │
│ │    Q4 Roadmap    │   │  │ What's on your mind?    │ │
│ │    Budget 2026   │   │  │                          │ │
│ │                  │   │  │ [Type or upload...]      │ │
│ │ [Edit Profile]   │   │  │                          │ │
│ └───────────────────┘   │  │  [Attach] [Microphone] │ │
│                        │  └──────────────────────────┘ │
└─────────────────────────────────────────────────────────┘
```

### Key Elements
- **Profile Badge:** Shows what the AI knows about the user
- **Recent Docs:** Quick reference to uploaded files
- **Chat Input:** Single field for text, files, or voice
- **Tone:** Welcoming, not overwhelming

### State Transitions
- User types → Chat input activates
- User uploads file → File preview appears in sidebar
- User clicks profile → Can edit personalization

---

## Screen 2: Memory in Action (Moment 1)

### Scenario
User asks: *"How should I present the roadmap?"*
AI responds with personalized context.

### Interaction Flow
```
USER INPUT:
┌─────────────────────────────────────────────────────────┐
│ How should I present the roadmap to investors?          │
└─────────────────────────────────────────────────────────┘
                            ↓
              [AI Processing - Show spinner]
                            ↓
AI RESPONSE with Memory Badge:
┌─────────────────────────────────────────────────────────┐
│ ┌─ 🧠 Based on your profile (Product PM, TechCorp):  ─┐ │
│ │                                                      │ │
│ │ Since you're presenting to investors, focus on:     │ │
│ │ 1. Market opportunity (AI/ML growth you care about) │ │
│ │ 2. Competitive differentiation                      │ │
│ │ 3. Unit economics (budget-conscious investor type) │ │
│ │                                                      │ │
│ │ Structure: Problem → Solution → Proof → Ask         │ │
│ │ Tone: Data-driven (matches your style)              │ │
│ │                                                      │ │
│ │ [See my assumptions] [Refine my profile]            │ │
│ └──────────────────────────────────────────────────────┘ │
└─────────────────────────────────────────────────────────┘
```

### Design Notes
- **Memory Badge** (top left of response):
  - Shows *why* this answer is personalized
  - Transparent: judges see "oh, it's using memory"
  - Clickable: users can adjust what the AI remembers
- **Assumptions Callout:**
  - Builds trust ("here's what I know about you")
  - Low friction edit

### Demo Script for Presenter
> "Notice the memory badge. The AI didn't just give generic advice—it remembered I'm a PM, that I work in AI/ML, and that I care about economics. That's the difference: *personalization without setup*."

---

## Screen 3: RAG in Action (Moment 2)

### Scenario
User uploads Q4 Roadmap PDF. Asks question. AI retrieves specific data.

### Interaction Flow - Part A: Upload

```
USER ACTION: Drag/drop document

┌─────────────────────────────────────────────────────────┐
│ SIDEBAR                 │ MAIN CHAT AREA              │
│                         │                              │
│ 📚 Your Documents       │  📄 Q4_Roadmap.pdf           │
│ ┌───────────────────┐   │  ✓ Indexed (2.3 MB)         │
│ │ Q4_Roadmap.pdf    │   │                              │
│ │ ✓ Indexed         │   │  Processing:                 │
│ │ (extracting...)   │   │  • 37 pages                  │
│ │                   │   │  • Key sections identified   │
│ │ [Q4 Roadmap]      │   │  • Ready for Q&A             │
│ │ [view details]    │   │                              │
│ │                   │   │  Ask anything about this doc:│
│ │ Budget_2026.xlsx  │   │  [Q&A input field]           │
│ │ (Pending...)      │   │                              │
│ │                   │   │                              │
│ └───────────────────┘   │                              │
└─────────────────────────────────────────────────────────┘
```

### Interaction Flow - Part B: Question & Answer

```
USER INPUT:
┌─────────────────────────────────────────────────────────┐
│ What are the top 3 risks to our roadmap?                │
└─────────────────────────────────────────────────────────┘
                            ↓
              [AI Processing + RAG - Show spinner]
                 "Retrieving from Q4_Roadmap.pdf"
                            ↓
AI RESPONSE with Citations:
┌─────────────────────────────────────────────────────────┐
│ 📚 From Q4_Roadmap.pdf (Sections 2.3, 4.1, 5.2):       │
│                                                          │
│ 1️⃣ Resource Constraints                                │
│    "Team capacity for ML pipeline (p. 23)" is the      │
│    biggest blocker. Current staffing is 3 engineers    │
│    for 5 parallel features.                            │
│    → [View quote]                                       │
│                                                          │
│ 2️⃣ Third-party API Dependencies                        │
│    "Stripe integration timeline uncertain" (p. 45).    │
│    ETA depends on their Q4 roadmap.                    │
│    → [View quote]                                       │
│                                                          │
│ 3️⃣ Market Validation                                    │
│    "User feedback on feature X pending" (p. 67).       │
│    Beta cohort scheduled for late Q4.                  │
│    → [View quote]                                       │
│                                                          │
│ Related: Budget constraints also mentioned (see Q2)    │
│                                                          │
│ [Ask follow-up] [View full document]                   │
└─────────────────────────────────────────────────────────┘
```

### Design Notes
- **Document Badge:** Shows source clearly
- **Page Citations:** Builds credibility ("I'm not hallucinating")
- **Quote Callouts:** Users see evidence, not just synthesis
- **Follow-up CTA:** Low friction to drill deeper
- **Related Suggestions:** AI finds context across document

### Demo Script for Presenter
> "I uploaded the roadmap. Now I ask a question. Notice: the AI pulls exact quotes from the document. It's not summarizing from memory—it's retrieving specific data. No copy-paste needed. That's RAG done right."

---

## Screen 4: Web Search in Action (Moment 3)

### Scenario
User asks a real-time question. AI searches the web and returns fresh data.

### Interaction Flow

```
USER INPUT:
┌─────────────────────────────────────────────────────────┐
│ What are latest AI pricing benchmarks for April 2026?   │
└─────────────────────────────────────────────────────────┘
                            ↓
        [Web Search Initiated - Show loading state]
┌─────────────────────────────────────────────────────────┐
│ CHAT                                                     │
│ ┌─────────────────────────────────────────────────────┐ │
│ │ 🌐 Searching: "AI pricing benchmarks April 2026"  │ │
│ │                                                    │ │
│ │ ⏳ Fetching from: OpenAI, Anthropic, others...   │ │
│ │ (Estimated: 2-3 sec)                              │ │
│ │                                                    │ │
│ │ [Cancel search]                                    │ │
│ └─────────────────────────────────────────────────────┘ │
└─────────────────────────────────────────────────────────┘
                            ↓
              [Search complete - Compose response]
                            ↓
AI RESPONSE with Live Data:
┌─────────────────────────────────────────────────────────┐
│ 🌐 Latest Data (April 2026):                            │
│                                                          │
│ **OpenAI GPT-5** (Updated Apr 15, 2026)                │
│ • Input: $0.015 / 1K tokens                            │
│ • Output: $0.06 / 1K tokens                            │
│ • Speed: 1.2x faster than GPT-4                        │
│ Source: openai.com/pricing ↗                          │
│                                                          │
│ **Anthropic Claude 4** (Updated Apr 10, 2026)         │
│ • Input: $0.008 / 1K tokens                           │
│ • Output: $0.024 / 1K tokens                          │
│ • Latency: 45ms avg                                   │
│ Source: claude.ai/pricing ↗                          │
│                                                          │
│ **Comparison Insight:**                                │
│ Claude is 47% cheaper for typical workloads, but       │
│ GPT-5 has better latency. Your choice depends on       │
│ whether you're cost-optimized or latency-critical.     │
│                                                          │
│ Last updated: 12 min ago                               │
│ [Refresh] [See full sources]                           │
└─────────────────────────────────────────────────────────┘
```

### Design Notes
- **Search Indicator:** Users know the AI is live-fetching
- **Source Attribution:** Links to original data (transparency)
- **Freshness Badge:** "12 min ago" shows real-time value
- **Synthesis:** AI doesn't just list facts; it contextualizes them
- **Refresh CTA:** Users can re-fetch if needed

### Demo Script for Presenter
> "ChatGPT can't do this—its training data is months old. We search the web in real-time, right in the chat. You get current data, synthesized and cited. This is how AI should handle freshness."

---

## Screen 5: Model Switching (Moment 4)

### Scenario
User switches AI models mid-conversation. Same context, different engine.

### Interaction Flow

```
CURRENT STATE:
┌─────────────────────────────────────────────────────────┐
│ CHAT HEADER                                              │
│ Using: MWS GPT-4 | Budget: Standard | [Model Selector] │
└─────────────────────────────────────────────────────────┘

USER ACTION: Click Model Selector

DROPDOWN MENU:
┌─────────────────────────────────────────────────────────┐
│ 🎯 Select Model:                                         │
│                                                          │
│ ✓ MWS GPT-4 (Fast, Balanced) ← Current                 │
│   Latency: 1.2s | Cost: Standard                        │
│                                                          │
│ ○ Anthropic Claude 4 (Deep reasoning)                  │
│   Latency: 2.1s | Cost: Premium                        │
│                                                          │
│ ○ OpenAI GPT-5 (Latest)                                │
│   Latency: 1.8s | Cost: High                           │
│                                                          │
│ ○ Local Model (Privacy-first)                          │
│   Latency: 0.5s | Cost: None                           │
│                                                          │
│ [Compare models] [Learn more]                           │
└─────────────────────────────────────────────────────────┘

USER SELECTS: Claude 4

TRANSITION:
┌─────────────────────────────────────────────────────────┐
│ Switched to Anthropic Claude 4                           │
│ (Conversation history preserved)                         │
│                                                          │
│ Same question from memory...                            │
│ Claude's perspective:                                   │
│ [Claude re-answers previous question with its own take]│
└─────────────────────────────────────────────────────────┘
```

### Design Notes
- **Model Info:** Show latency & cost (enterprise users care)
- **Context Preserved:** User sees same conversation history
- **Side-by-side Comparison:** Same question, different model
- **Clear Labels:** Users understand trade-offs

### Demo Script for Presenter
> "See this? I can switch models anytime. The conversation stays intact. That's flexibility—you're not locked into one AI vendor. For enterprises, this is critical: you choose the best tool for each task."

---

## Screen 6: Memory Recall (Moment 5)

### Scenario
New conversation. User references something from 3 conversations ago. AI recalls it.

### Interaction Flow

```
NEW CONVERSATION (Later in same day or next day)

USER INPUT:
┌─────────────────────────────────────────────────────────┐
│ Remember when we discussed the embedding model         │
│ for the semantic search feature?                        │
└─────────────────────────────────────────────────────────┘
                            ↓
        [AI retrieves memory from conversation history]
                            ↓
AI RESPONSE with Memory Reference:
┌─────────────────────────────────────────────────────────┐
│ 🧠 Yes! From our conversation on Apr 9 (3 days ago):  │
│                                                          │
│ You were deciding between:                              │
│ • OpenAI embeddings (reliable, $0.02/1K tokens)        │
│ • Local embeddings (privacy, slower)                   │
│ • Voyage AI embeddings (new, 11% cheaper)              │
│                                                          │
│ You leaned toward OpenAI for reliability.               │
│                                                          │
│ Has that changed? Should we revisit Voyage AI?         │
│ [See conversation] [Load context]                       │
└─────────────────────────────────────────────────────────┘

USER FOLLOW-UP:
┌─────────────────────────────────────────────────────────┐
│ Yeah, let's reconsider. Show me a cost comparison       │
│ with the latest benchmarks.                             │
└─────────────────────────────────────────────────────────┘
                            ↓
AI RESPONSE (Context-Aware):
┌─────────────────────────────────────────────────────────┐
│ 🧠 Using context from your decision 3 days ago...      │
│ 🌐 Fetching latest embedding benchmarks...              │
│                                                          │
│ Updated Comparison (April 2026):                        │
│                                                          │
│ OpenAI embeddings-3-large                              │
│ • Cost: $0.02 / 1K tokens                              │
│ • Quality: 96.2% MTEB (unchanged)                      │
│ • Latency: 180ms                                       │
│                                                          │
│ Voyage AI                                              │
│ • Cost: $0.012 / 1K tokens (-40% vs. 3 days ago!)     │
│ • Quality: 95.8% MTEB (improving)                      │
│ • Latency: 165ms                                       │
│                                                          │
│ Local embeddings (Qdrant)                              │
│ • Cost: $0 (self-hosted)                               │
│ • Quality: 93.1% MTEB                                  │
│ • Latency: 80ms (fastest)                              │
│                                                          │
│ Recommendation: Voyage AI has caught up. For your      │
│ budget, the 40% savings now make it competitive.       │
│ [See full benchmarks] [Calculate ROI]                  │
└─────────────────────────────────────────────────────────┘
```

### Design Notes
- **Memory Citation:** References specific past conversation
- **Context Continuity:** User doesn't repeat themselves
- **Memory + Web Search:** Combines historical context with live data
- **Recommendation Engine:** AI gets smarter over time
- **Persistence:** Shows value of long-term relationship

### Demo Script for Presenter
> "This is where memory shines. Days later, in a different conversation, the AI recalls our embedding discussion. And it doesn't just remember—it gets fresh data and updates the recommendation. That's a collaborative partnership, not a stateless chat."

---

## State Design: Loading, Error, Success

### Loading States

**Generic Processing:**
```
┌─────────────────────────────────────────┐
│ 🔄 Thinking...                          │
│ (This usually takes 2-5 seconds)        │
└─────────────────────────────────────────┘
```

**RAG Retrieval:**
```
┌─────────────────────────────────────────┐
│ 📚 Retrieving from Q4_Roadmap.pdf...   │
│ (Searching 37 pages for relevant data) │
└─────────────────────────────────────────┘
```

**Web Search:**
```
┌─────────────────────────────────────────┐
│ 🌐 Searching: "AI pricing benchmarks"  │
│ (Fetching from 5+ sources...)          │
└─────────────────────────────────────────┘
```

**Memory Loading:**
```
┌─────────────────────────────────────────┐
│ 🧠 Checking your memory...              │
│ (Finding relevant context...)           │
└─────────────────────────────────────────┘
```

### Success States

- ✓ Response appears with sources
- ✓ Citation badges visible
- ✓ Follow-up CTAs available
- ✓ Memory/RAG/Web badges shown

### Error States

**Graceful Degradation:**
```
⚠️ Web search timed out.
Responding based on my training data + your documents.

[Sources: Q4_Roadmap.pdf (2 matches)]
[Retry web search]
```

**Missing Source:**
```
❌ I couldn't find that document.
Have you uploaded it? 

[Browse your documents] [Upload new file]
```

---

## Demo Checklist: Before Live Presentation

- [ ] All docs pre-uploaded and indexed
- [ ] Memory profile pre-populated with sample data
- [ ] Web search queries pre-tested (no API failures)
- [ ] Model switching tested (3+ models available)
- [ ] Loading states visible (don't skip to response)
- [ ] Citations clickable and accurate
- [ ] Sidebar updates smoothly
- [ ] Mobile responsive (if presenting on small screen)
- [ ] No console errors visible
- [ ] Backup video ready (in case of crashes)

---

## Presenter Notes: What to Emphasize

| Screen | Key Point |
|--------|-----------|
| Landing | "No setup required. The AI knows you immediately." |
| Memory | "Personalization without friction—that's the difference." |
| RAG | "Upload once. Reference forever. No copy-paste needed." |
| Web Search | "Real-time data, right in the chat. ChatGPT can't do this." |
| Model Switching | "You choose the tool. You're not locked in." |
| Memory Recall | "It remembers the conversation, not just facts. That's partnership." |

---

> [!warning]
> **Live Demo Risks:**
> 1. API timeouts → Have pre-recorded fallback
> 2. Data not indexed → Pre-index everything
> 3. Model unavailable → Test all models before demo
> 4. Network failure → Have offline slides
> 
> **Mitigation:** Practice 5+ times. Record backup video. Have screenshots of each state.

> [!info]
> **Presentation Tip:**
> Don't rush through screens. Let judges *see* the UI responding. 2-3 seconds per state. Pause after each demo moment and say: "Notice [X]."
