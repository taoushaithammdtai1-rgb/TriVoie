## Inspiration
When people think about changing jobs, they usually face three options: stay and grow in their current job, move to a nearby job, or retrain for something new. The facts they need are spread across many French public sources (job skills, local hiring needs, salaries, training, AI exposure), and few tools put the three options side by side. We wanted to build one that does, and that shows where every number comes from.

## What it does
1. You upload your CV (PDF, Word or text) or paste your background. You give your consent first.
2. TriVoie masks personal data (emails, phone numbers, addresses, birth date) and detects your skills and your current job. **You check and edit everything** before any calculation runs.
3. It compares three paths: **stay**, **evolve** to a nearby job, or **retrain** in another field.
4. Each path gets a score from 0 to 100 on six criteria: skills match, short training, local demand, salary, low exposure to AI, and how realistic the transition is.
5. You set your own priorities (0 to 5). The ranking is a weighted average:

$$N = \frac{\sum_k p_k \, n_k}{\sum_k p_k}$$

If a criterion is missing for one path, it is removed for all three, and the screen says so. Two paths less than 5 points apart are marked "very close". TriVoie helps you compare. It does not promise a job or a salary.

## How we built it
- **Data**: PostgreSQL 18 in Docker, 17 tables loaded by a reproducible import. Sources: the ROME v63 job directory (1,923 jobs, 20,088 skills, 18,601 job-to-job transitions), the API Géo, BMO 2026 hiring needs, the FAP-2021 job families, Dares net salaries, the LIFT AI exposure index, and public training offers.
- **Skill detection**: a local method based on word stems, plus a multilingual sentence-embedding model (`paraphrase-multilingual-MiniLM-L12-v2`, 384 dimensions) that runs locally with fastembed and needs no GPU. It links "handling mail" to "mail management" even when the words differ. An optional LLM can read the **masked** CV. Each skill it returns must quote a sentence that really appears in the CV, or it is rejected.
- **Transition model**: nobody knows the "right" choice for a person, so we don't predict that. Instead, a gradient boosting classifier (scikit-learn) learns to recognise the 18,601 transitions that French employment experts approved in the ROME, from 13 features (skill proximity, shared keywords, same domain, AI-exposure gap…). We validated it with 5-fold cross-validation grouped by starting job: **AUC 0.853**, compared with 0.758 for skill proximity alone.
- **App**: FastAPI backend, React + Vite + Chakra UI frontend, ECharts for charts, user accounts, and 120+ automated tests (pytest).

## Challenges we ran into
- **Linking datasets that don't share keys.** ROME jobs and FAP families have no official mapping at the level we needed. We built it by hand from the FAP-2021 documentation, and we mark uncertain links as "to be validated".
- **Incomplete public data.** Some hiring figures are hidden for privacy, and 94 overseas municipalities have no department in the API Géo. We chose to leave out and log what we couldn't load rather than invent values.
- **Fair scoring.** A min-max salary scale over a few jobs gave 0 to the lowest one, so we switched to percentile ranks across all job families.
- **Trustworthy AI.** Making sure a language model never invents a skill or a score: it only extracts, the user validates, and the calculations stay transparent.

## What we learned
- Most of the work is in cleaning and linking public data, not in the model.
- A model is easier to trust when it answers a modest, checkable question ("is this transition realistic?") than a big one ("what should I do?").
- Privacy has to be designed in from the start: consent, masking, local models, and deleting the CV deletes everything.

## What's next
Five fictional test CVs to measure detection quality, a PDF export of the comparison, and more pilot jobs with complete data.