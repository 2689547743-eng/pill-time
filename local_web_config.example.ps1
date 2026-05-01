# Copy this file to `local_web_config.ps1` and update the values for your machine.

$script:LocalWebHost = "127.0.0.1"
$script:LocalWebPort = 8020
$script:LocalWebOpenBrowser = $true

# Provider selection:
# - If MODELSCOPE_ACCESS_TOKEN is present, the launcher will default to `modelscope`.
# - Otherwise it will fall back in order: `gemini` -> `openai` -> `evidence_only`.
# - You can force the provider by uncommenting the next line.
# $env:PILLTIME_LLM_PROVIDER = "modelscope"

$env:MODELSCOPE_ACCESS_TOKEN = ""
$env:MODELSCOPE_MODEL = "Qwen/Qwen3.5-35B-A3B"
$env:MODELSCOPE_BASE_URL = "https://api-inference.modelscope.cn/v1/"
$env:MODELSCOPE_TIMEOUT_S = "30"

$env:GEMINI_API_KEY = ""
$env:GEMINI_MODEL = "gemini-2.5-flash"

# Optional OpenAI-compatible provider settings.
# $env:OPENAI_API_KEY = ""
# $env:OPENAI_MODEL = "gpt-4.1-mini"
# $env:OPENAI_BASE_URL = "https://api.openai.com/v1/chat/completions"
# $env:OPENAI_TIMEOUT_S = "30"

# Optional: override local data paths only if needed.
# $script:LocalWebSessionDb = "C:\Users\yourname\Desktop\pilltime\ops\runtime\local_web_state.sqlite3"
# $script:LocalWebAnswerLog = "C:\Users\yourname\Desktop\pilltime\ops\answer_logs\local_web_answer_log.jsonl"
