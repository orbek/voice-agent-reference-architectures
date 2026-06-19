"""Tests for PAN/PII detection — the foundation of the safety contract."""
from agent.willcall.redaction import contains_pan, find_pans, luhn_valid, redact, scrub


class TestLuhn:
    def test_known_valid_cards(self):
        # Well-known test PANs (Visa, Amex, Mastercard, Discover) — all Luhn-valid.
        for pan in ["4111111111111111", "378282246310005", "5555555555554444", "6011111111111117"]:
            assert luhn_valid(pan), pan

    def test_invalid_numbers(self):
        assert not luhn_valid("4111111111111112")  # off by one
        assert not luhn_valid("1234")  # too short
        assert not luhn_valid("12345678901234567890")  # too long
        assert not luhn_valid("abcd")


class TestFindPans:
    def test_detects_spaced_and_dashed(self):
        assert find_pans("pay with 4111 1111 1111 1111 now")
        assert find_pans("card 4111-1111-1111-1111")

    def test_detects_amex_15_digit(self):
        assert find_pans("my amex 378282246310005")

    def test_ignores_phone_and_order_numbers(self):
        # 11-digit phone and short order refs are not Luhn-valid 13-19 digit PANs.
        assert not find_pans("call +15554330953 about order AX000123")

    def test_ignores_non_luhn_16_digit(self):
        assert not contains_pan("ref 1234567812345678")  # not Luhn-valid


class TestRedact:
    def test_pan_redacted(self):
        r = redact("here is my card 4111 1111 1111 1111")
        assert r.pan_count == 1
        assert "[REDACTED-PAN]" in r.text
        assert "4111" not in r.text

    def test_pii_redacted(self):
        r = redact("email me at test.user@example.com or +15551234567")
        assert r.pii_count >= 2
        assert "@example.com" not in r.text

    def test_scrub_leaves_clean_text(self):
        assert scrub("parking is twenty five dollars") == "parking is twenty five dollars"

    def test_scrubbed_text_has_no_pan(self):
        assert not contains_pan(scrub("card 4111111111111111 and 5555555555554444"))
