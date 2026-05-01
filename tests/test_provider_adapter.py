import os
import unittest
from unittest import mock
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.web_backend.provider_adapter import (
    EvidenceOnlyProvider,
    GeminiChatProvider,
    GeminiConfig,
    OpenAIChatProvider,
    OpenAIConfig,
    ProviderError,
    _normalize_openai_base_url,
    build_provider_from_env,
)


class ProviderAdapterTests(unittest.TestCase):
    def test_evidence_only_provider_returns_grounded_text(self):
        provider = EvidenceOnlyProvider()
        result = provider.generate_answer(
            system_prompt='sys',
            user_prompt='user',
            grounded_answer='Grounded answer here.',
        )
        self.assertEqual('Grounded answer here.', result.text)
        self.assertEqual('evidence_only', result.provider_name)

    def test_gemini_extract_text_from_parts(self):
        provider = GeminiChatProvider(GeminiConfig(api_key='x', model='gemini-test'))
        text = provider._extract_text(
            {'candidates': [{'content': {'parts': [{'text': 'hello'}, {'text': 'world'}]}}]}
        )
        self.assertEqual('hello\nworld', text)

    def test_openai_extract_text_from_string_content(self):
        provider = OpenAIChatProvider(OpenAIConfig(api_key='x', model='test-model'))
        text = provider._extract_text({'choices': [{'message': {'content': 'hello world'}}]})
        self.assertEqual('hello world', text)

    def test_openai_extract_text_from_parts_content(self):
        provider = OpenAIChatProvider(OpenAIConfig(api_key='x', model='test-model'))
        text = provider._extract_text(
            {'choices': [{'message': {'content': [{'type': 'text', 'text': 'hello'}, {'type': 'text', 'text': 'world'}]}}]}
        )
        self.assertEqual('hello\nworld', text)

    def test_normalize_openai_base_url_appends_chat_completions_for_root_url(self):
        self.assertEqual(
            'https://api-inference.modelscope.cn/v1/chat/completions',
            _normalize_openai_base_url('https://api-inference.modelscope.cn/v1/'),
        )

    def test_normalize_openai_base_url_keeps_chat_completions_url(self):
        self.assertEqual(
            'https://api-inference.modelscope.cn/v1/chat/completions',
            _normalize_openai_base_url('https://api-inference.modelscope.cn/v1/chat/completions'),
        )

    def test_build_provider_defaults_to_evidence_only(self):
        with mock.patch.dict(os.environ, {}, clear=True):
            provider = build_provider_from_env()
        self.assertEqual('evidence_only', provider.provider_name)

    def test_build_provider_auto_selects_gemini_if_key_present(self):
        with mock.patch.dict(os.environ, {'GEMINI_API_KEY': 'abc123'}, clear=True):
            provider = build_provider_from_env()
        self.assertEqual('gemini', provider.provider_name)
        self.assertEqual('gemini-2.5-flash', provider.model_name)

    def test_build_provider_auto_selects_modelscope_if_token_present(self):
        with mock.patch.dict(os.environ, {'MODELSCOPE_ACCESS_TOKEN': 'abc123'}, clear=True):
            provider = build_provider_from_env()
        self.assertEqual('modelscope', provider.provider_name)
        self.assertEqual('Qwen/Qwen3.5-35B-A3B', provider.model_name)

    def test_build_provider_requires_key_for_gemini(self):
        with mock.patch.dict(os.environ, {'PILLTIME_LLM_PROVIDER': 'gemini'}, clear=True):
            with self.assertRaises(ProviderError):
                build_provider_from_env()

    def test_build_provider_requires_key_for_openai(self):
        with mock.patch.dict(os.environ, {'PILLTIME_LLM_PROVIDER': 'openai'}, clear=True):
            with self.assertRaises(ProviderError):
                build_provider_from_env()

    def test_build_provider_requires_token_for_modelscope(self):
        with mock.patch.dict(os.environ, {'PILLTIME_LLM_PROVIDER': 'modelscope'}, clear=True):
            with self.assertRaises(ProviderError):
                build_provider_from_env()


if __name__ == '__main__':
    unittest.main()
