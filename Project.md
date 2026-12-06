**National University of Computer and Emerging Sciences** Department of Software Engineering CS4032 Software Construction and Development 

# FZST NU 

SEMESTER PROJECT: DESCRIPTION 

## **Idea Generator with Go / No-Go** 

An interactive multi-agent system, built and deployed end to end 

### **Contents** 

|**1. Overview**|**01**|**4. Modules**|**03**|
|---|---|---|---|
|1.1 What you are building|01|**5. How the verdict is decided**|**04**|
|1.2 Project at a glance|01|5.1 Six dimensions|04|
|1.3 Rules|01|5.2 Hard gates|05|
|**2. What the user can do**|**02**|5.3 Score, thresholds and stability|05|
|**3. Architecture**<br>3.1 Discover workflow|**02**<br>03|5.4 Worked example<br>**6. Submission**|06<br>**06**|
|3.2 Validate workflow|03|||



### **1. Overview** 

#### **1.1 What you are building** 

An interactive system that helps a student choose a project. It collects startup ideas, products and niches from public sources (YC directory, Hacker News, GitHub, Product Hunt or Reddit), organises them into a map of niches and trends, and works in two ways: 

- **Discover.** The student gives a profile (skills, hours, team size, compute, goal: startup, portfolio or course project). The system proposes ideas and niches that fit, including new ideas built from gaps it found in the data. 

- **Validate.** The student brings an idea (or picks one the system proposed). The system returns a verdict, **GO, PIVOT, NO-GO or INSUFFICIENT EVIDENCE** , with the evidence behind it, what would change it, and how stable it is. 

It is a complete product: web interface, multi-agent backend, knowledge base (RAG), a fine-tuned scoring model, monitoring and evaluation of the agents (AgenticOps), and a delivery pipeline that builds, tests and deploys everything on Kubernetes. 

#### **1.2 Project at a glance** 

|**Item**|**Value**|
|---|---|
|Group size|2 students|
|Required technology|GitHub, GitHub Actions, Jenkins, Docker, Kubernetes, RAG, fine-tuning,<br>AgenticOps|
|Deployment|The whole system runs on Kubernetes, one container per module|
|Companion document|_Semester_Project_Guide.pdf_has the setup instructions and extra information.<br>This document says**what**to build. The guide says**how**.|



#### **1.3 Rules** 

Work in a group of 2. Both members commit code, review each other's pull requests and must be able to explain the whole system. 

AI coding tools and any library or framework are allowed. You are responsible for every line. Keep an AIusage log of what AI wrote, what you changed and why. 

- Collect data only through official APIs or pages that allow it, respect <mark>`robots.txt`</mark> and rate limits, and keep no private data. Never commit keys or passwords. 

CS4032 Semester Project: Description 

Page 1 of 6 

### **2. What the user can do** 

|**#**|**The user can**|**Done when**|
|---|---|---|
|U1|Sign up, log in and save a profile.|The profile is stored, editable, and changes later<br>recommendations.|
|U2|Ask for ideas in a niche or in general<br>(Discover).|A ranked list of ideas is returned, each with a verdict and a<br>short reason.|
|U3|Watch the agents work live.|The screen shows the running agent, its tool calls and its<br>spend as they happen.|
|U4|Approve or decline an expensive deep<br>search.|The system states the cost and waits before going over<br>budget.|
|U5|Submit their own idea (Validate) and answer<br>clarifying questions.|Only questions that change the result are asked, then a<br>verdict card is shown.|
|U6|Read a verdict card.|It shows the verdict, gates, six scores with evidence links,<br>weights, confidence and stability.|
|U7|Ask "what would make this GO?"|Concrete changes are proposed and one can be applied,<br>giving version 2 computed by the engine.|
|U8|Press "Challenge" on a claim.|The critic re-checks it against its evidence and defends or<br>removes it.|
|U9|Compare ideas and see history.|Past ideas and versions are listed and two ideas compare on<br>all six dimensions.|
|U10|See why a verdict is INSUFFICIENT<br>EVIDENCE.|The card says what was missing and does not guess.|



The same idea can get different verdicts for different students: a large idea can be GO for a team with 200 free hours and NO-GO for a solo student with 20. 

### **3. Architecture** 



<!-- Start of picture text -->
User (student, browser)<br>chat / progress stream<br>Kubernetes cluster (one container per module)<br>M1 Web UI + API Gateway<br>chat, live progress, verdict card<br>M2 Profile, Session & Cache M3 Orchestrator M12 Critic & Guardrails M11 Verdict Engine<br>student profile, idea versions, supervisor agent with two claim check, injection filter, rules, NOT an LLM: gates,<br>Postgres + Redis workflows: Discover and Validate input rail, approval gate weights, thresholds, sensitivity<br>M8 Idea Generator agents M7 Niche & Trend Analyst M9 Validation agents M10 Scoring Model<br>Ideator, Gap Analyst, clusters, niche map, Demand, Competition, fine-tuned small LLM,<br>Skeptic (debate) trend time series Feasibility, Risk scorers own container<br>model<br>M6 Knowledge Base (RAG) M10t Fine-tuning<br>vector store + Postgres metadata, hybrid retrieval, offline: data, LoRA, eval<br>rerank, citations, freshness and coverage tracking<br>External sources<br>Hacker News APIYC directory connectors, rate limits, robots.txt,M5 Tool Layer 4 YC, Hacker News, GitHub,M4 Scout agents M6i Ingestion Jobscards, dedupe, embed,<br>GitHub API page sanitizer (only way out) Product Hunt / Reddit freshness checks<br>(PH / Reddit opt.)<br>M13 AgenticOps<br>traces, cost and budget, prompt registry, eval harness, replay, drift monitoring<br>deploy<br>Platform: M14 GitHub M14 GitHub Actions M14 Jenkins M14 Registry<br>PRs, protected main PR checks: lint, test, scan deploy + nightly evaluation images<br><!-- End of picture text -->

_Figure 1. High-level architecture. Solid arrows are requests and data. Green dotted arrows are telemetry sent to M13. The scouts reach the internet only through M5. Each module is its own container._ 

CS4032 Semester Project: Description 

Page 2 of 6 

#### **3.1 Discover workflow** 



<!-- Start of picture text -->
1 Request 2 Niches 3 Ideator 4 Gap Analyst<br>Student sends profile Pick niches and Proposes ideas Adds complaints and<br>and niche wish trends that fit citing gap evidence missing features<br>M1, M2 M7 + M6 M8 M8 + M6<br>idea list goes on to step 5<br>5 Skeptic 6 Critic 7 Validate 8 Result<br>Argues against each Keeps only objections Survivors go through Ranked ideas with<br>idea with evidence backed by evidence the Validate workflow verdict cards<br>M8 M12 M9 to M11 M1, M13<br>debate loop: steps 3 to 6 repeat up to 3 rounds; ideas that the Skeptic defeats with evidence are dropped<br><!-- End of picture text -->

_Figure 2. Discover. The Skeptic can remove ideas. Survivors are validated like any other idea._ 

#### **3.2 Validate workflow** 



<!-- Start of picture text -->
3 Scorers<br>1 Intake 2 Evidence 4 Features<br>4 scorers run in<br>Idea + profile; Retrieve cards; Computed numbers<br>clarify if needed scout on demand parallel, each withits own rubric from the evidence<br>M1, M3 M6, M4, M5 M9 + M10 M6, M7<br>scores, features and evidence ids<br>5 Verdict 6 Challenge 7 Stability 8 Card<br>Gates, weights, Skeptic objects; Sensitivity check and Verdict card; trace<br>thresholds, confidence critic checks claims what-would-make-GO and cost recorded<br>M11 M8, M12 M11 M1, M13<br>the language model gives scores with evidence; only the Verdict Engine decides the verdict<br><!-- End of picture text -->

_Figure 3. Validate. Four scorers run in parallel. The verdict comes from code, not from a model._ 

### **4. Modules** 

Each module runs in its own container and is reachable from the rest of the system on Kubernetes. Data formats and endpoints are in the guide (Sections 2 and 3). 

|**Module**|**What it does**|**Must have**|
|---|---|---|
|M1 Web UI and API<br>Gateway|The only entrance. Chat, live<br>progress, verdict card, approval<br>prompt, history.|API address set at runtime, login, rate limits, input<br>validation, component tests.|
|M2 Profile, Session<br>and Cache|Postgres for users, profiles, ideas,<br>versions and runs. Redis for cached<br>verdicts and retrieval.|Migrations. Cache keys include profile and rubric<br>versions. Cache hits are visible. Layered backend<br>(routes, services, repositories) as in Assignment 1.|
|M3 Orchestrator|Supervisor that runs the Discover and<br>Validate workflows as testable state<br>machines.|Parallel agents, retries and timeouts, stop at budget<br>and ask the user, re-run only what changed, every<br>decision traced.|
|M4 Scout agents|Bring in new data from at least 3<br>sources.|Scheduled (CronJob) and on demand, per-source<br>rate limits and failure handling, internet only<br>through M5.|
|M5 Tool Layer|The single controlled exit to the<br>internet.|Connectors, domain allow-list, rate limits, robots.txt,<br>cache, a sanitiser that strips instructions aimed at<br>models, and a NetworkPolicy so only M5 reaches the<br>internet.|
|M6 Knowledge<br>Base (RAG)|Searchable memory of ideas, and the<br>source of every piece of evidence.|Hybrid search with reranking, filters by date, source<br>and niche, card ids for citations, freshness and<br>coverage tracking, retrieval quality measured on at<br>least 20 hand-written queries.|



CS4032 Semester Project: Description 

Page 3 of 6 

|M6i Ingestion jobs|Turn fetched pages into idea cards:<br>dedupe, chunk, embed, index.|Repeatable without duplicates. At least 1,500 cards<br>from at least 3 sources.|
|---|---|---|
|M7 Niche and Trend<br>Analyst|Clusters cards into niches and finds<br>rising, flat and saturated niches and<br>gaps.|Named niches, monthly time series, a list of gaps<br>that feeds M8 and M9.|
|M8 Idea Generator<br>agents|Ideator, Gap Analyst and Skeptic<br>debate to propose ideas that fit the<br>profile.|Limited debate rounds, every idea cites its gap<br>evidence, ideas defeated with evidence are<br>dropped.|
|M9 Validation<br>agents|Four scorers in parallel: Demand and<br>Pain, Competition and Differentiation,<br>Feasibility for this student, Risk.|Own rubric, tools and output schema each.<br>Computed features plus model judgment. Every<br>score cites evidence ids, otherwise the scorer<br>abstains.|
|M10 Scoring Model|Fine-tuned 1B to 3B model (LoRA or<br>QLoRA) in its own container that<br>applies the rubrics.|At least 300 training examples, at least 60 checked<br>by hand. Fallback to a hosted model. Comparison of<br>base, fine-tuned and hosted models.|
|M10t Fine-tuning<br>pipeline|Offline: data, training, evaluation,<br>model.|Data, scripts and documented commands in the<br>repository.|
|M11 Verdict Engine|Turns the six scores into a verdict by<br>fixed rules (Section 5).|Plain code with no LLM, same input gives same<br>output, rules in a ConfigMap, unit tests for every<br>gate, threshold edge, sensitivity check and what-if.|
|M12 Critic and<br>Guardrails|Stops unsupported claims and<br>manipulation.|Claim check against evidence, injection defence<br>(fetched text is data), input rail, approval above<br>budget.|
|M13 AgenticOps|Shows, limits and evaluates what the<br>agents do.|Tracing per run, budgets, prompt and rubric registry,<br>evaluation harness, drift reports, dashboard.|
|M14 Platform|Builds, tests, ships and runs the<br>system.|GitHub with protected main and pull requests,<br>GitHub Actions on every pull request, Jenkins for<br>delivery, one Docker image per module, full<br>Kubernetes deployment with rollout and rollback.|



### **5. How the verdict is decided** 

**Principle.** The language model never outputs the verdict. Models produce evidence-backed scores, and a deterministic, unit-tested program (M11) turns them into the verdict. This makes it explainable, repeatable and testable. It is decision support, not a prediction of success. 

**Why this design.** Idea-validation frameworks list dimensions but give no formula, so your team defines and defends one. Weighted scoring models are standard in project selection, but their weights are subjective and close totals flip with small changes, so the engine also reports how stable the verdict is. Research on LLM judges shows that scores drift unless the rubric is locked, evidence is required and scores are calibrated against human labels, so every score carries evidence ids and uses a versioned rubric. 

#### **5.1 Six dimensions** 

Each is scored 0 to 5 (higher is better for the student) with a confidence from 0 to 1 and evidence ids. Each score combines **computed features** (numbers calculated in code from the knowledge base) with the finetuned model's judgment, under a versioned rubric. 

|**Dimension**|**5 means**|
|---|---|
|Demand and pain|Many independent sources show the same strong, recurring problem.|
|Competition|Few or weak direct competitors, so there is room to enter.|
|Differentiation|A clear gap that existing products do not address.|
|Feasibility for this student|Fits the student's hours, skills and compute with margin.|
|Risk|No legal, privacy, safety or platform-dependency concern.|
|Learning and portfolio value|Teaches skills the student wants and shows well on a CV.|



CS4032 Semester Project: Description 

Page 4 of 6 

#### **5.2 Hard gates** 

Checked first. A failed gate decides the verdict whatever the score. 



<!-- Start of picture text -->
Gate Passes when If it fails<br>Evidence At least 3 independent sources on at least 2 platforms INSUFFICIENT EVIDENCE<br>Feasibility Estimated build effort fits the student's available hours NO-GO, hours gap stated<br>Risk No legal or safety blocker NO-GO, blocker named<br>Duplicate No existing product with the same core features for the NO-GO, product named<br>same user, unless Differentiation is 3 or more<br>Idea + profile + six scored dimensions<br>Evidence gate: 3+ sources, 2+ platforms? no INSUFFICIENT EVIDENCE says so, does not guess<br>yes<br>Feasibility gate: fits student's hours? no too big for this student NO-GO<br>yes<br>Risk gate: no legal or safety blocker? no blocker is named NO-GO<br>yes<br>Duplicate gate: no same-user clone? no existing product named (unless Differentiation 3+) NO-GO<br>yes<br>Weighted score (0 to 100) from profile weights<br>Overall confidence high enough? no INSUFFICIENT EVIDENCE confidence too low<br>yes yes PIVOT<br>name the weakest dimension<br>no<br>Score >= T_go and no dimension below floor? Score >= T_no ?<br>yes no score too low NO-GO<br>holds GO<br>Sensitivity check stable verdict<br>weights +/- 20%, weakest score +/- 1<br>BORDERLINE<br>flips show what flips it<br><!-- End of picture text -->

_Figure 4. Decision flow in M11. Gates come first. Only an idea that passes every gate is scored._ 

#### **5.3 Score, thresholds and stability** 

**Weighted score.** Sum of weight x score, scaled to 0 to 100. Weights come from the goal and add to 100. Starting presets (you may change them and must justify it): 

|**Goal**|**Demand**|**Compet.**|**Differ.**|**Feasib.**|**Risk**|**Learn.**|
|---|---|---|---|---|---|---|
|Startup|25|20|20|15|15|5|
|Portfolio|15|15|15|25|10|20|
|Course project|10|10|15|35|10|20|



**Thresholds. GO** needs a score of at least T_go and no score below the floor on the first five dimensions. A score between T_no and T_go, or a floor breach, gives **PIVOT** and names the weakest dimension. Below T_no is **NO-GO** . Starting values: T_go 70, T_no 50, floor 1.5. You tune them (Guide Section 10). 

- **Confidence.** 0.7 x mean dimension confidence + 0.3 x min(1, sources / 5). Below 0.5 the verdict becomes INSUFFICIENT EVIDENCE: the system abstains instead of guessing. 

- **Challenge.** The Skeptic argues the opposite. Each objection the critic accepts as evidence-backed lowers the matching score by 0.5 (at most 1.0) and its confidence by 0.1. Unsupported objections are discarded. 

- **Sensitivity.** The engine recomputes the verdict with each weight moved up and down by 20 percent (the difference shared among the others) and the least confident score moved by one point. If any run changes the verdict, the card says **BORDERLINE** and shows what flips it. 

- **What would make this GO.** The engine finds the smallest change that changes the verdict. Applying it re-runs the scorers and the engine and creates a new version. 

CS4032 Semester Project: Description 

Page 5 of 6 

#### **5.4 Worked example** 

Goal Portfolio (weights 15 / 15 / 15 / 25 / 10 / 20). Scores: Demand 3.5, Competition 2.0, Differentiation 3.0, Feasibility 4.0, Risk 3.5, Learning 4.5. All gates pass. 

1. Weighted sum = 52.5 + 30 + 45 + 100 + 35 + 90 = 352.5. Divide by 5: **70.5** . That is above T_go = 70 and no floor is breached, so the first result is GO. 

2. Lower the Feasibility weight by 20 percent (25 to 20) and share the 5 freed points over the others in proportion. The score becomes about **69.9** , so the verdict flips to PIVOT and the card says **GO, BORDERLINE** . 

3. What would make this GO: raise Competition from 2.0 to 3.0 (for example by narrowing to a less crowded segment). The score becomes **73.5** , and it stays above 70 under the same weight change (about 73.1), so it is a stable GO. 

### **6. Submission** 

Submit through GCR: 

1. **GitHub repository link.** Code, Dockerfiles, workflows, Jenkinsfile, <mark>`k8s/`</mark> , fine-tuning data and scripts, rubrics, evaluation sets and a README that lets someone else start the system. Make sure the people marking can open it. 

2. **Report** (PDF, at most 10 pages, not counting the screenshots). Sections: summary and changes from the architecture above; modules and architecture figure; verdict design (gates, weights, thresholds, rubrics, tuning results with a before and after confusion matrix, one worked example); knowledge base (sources, card counts, retrieval results); fine-tuning (data, settings, comparison table, one case where it did not help); AgenticOps results; platform (pipeline, Kubernetes design, how you measured requests and limits); known limits and next steps. 

3. **Screenshots** with one-line captions: protected main and a pull request with required checks; the merge-conflict pull request; a green and a failing GitHub Actions run; a green and a failing Jenkins run; all pods running; a rollout and a rollback; the NetworkPolicy test; the interface (profile, Discover results, verdict card, challenge, what-if version 2, INSUFFICIENT EVIDENCE); a trace, the dashboard and a drift report; the retrieval result and the fine-tuning comparison. 

4. **AI-usage log** and at least 3 short **design decision records** (templates in Guide Section 11). 

5. **Contribution table** , signed by both members (template in Guide Section 11). It must match the git history. 

CS4032 Semester Project: Description 

Page 6 of 6 

