"""Ortak LLM hataları.

Her sağlayıcı (Gemini, OpenAI, Azure) hatayı kendi biçiminde fırlatır. Üst katman (RAG API)
bunların hiçbirini bilmek zorunda kalmasın diye hepsi buradaki türlere çevrilir.
Hata türü, kullanıcıya ne söyleneceğini ve yeniden denemenin işe yarayıp yaramayacağını belirler.
"""


class LLMError(Exception):
    """Tüm LLM hatalarının atası. `retryable`: aynı isteği tekrar denemek mantıklı mı?"""

    retryable = False

    def __init__(self, message: str, *, status: int | None = None):
        super().__init__(message)
        self.status = status


class LLMAuthError(LLMError):
    """401/403: anahtar hatalı ya da yetkisiz. Tekrar denemek işe yaramaz."""


class LLMQuotaError(LLMError):
    """402: ödeme/kredi bitti. Kodda hata yok, faturalama düzeltilmeli."""


class LLMModelNotFoundError(LLMError):
    """404: model adı eskimiş ya da yanlış. `.env`'deki model adı değişmeli."""


class LLMBadRequestError(LLMError):
    """400 ve diğer 4xx: istek geçersiz (çok uzun, bozuk içerik...). Tekrar denemek işe yaramaz."""


class LLMRateLimitError(LLMError):
    """429: çok hızlı istek. Biraz bekleyip tekrar denenir."""

    retryable = True


class LLMUnavailableError(LLMError):
    """5xx ya da bağlantı kopması: sağlayıcı tarafında geçici sorun."""

    retryable = True


class LLMTimeoutError(LLMError):
    """Sağlayıcı süre içinde cevap vermedi."""

    retryable = True


def from_status(status: int, message: str) -> LLMError:
    """HTTP durum kodundan ortak hata türünü seçer (sağlayıcılar bunu paylaşır)."""
    text = f"HTTP {status}: {message}"
    if status in (401, 403):
        return LLMAuthError(text, status=status)
    if status == 402:
        return LLMQuotaError(text, status=status)
    if status == 404:
        return LLMModelNotFoundError(text, status=status)
    if status in (408, 504):
        return LLMTimeoutError(text, status=status)
    if status == 429:
        return LLMRateLimitError(text, status=status)
    if status >= 500:
        return LLMUnavailableError(text, status=status)
    return LLMBadRequestError(text, status=status)
