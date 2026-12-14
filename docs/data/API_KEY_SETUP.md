# API KEY SETUP

[REPO] Update superseding the initial inventory below. FRED and both Alpaca variables were configured locally on 2026-12-14. Four FRED series, IEX historical SPY and the Alpaca paper calendar returned valid responses. No further key submission needed. Continue to rotate previously exposed credentials privately.

[REPO] 2026-12-14 names-only inspection of .env and process environment found MASSIVE_API_KEY, GROQ_API_KEY and OPENROUTER_API_KEY among requested variables. GEMINI_API_KEY is a different name from GOOGLE_API_KEY. Presence does not establish validity, account terms or zero billing. Remaining requested credentials below were absent under their specified names. Public TAT-QA needs none.

[PROPOSED] For each optional integration, open the official link, register or sign in, complete any identity check yourself, verify that the selected account has zero billing and no overage charges, then generate the indicated key in its dashboard. Decline paid plans. Copy only to the ignored root .env or a private process environment. apps/cli/history.py reads exported process variables. Never print or commit values. Rotate previously exposed credentials before reuse. Free eligibility is [UNKNOWN] per account until confirmed.

|Credential|Official setup and minimal connectivity check after confirmation|
|---|---|
|MASSIVE_API_KEY|[Dashboard](https://massive.com/dashboard), API keys. Existing SPY sample succeeded. Confirm coverage before expanding.|
|ALPACA_API_KEY + ALPACA_SECRET_KEY|[Paper dashboard](https://app.alpaca.markets/), generate paper key pair. Run [five-day probe](../engineering/NEXT_ACTIONS.md). Expect quarantined manifest. Only needed for Alpaca.|
|FRED_API_KEY|[Request API key](https://fred.stlouisfed.org/docs/api/api_key.html). Register application. Request one GDP observation via official client. Expect observations array. Needed for FRED API.|
|FINNHUB_API_KEY|[Register](https://finnhub.io/register), dashboard token. Test permitted company profile, expect ticker.|
|ALPHA_VANTAGE_API_KEY|[Claim key](https://www.alphavantage.co/support/#api-key), verify email. Request one supported daily series, expect metadata.|
|BEA_API_KEY|[Register](https://apps.bea.gov/API/signup/), activate emailed ID. Test GetDatasetList, expect Results.|
|BLS_API_KEY|[Registration](https://data.bls.gov/registrationEngine/), confirm email. Test one series via v2, expect REQUEST_SUCCEEDED.|
|GROQ_API_KEY, GOOGLE_API_KEY, OPENROUTER_API_KEY|[Groq](https://console.groq.com/keys), [AI Studio](https://aistudio.google.com/apikey), [OpenRouter](https://openrouter.ai/settings/keys). Create separate unbilled keys. List models only. A listed model does not prove free inference.|
|HF_TOKEN|[Access tokens](https://huggingface.co/settings/tokens), create read-only token. Use account identity check. No gated models required.|
|LANGSMITH_API_KEY|[LangSmith](https://smith.langchain.com/), settings, API keys. Verify workspace access in dashboard. Keep LANGSMITH_TRACING=false and LANGSMITH_PROJECT=amlis.|

[PROPOSED] For HTTP 401 check rotation and variable names, 403 investigate feed entitlement, 429 stop until quota resets. Empty or unexpected schema is a failed probe. Do not log request URLs containing tokens. AMLIS_MAX_CASH_SPEND_USD=0 expresses policy. It cannot ensure account-level billing controls.
