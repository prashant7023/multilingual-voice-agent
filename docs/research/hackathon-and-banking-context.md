# Research: the AUreka hackathon, AU products, phone-banking practice and regulation
Searched 11 December 2026. AU product pages blocked direct fetch, so product facts come from AU's llms.txt, search snippets and press coverage. UNVERIFIED marks anything without a source.

Verification notes: au.bank.in product pages returned 403 to direct fetch, so AU product facts come from AU's `llms.txt`, search snippets of AU pages, and press coverage. The HackerEarth "Themes" tab loads dynamically and I could not read it, so the UC list is not confirmed from a public source.

## 1. The hackathon

**Official pages (HackerEarth, organiser "AU Small Finance Bank Limited")**
- Hackathon page: https://www.hackerearth.com/community/challenges/hackathon/aureka-hackathon-by-au-bank/
- Round 1 assessment page, which carries the AUreka FAQ: https://www.hackerearth.com/community/challenges/competitive/aureka-find-the-insight-find-your-future/

**Timeline** (from the "AUreka Journey" infographic, https://uc.hackerearth.com/he-public-ap-south-1/tinymce/The%20AUreka%20Journey%20Infographic%20%282%29_936e6476.png, and page metadata)

| Stage | Dates |
|---|---|
| Registration | 23 Nov – 2 Dec 2026 |
| Online assessment (MCQ + coding) | 25 Nov – 2 Dec |
| Solution Design (idea phase) | 3 – 9 Dec |
| Solution Deployment & Submission (prototype) | 11 – 20 Dec |
| Virtual Presentation to evaluation panel | 22 Dec |
| Finalists and travel announcement | To be announced |
| Grand Finale, Jaipur | 28 – 30 Dec, mandatory for finalists |

- **Prototype deadline confirmed:** the page metadata gives the phase end as 2026-12-20T18:29Z, which I convert to 20 Dec 23:59 IST.
- **Finale date:** the infographic says 28–30 Dec; the FAQ says "tentatively on 28th December 2026 in Jaipur".
- **Finale activities:** live testing, prototype demo, jury pitch, team-wise jury Q&A. Travel and accommodation "may be facilitated" by AU.

**Rules and rewards**
- **Team size:** 1–4. The hackathon page showed about 1,442 registrations.
- **Eligibility:** engineering graduates of 2026, students graduating in 2027, and professionals with 2–7 years' experience.
- **Themes:** AI & GenAI; Cyber Security & AI Governance; Data & Analytics; Engineering & Application Development.
- **Prizes:** Rs 5 lakh, 3 lakh and 2 lakh (Rs 10 lakh pool). Runner-ups get Apple gadgets. Winners get a pre-placement interview. Mentoring from AU teams is available "on a need basis from the prototype stage".
- **What AU says it wants:** "practical, secure, scalable and responsible solutions"; strong ideas "may be taken forward for... proof-of-concept or incubation".

**Submission format and IP**
- The hackathon page's FAQ is HackerEarth's standard text: submit a tar/zip with source code and run instructions; a demo video or presentation is optional; no restriction on stack or libraries; developers own the IP, but "all code needs to be in public domain (open source)".
- This is platform boilerplate, so the team's official brief takes precedence.

**UNVERIFIED / not found**
- UC1, UC2 and other use-case texts.
- AWS sandbox, Bedrock or OpenAI credits. Nothing public confirms them. HackerEarth's page code does include a generic "console credentials" feature (AWS/Azure/GCP, approval-based), so check the hackathon page or Resource Center for a credentials button.
- Rules on external APIs or data usage.
- Judging rubric beyond the team's brief.
- Previous editions: I found none. It is branded "AUreka 2026" and appears to be the first.
- Searches of Unstop, Devfolio and the press returned nothing; LinkedIn posts only promote registration.

## 2. AU Small Finance Bank product facts

**Status**
- RBI gave in-principle approval for transition to a universal bank on 7 Aug 2025, valid 18 months: https://website.rbi.org.in/web/rbi/-/press-releases/rbi-grants-in-principle-approval-to-au-small-finance-bank-limited-for-transition-into-a-universal-bank
- The NOFHC condition was relaxed on 6 Mar 2026, and the bank said it would apply for the final licence: https://nsearchives.nseindia.com/corporate/SUMIT1_07032026170504_20260307_SE_UB_NOFHC_Update.pdf
- AU's own site says it "currently operates as a Small Finance Bank until final approval is granted": https://www.au.bank.in/llms.txt
- I found no report of a final licence as of Dec 2026. Say "AU Small Finance Bank", not "AU Bank universal".

**Savings accounts**
- Names in 2026 press coverage: AU Digital, AU Royale, AU Royale World, AU Platinum, AU Value, AU Vikaas, AU Swadesh, Kids, Kisan, plus Women, Senior Citizen, Salary and NRI: https://www.aninews.in/news/business/au-small-finance-bank-launches-full-range-of-savings-accounts-for-every-customer-segment20260706110833/
- BSBDA appears on the fee schedule: https://www.au.bank.in/service-fee

**Debit cards**
- Variants: RuPay Classic, RuPay Platinum, Visa Gold, Visa Platinum, Business Gold/Platinum, AU Royale, AU Royale Business, AU Royale World: https://www.au.bank.in/personal-banking/debit-cards
- Lounge access: the Royale family gets 2 domestic lounge visits per quarter, spend-based: https://www.au.bank.in/personal-banking/debit-cards/spends-based-lounge-access
- RuPay Platinum is described as having lounge access; quota UNVERIFIED.

**Credit cards**
- Names: Zenith+, Zenith, Vetta, Altura, Altura Plus, LIT, Ananta, Laksya, Tejas, Prathama, Spont, ixigo AU (from `llms.txt`).
- Lounge access: Zenith+ (4 international per quarter), Zenith (2), Vetta (1), ixigo AU (8 domestic, 8 railway, 1 international per year), Ananta, Laksya: https://www.au.bank.in/pdf/zenith-plus-credit-card/Priority%20Pass%20Lounges.pdf and https://www.ixigo.com/travel-credit-card/lounge-access
- Altura, Altura Plus and LIT lounge benefits: UNVERIFIED.

**Channels**
- "AU 0101" app and NetBanking; 24x7 Video Banking; WhatsApp Banking (from `llms.txt`).
- Customer care: 1800 1200 1200 (24x7) and 1800 26 66677: https://www.au.bank.in/report-unauthorised-transactions
- Outbound service calls come only from 1600-series numbers: https://www.au.bank.in/blogs/identify-genuine-bank-calls-prevent-fraud
- Current IVR: select language, then press 2 to block a card. PIN generation uses the 16-digit card number plus expiry.
- App flow: Debit Card > "Block this Card" > Permanent/Temporary > OTP: https://www.au.bank.in/blogs/how-to-block-a-debit-card

**Existing bots**
- "AURO" is a text chatbot covering card block/unblock, card information, EMI conversion and service-request status. AU's page says "currently auro understands only English": https://www.au.bank.in/personal-banking/auro
- AURO's vendor: UNVERIFIED.
- Voice AI: AU won a BFSI Guild award (Sept 2026) for voice-AI customer acquisition with GreyLabs AI. It was received by Yogesh Jain (Deputy CEO) and Ankur Tripathi (Chief Digital & AI Officer): https://www.psuconnect.in/bank-news/au-small-finance-bank-wins-bfsi-guild-award-for-voice-ai-excellence
- AU also runs an AI-native loan origination system with Dailoqa on AWS and Bedrock, plus an AI Centre of Excellence (May 2026): https://www.cxodigitalpulse.com/dailoqa-in-partnership-with-aws-deploys-ai-native-loan-origination-system-for-au-small-finance-bank/
- I found no public multilingual inbound service voicebot at AU. That gap is the team's opening.

## 3. Phone-banking authentication and card blocking in India

**Typical factors**
- IDBI: IVR self-service needs Customer ID + T-PIN, or debit card number + ATM PIN. Agents ask verification questions. Sensitive requests must come from the registered mobile number (RMN) and be self-authenticated: https://www.idbi.bank.in/idbi-bank-phone-banking-no.aspx
- DCB: ATM PIN entered on IVR in conference with the agent, or verification questions; calling from the RMN simplifies it. IVR in 8 languages: https://www.dcb.bank.in/ways-to-bank/dcb-phone-banking

**Blocking is deliberately low-friction**
- RBI: "Card-issuers shall block a lost card immediately on being informed by the cardholder"; formalities can follow. Blocking and reporting must be available 24x7 via helpline, SMS, IVR, app and others, with immediate confirmation (paras 68–70): https://www.rbi.org.in/Scripts/BS_ViewMasDirections.aspx?id=13155
- In practice banks use RMN plus a low-secret identifier:
  - HDFC: SMS "Block DC <last 4>" from the RMN: https://www.hdfc.bank.in/debit-cards/services/block-debit-card-instantly.html
  - SBI: IVR from the RMN, press 0, enter last card digits (secondary source, not opened): https://www.zeebiz.com/personal-finance/news-lost-your-sbi-debit-card-see-how-to-block-your-card-and-re-issue-a-new-one-170584
  - IDBI: SMS BLOCK <CustID>.
  - AU: IVR "press 2".
- The asymmetry: re-enabling needs stronger authentication. IDBI's unblock for online use needs RMN + T-PIN or ATM PIN.

**Temporary vs permanent**
- AU's app offers both, with OTP.
- Common practice, not confirmed from a bank or RBI source: a temporary block is reversible, while a permanent hotlist ends in a card reissue. The one explainer I read only recommends reissuing lost or stolen cards: https://jupiter.money/blog/how-to-block-and-unblock-debit-card/

**Channel toggles**
- RBI's 15 Jan 2020 circular (RBI/2019-20/142) says cards are issued enabled only for contact-based domestic ATM/PoS use.
- Issuers must offer switch on/off and limits for domestic and international PoS, ATM, online and contactless, 24x7 via app, net banking, ATM or IVR, with an SMS/email alert on every status change: https://www.rbi.org.in/Scripts/NotificationUser.aspx?Id=11788&Mode=0
- Whether this circular has since been consolidated elsewhere is UNVERIFIED.

## 4. Regulatory points for judges

**AI in customer service (new this week)**
- RBI issued the "Guidance on Responsible Adoption of AI (RAAI) in the Financial Sector, 2026" on 10 Dec 2026. It is voluntary, built on FREE-AI, and covers generative and agentic AI: https://www.rbi.org.in/scripts/BS_PressReleaseDisplay.aspx?prid=64170
- Paragraph numbers below come from a reproduction, not the RBI PDF: https://taxguru.in/rbi/rbi-issues-2026-guidance-responsible-adoption-ai-financial-sector.html
  - Para 149: give "clear and transparent information that the customer is interacting with an AI-based system".
  - Para 151: human assistance when the AI cannot help or on request, plus a choice of non-AI channels.
  - Para 152: escalation staff need "sufficient authority and information".
  - Para 153: grievance channels must cover AI outcomes.
  - Para 142: material agentic actions must be identifiable and reconstructable.
  - Paras 159–160: adversarial testing and red-teaming.
  - Para 117: the bank stays fully accountable despite vendors.
- FREE-AI report (13 Aug 2025): 7 sutras, 6 pillars, 26 recommendations: https://rbidocs.rbi.org.in/rdocs/PublicationReport/Pdfs/FREEAIR130820250A24FF2D4578453F824C72ED9F5D5851.PDF

**OTP, PIN, CVV**
- RBI: "Never share your Password, PIN, OTP, CVV, UPI-PIN" – "not even with bank officials": https://website.rbi.org.in/web/rbi/rbi-kehta-hai/safeguards-for-digital-banking
- AU says it never asks for these on calls.
- Authentication Directions 2025 (two-factor for digital payments, compliance by 1 Apr 2026): https://rbi.org.in/Scripts/BS_ViewMasDirections.aspx?id=12898

**Unauthorised transactions**
- 24x7 multi-channel reporting including IVR; zero liability if reported within 3 working days for third-party breaches; shadow credit in 10 working days: https://rbi.org.in/Scripts/NotificationUser.aspx?Id=11040&Mode=0

**Grievance**
- RB-Integrated Ombudsman Scheme 2026, in force 1 Jul 2026. Escalate to the Ombudsman if there is no reply in 30 days or the customer is dissatisfied, within 90 days: https://www.rbi.org.in/Scripts/BS_PressReleaseDisplay.aspx?prid=62052
- Complaints must get a reference number and auto-escalation (card directions, para 84).

**DPDP**
- Act 2023; Rules notified 13 Nov 2025. Consent Manager provisions apply from 13 Nov 2026. Core obligations (notice, consent, security safeguards, breach reporting) apply from 13 May 2027: https://static.pib.gov.in/WriteReadData/specificdocs/documents/2025/nov/doc20251117695301.pdf
- Breach: inform affected individuals without delay; detailed report to the Board within 72 hours: https://www.taxmann.com/post/blog/personal-data-breach-intimation-rule-7-dpdp
- One-year log retention under Rule 6: UNVERIFIED.

**Call recording**
- There is no single statute. Commentary recommends a short pre-call notice, with separate consent if recordings feed analytics or training, and purpose-bound retention: https://www.livelaw.in/articles/dpdpa-says-about-call-centre-data-548760

**TRAI**
- BFSI service and transactional calls must use the 1600 series. Small finance banks' deadline was 1 Feb 2026: https://www.trai.gov.in/sites/default/files/2025-11/Direction_19112025_0.pdf
- This matters for the agent's outbound callbacks and for its anti-vishing script.

## 5. Reference deployments

| Who | What | Published numbers | Source |
|---|---|---|---|
| Indian Bank, "AI-TARA" (Sept 2026) | Voice banking in 10 languages, including fund transfers, IMPS and FD creation | None | https://www.parallaxis.in/resources/newsletter/voice-ai-banking-transaction-system |
| Tata Capital + Sarvam (Feb 2026) | English + 10 Indian languages, code-mixed, human handoff | None | https://www.sarvam.ai/stories/tata-capital-ai-voice-transformation |
| Mahindra Finance + Sarvam | 12 languages | Over 1 crore calls | https://analyticsindiamag.com/ai-features/how-voice-ai-grew-up-in-india-in-2026 |
| Bajaj Finance | AI voice and text bots | 48% of servicing handled by bots | https://www.medianama.com/2026/02/223-bajaj-finance-800-ai-agents-lending-operations/ |
| Groww + Ringg (vendor-reported) | Inbound KYC calls | 72% containment, ~2 min AHT, 4.2 CSAT | https://www.ringg.ai/blog/best-voice-ai-banking-india-by-use-case-2026 |
| DCB Bank + Ringg (vendor-reported) | Outbound | 100k+ calls a month, under 1% escalation | Same Ringg source |

- Navana serves Ujjivan SFB, Jana SFB and Bajaj Finserv (same Analytics India source).
- Nasscom–Krisp: only 13% of organisations have scaled voice AI across journeys (same source).
- Axis AXAA, Kotak Keya and "Hello Ujjivan" metrics: UNVERIFIED.
- Bank-grade, independently verified containment data is essentially absent, so a measured evaluation harness is itself a differentiator.

## Implications for the build

- **Open every call with an AI disclosure and a recording notice.** Cite RAAI para 149 by name; it is one day old and judges will notice.
- **Make "talk to a human" always available.** Hand off with a structured context packet (intent, authentication state, actions taken, transcript summary), per RAAI paras 151–152.
- **Tier the authentication.** No authentication for product FAQs. RMN match plus one or two factors (DOB, last 4 digits) for balances and data. Blocking is allowed on light verification (RMN + last 4) because it is protective and RBI requires immediate blocking. Unblocking or enabling ECOM, international or contactless needs step-up (OTP or T-PIN style) plus explicit read-back confirmation.
- **Never ask for or accept a full card number, CVV, PIN or OTP by voice.** If the caller volunteers one, interrupt, refuse and redact it from the logs. Use DTMF or simulated OTP entry instead, and say "AU will never ask for your PIN or OTP".
- **Keep the LLM out of authorisation.** A deterministic policy layer should gate tool calls, use idempotent action IDs, and write an append-only audit log (who, what, when, authentication level, confirmation utterance, result), reconstructable per RAAI para 142.
- **Mirror the real AU flows.** Offer temporary vs permanent block, per-channel toggles (ATM, POS, ECOM, international, contactless), an SMS confirmation after every status change, and a complaint reference number with the escalation path (30 days, then RBI Ombudsman).
- **Use authentic naming.** "AU 0101", "AURO", "Video Banking", 1800 1200 1200, and the Royale, Platinum, Vikaas, Zenith+ and Vetta names. Say "AU Small Finance Bank". Pitch the agent as the multilingual voice sibling of the English-only AURO.
- **Plan for the finale's live testing.** Ship a zip with run instructions, an optional demo video, and an evaluation harness reporting containment, latency, per-language accuracy and cost per call. Confirm the sandbox and API rules with organisers or mentors, since they are not public.
