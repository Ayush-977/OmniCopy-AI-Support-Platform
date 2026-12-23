# Knowledge base and scoring in 2.1

Open **Knowledge base → Add article**. Paste a troubleshooting guide or import a UTF-8 .txt or .md file. A title should identify the affected service. Include symptoms, conditions, a safe check, the expected observation and when to escalate. Search for an error code or phrase to inspect the passages the retriever can find. Open a ticket and generate a new report. Select the book icon under a check to inspect its source section. Chat retrieves again for each new question.

## What happens to the text

The API stores articles per account. Sharing a ticket does not share the owner's library, report or chat. Articles accept 30–20,000 characters with a limit of 50 articles per account. Exact duplicates after whitespace and case normalization are rejected. The server divides text into overlapping sections of up to 900 characters and ranks only the current owner's passages. For replacement, remove the old article and add the revised text. Removal prevents future lookup. Existing reports and chat messages can contain prior details. Earlier links to a removed article become unavailable. A previous score describes the evidence at generation time. Regenerate to reassess.

The desktop launcher uses BM25 with query expansion. Server installations use local MiniLM vectors and BM25 rank fusion. Passage vectors are stored alongside the document in PostgreSQL. Previous ticket retrieval continues to use ChromaDB in the full stack. If embeddings are unavailable during import, BM25 still works. Reimport after restoring model availability to add vectors to a lexical-only article. This design is for a small library. Every query scans the user's articles.

Reports receive at most four distinct article matches. Chat receives at most three. Weak matches are filtered and near-identical passages are deduplicated. The generator and reviewer receive the matching sections as untrusted reference material. The report displays only citations from the supplied set that the reviewer linked to the item. A failed citation check lowers the score and marks the affected recommendation for manual review. Chat labels are checked against the retrieved set and annotated with article titles and section numbers in the saved reply. Chat does not run a separate factual review. Always inspect sources before acting.

Search and ingestion do not require a provider key. Generation sends selected content to the configured model along with relevant ticket details. Use authorized text and remove secrets and sensitive information. The demo uses in-memory examples and scripted responses. Its search can preview imported text. It does not run the backend or call a model.

## Evidence strength

The score measures supporting evidence on a 100-point scale. It has no statistical calibration to real-world success. The model does not choose the score. Python computes it after the recommendation review. The rules use English text patterns and can miss specialized language.

| Component | Points | Criteria |
| --- | ---: | --- |
| Incident details | 20 | Five each for an observed symptom, scope, timing and reproduction details |
| Technical signs | 15 | Three for an identifiable component, seven for a concrete error and five for an observation such as a measurement |
| Prior fixes | 25 | A relevant fix cited by a supported check or cause earns 18. Two distinct fixes earn 25. Near-identical fixes count once. |
| Cited articles | 20 | One article linked to a supported check or cause earns 15. Two earn 20. Retrieval by itself earns zero. |
| Reviewed advice | 20 | Eight for a supported leading cause and up to 12 proportional to the fraction of supported checks |

Low is 0–39, medium is 40–79 and high is 80–100. The lowest applicable ceiling wins.

- **39** applies when the component or symptom is missing, an invalid citation is found, the review fails, or conflicting evidence is detected. Conflict checks currently focus on opposite enable and disable instructions for the same setting.
- **59** applies for incomplete review or missing concrete error and observation details.
- **79** applies when there are fewer than two distinct supporting sources, the leading cause or a check lacks support, scope is absent, or both timing and reproduction are missing.

The score breakdown shows raw points and explains any active ceiling. Old reports retain their original breakdown until regenerated. Outcome reviews record the prompt and scoring revision. Compare new scores against actual fixes in **AI operations**. The bundled search benchmarks measure historical ticket retrieval and cannot establish accuracy for answers or knowledge citations.

## Upgrade and verification

Keep your existing database and environment settings. Back up before upgrading. The desktop launcher and API Compose command apply Alembic migrations automatically. For a manually managed server run `alembic upgrade head` and restart both API and Celery with the new code. Revision fe8db926b911 adds the private article table. No history reindex is necessary.

Run `python -m pytest -q` for isolated scoring, citation, authorization and end-to-end model fixture checks. The browser smoke test covers Markdown import, passage search and deletion. Before a live release test a real authorized guide with the configured provider, inspect the retrieved passage and verify that unsupported claims and nonexistent references are rejected.
