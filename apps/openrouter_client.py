#!/usr/bin/env python3
"""
OpenRouter API Client

This module provides a client wrapper for the OpenRouter API, which offers
unified access to multiple LLM providers including Google's Gemini models.

OpenRouter provides:
- OpenAI-compatible API interface
- Automatic failover to alternative models
- Transparent cost tracking
- Competitive pricing

Author: Claude Code
Date: 2025-11-07
"""

import os
import time
import json
import logging
from typing import Dict, List, Optional, Any, Tuple
from datetime import datetime
import requests
from functools import wraps

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


def retry_with_exponential_backoff(
    max_retries: int = 3,
    initial_delay: float = 1.0,
    exponential_base: float = 2.0,
    jitter: bool = True
):
    """
    Decorator for retrying functions with exponential backoff.

    Args:
        max_retries: Maximum number of retry attempts
        initial_delay: Initial delay in seconds
        exponential_base: Base for exponential backoff calculation
        jitter: Add random jitter to prevent thundering herd

    Returns:
        Decorated function with retry logic
    """
    def decorator(func):
        @wraps(func)
        def wrapper(*args, **kwargs):
            delay = initial_delay
            last_exception = None

            for attempt in range(max_retries + 1):
                try:
                    return func(*args, **kwargs)
                except (requests.exceptions.RequestException,
                        requests.exceptions.Timeout,
                        ConnectionError) as e:
                    last_exception = e

                    if attempt == max_retries:
                        logger.error(f"Max retries ({max_retries}) exceeded for {func.__name__}")
                        raise

                    # Calculate delay with exponential backoff
                    wait_time = delay * (exponential_base ** attempt)

                    # Add jitter if enabled
                    if jitter:
                        import random
                        wait_time *= (0.5 + random.random())

                    logger.warning(
                        f"Request failed (attempt {attempt + 1}/{max_retries + 1}): {str(e)}. "
                        f"Retrying in {wait_time:.2f}s..."
                    )
                    time.sleep(wait_time)

            raise last_exception

        return wrapper
    return decorator


class OpenRouterClient:
    """
    Client for interacting with OpenRouter API.

    OpenRouter provides unified access to multiple LLM providers including:
    - Google Gemini (2.5 Flash Lite, Pro, etc.)
    - OpenAI (GPT-4, GPT-3.5)
    - Anthropic (Claude)
    - And many more

    The client handles:
    - Authentication
    - Request/response formatting
    - Error handling and retries
    - Rate limiting
    - Cost tracking
    """

    BASE_URL = "https://openrouter.ai/api/v1"

    def __init__(
        self,
        api_key: Optional[str] = None,
        model: str = "google/gemini-2.5-flash-lite",
        timeout: int = 30,
        max_retries: int = 3,
        enable_logging: bool = True
    ):
        """
        Initialize OpenRouter client.

        Args:
            api_key: OpenRouter API key (reads from env if not provided)
            model: Model to use (default: Gemini 2.5 Flash Lite)
            timeout: Request timeout in seconds
            max_retries: Maximum retry attempts
            enable_logging: Enable request/response logging
        """
        self.api_key = api_key or os.getenv('OPENROUTER_API_KEY')
        if not self.api_key:
            raise ValueError(
                "OpenRouter API key not found. Set OPENROUTER_API_KEY environment "
                "variable or pass api_key parameter."
            )

        self.model = model
        self.timeout = timeout
        self.max_retries = max_retries
        self.enable_logging = enable_logging

        # Request tracking for cost analysis
        self.request_count = 0
        self.total_input_tokens = 0
        self.total_output_tokens = 0
        self.total_cost = 0.0
        self.requests_log = []

        # Rate limiting
        self.last_request_time = 0
        self.min_request_interval = 0.1  # Minimum 100ms between requests

        logger.info(f"OpenRouterClient initialized with model: {self.model}")

    def _get_headers(self) -> Dict[str, str]:
        """Get request headers with authentication."""
        return {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
            "HTTP-Referer": "https://github.com/productmatch",  # Optional: for rankings
            "X-Title": "Product Matcher"  # Optional: for rankings
        }

    def _rate_limit(self):
        """Enforce rate limiting between requests."""
        current_time = time.time()
        time_since_last_request = current_time - self.last_request_time

        if time_since_last_request < self.min_request_interval:
            sleep_time = self.min_request_interval - time_since_last_request
            time.sleep(sleep_time)

        self.last_request_time = time.time()

    @retry_with_exponential_backoff(max_retries=3)
    def _make_request(
        self,
        endpoint: str,
        data: Dict[str, Any]
    ) -> Dict[str, Any]:
        """
        Make HTTP request to OpenRouter API with retry logic.

        Args:
            endpoint: API endpoint path
            data: Request payload

        Returns:
            Dict: API response

        Raises:
            requests.exceptions.RequestException: On request failure
        """
        self._rate_limit()

        url = f"{self.BASE_URL}{endpoint}"
        headers = self._get_headers()

        if self.enable_logging:
            logger.debug(f"POST {url}")
            logger.debug(f"Payload: {json.dumps(data, indent=2)}")

        response = requests.post(
            url,
            headers=headers,
            json=data,
            timeout=self.timeout
        )

        # Check for HTTP errors
        response.raise_for_status()

        result = response.json()

        if self.enable_logging:
            logger.debug(f"Response: {json.dumps(result, indent=2)}")

        return result

    def _validate_response(self, response_text: str, finish_reason: Optional[str]) -> None:
        """
        Validate LLM response for common issues.

        Args:
            response_text: The response text from the LLM
            finish_reason: The finish reason from the API

        Raises:
            ValueError: If response is invalid
        """
        import logging
        logger = logging.getLogger(__name__)

        # Check for empty response
        if not response_text or not response_text.strip():
            raise ValueError("Empty response from LLM API")

        # Check for suspiciously short responses (< 50 chars for JSON responses)
        if len(response_text) < 50:
            logger.warning(
                f"Suspiciously short response ({len(response_text)} chars): {response_text}"
            )

        # Check for truncation
        if finish_reason == "length":
            logger.warning(
                f"Response may be truncated (finish_reason='length'). "
                f"Response length: {len(response_text)} chars. "
                f"Consider increasing max_tokens parameter."
            )

        # Check for basic JSON structure markers
        if "{" in response_text or "[" in response_text:
            # Looks like JSON, check basic structure
            open_braces = response_text.count("{")
            close_braces = response_text.count("}")
            open_brackets = response_text.count("[")
            close_brackets = response_text.count("]")

            if open_braces > close_braces + 5 or open_brackets > close_brackets + 5:
                logger.warning(
                    f"Response appears to have unclosed structures: "
                    f"{{:{open_braces} vs }}:{close_braces}, "
                    f"[:{open_brackets} vs ]:{close_brackets}"
                )

    def chat_completion(
        self,
        messages: List[Dict[str, str]],
        temperature: float = 0.7,
        max_tokens: Optional[int] = None,
        top_p: float = 1.0,
        **kwargs
    ) -> Tuple[str, Dict[str, Any]]:
        """
        Create a chat completion using OpenRouter.

        Args:
            messages: List of message dicts with 'role' and 'content'
            temperature: Sampling temperature (0.0 to 2.0)
            max_tokens: Maximum tokens to generate
            top_p: Nucleus sampling parameter
            **kwargs: Additional model-specific parameters

        Returns:
            Tuple[str, Dict]: (response_text, metadata)
            metadata includes: model, tokens, cost, etc.

        Raises:
            requests.exceptions.RequestException: On API error
        """
        data = {
            "model": self.model,
            "messages": messages,
            "temperature": temperature,
            "top_p": top_p,
        }

        if max_tokens:
            data["max_tokens"] = max_tokens

        # Add any additional parameters
        data.update(kwargs)

        try:
            result = self._make_request("/chat/completions", data)

            # Extract response
            choice = result.get("choices", [{}])[0]
            response_text = choice.get("message", {}).get("content", "")

            # Validate response before returning
            finish_reason = choice.get("finish_reason")
            self._validate_response(response_text, finish_reason)

            # Extract usage information
            usage = result.get("usage", {})
            input_tokens = usage.get("prompt_tokens", 0)
            output_tokens = usage.get("completion_tokens", 0)
            total_tokens = usage.get("total_tokens", 0)

            # Track usage
            self.request_count += 1
            self.total_input_tokens += input_tokens
            self.total_output_tokens += output_tokens

            # Calculate cost (these are approximate rates for Gemini Flash 1.5)
            # OpenRouter pricing: https://openrouter.ai/models
            input_cost = (input_tokens / 1_000_000) * 0.075  # $0.075 per 1M input tokens
            output_cost = (output_tokens / 1_000_000) * 0.30  # $0.30 per 1M output tokens
            request_cost = input_cost + output_cost
            self.total_cost += request_cost

            # Build metadata
            metadata = {
                "model": result.get("model", self.model),
                "input_tokens": input_tokens,
                "output_tokens": output_tokens,
                "total_tokens": total_tokens,
                "cost": request_cost,
                "finish_reason": choice.get("finish_reason"),
                "timestamp": datetime.now().isoformat()
            }

            # Log request for tracking
            self.requests_log.append({
                "timestamp": metadata["timestamp"],
                "input_tokens": input_tokens,
                "output_tokens": output_tokens,
                "cost": request_cost,
                "model": metadata["model"]
            })

            if self.enable_logging:
                logger.info(
                    f"Completion: {input_tokens} input + {output_tokens} output tokens "
                    f"= ${request_cost:.6f}"
                )

            return response_text, metadata

        except requests.exceptions.HTTPError as e:
            logger.error(f"HTTP error: {e.response.status_code} - {e.response.text}")
            raise
        except Exception as e:
            logger.error(f"Unexpected error: {str(e)}")
            raise

    def get_usage_stats(self) -> Dict[str, Any]:
        """
        Get usage statistics for this client session.

        Returns:
            Dict: Usage statistics including token counts and costs
        """
        return {
            "request_count": self.request_count,
            "total_input_tokens": self.total_input_tokens,
            "total_output_tokens": self.total_output_tokens,
            "total_tokens": self.total_input_tokens + self.total_output_tokens,
            "total_cost": self.total_cost,
            "avg_cost_per_request": self.total_cost / self.request_count if self.request_count > 0 else 0,
            "model": self.model
        }

    def reset_usage_stats(self):
        """Reset usage statistics."""
        self.request_count = 0
        self.total_input_tokens = 0
        self.total_output_tokens = 0
        self.total_cost = 0.0
        self.requests_log = []
        logger.info("Usage statistics reset")

    def export_usage_log(self, filepath: str):
        """
        Export detailed usage log to JSON file.

        Args:
            filepath: Path to save JSON file
        """
        log_data = {
            "summary": self.get_usage_stats(),
            "requests": self.requests_log
        }

        with open(filepath, 'w', encoding='utf-8') as f:
            json.dump(log_data, f, indent=2, ensure_ascii=False)

        logger.info(f"Usage log exported to {filepath}")


def test_client():
    """Test the OpenRouter client with a simple request."""
    print("Testing OpenRouter Client...")
    print("=" * 80)

    try:
        client = OpenRouterClient()

        messages = [
            {"role": "system", "content": "You are a helpful assistant."},
            {"role": "user", "content": "Say 'Hello, OpenRouter!' in Thai."}
        ]

        print("\nSending test request...")
        response, metadata = client.chat_completion(messages, temperature=0.7)

        print("\nResponse:")
        print(response)
        print("\nMetadata:")
        print(json.dumps(metadata, indent=2))

        print("\nUsage Stats:")
        print(json.dumps(client.get_usage_stats(), indent=2))

        print("\n" + "=" * 80)
        print("Test completed successfully!")

    except Exception as e:
        print(f"\nError: {str(e)}")
        print("\nMake sure you have:")
        print("1. Set OPENROUTER_API_KEY environment variable")
        print("2. Have a valid OpenRouter API key from https://openrouter.ai/keys")
        return False

    return True


if __name__ == '__main__':
    test_client()
