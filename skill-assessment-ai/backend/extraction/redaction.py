"""PII redaction before sending text to LLM."""
import re
from typing import Dict, List, Tuple


class PIIRedactor:
    """Redacts personally identifiable information from text."""

    def __init__(self):
        """Initialize redactor with regex patterns."""
        # Email pattern
        self.email_pattern = re.compile(
            r'\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b'
        )

        # Phone patterns (various formats)
        self.phone_patterns = [
            re.compile(r'\b\d{3}[-.\s]?\d{3}[-.\s]?\d{4}\b'),  # 123-456-7890
            re.compile(r'\b\(\d{3}\)\s?\d{3}[-.\s]?\d{4}\b'),  # (123) 456-7890
            re.compile(r'\b\+\d{1,3}[-.\s]?\d{3}[-.\s]?\d{3}[-.\s]?\d{4}\b'),  # +1-123-456-7890
        ]

        # SSN pattern
        self.ssn_pattern = re.compile(r'\b\d{3}-\d{2}-\d{4}\b')

        # Address patterns (simplified)
        self.address_pattern = re.compile(
            r'\b\d+\s+[A-Za-z\s]+(?:Street|St|Avenue|Ave|Road|Rd|Boulevard|Blvd|Lane|Ln|Drive|Dr|Court|Ct|Circle|Cir)\b',
            re.IGNORECASE
        )

    def redact(self, text: str) -> Tuple[str, Dict[str, List[str]]]:
        """
        Redact PII from text.

        Args:
            text: Input text that may contain PII

        Returns:
            Tuple of (redacted_text, redaction_map)
            redaction_map contains what was redacted for logging/auditing
        """
        redacted = text
        redaction_map: Dict[str, List[str]] = {
            "emails": [],
            "phones": [],
            "ssns": [],
            "addresses": []
        }

        # Redact emails
        emails = self.email_pattern.findall(redacted)
        if emails:
            redaction_map["emails"] = emails
            redacted = self.email_pattern.sub("[EMAIL_REDACTED]", redacted)

        # Redact phone numbers
        for pattern in self.phone_patterns:
            phones = pattern.findall(redacted)
            if phones:
                redaction_map["phones"].extend(phones)
                redacted = pattern.sub("[PHONE_REDACTED]", redacted)

        # Redact SSNs
        ssns = self.ssn_pattern.findall(redacted)
        if ssns:
            redaction_map["ssns"] = ssns
            redacted = self.ssn_pattern.sub("[SSN_REDACTED]", redacted)

        # Redact addresses
        addresses = self.address_pattern.findall(redacted)
        if addresses:
            redaction_map["addresses"] = addresses
            redacted = self.address_pattern.sub("[ADDRESS_REDACTED]", redacted)

        return redacted, redaction_map

    def has_pii(self, text: str) -> bool:
        """
        Check if text contains PII without redacting.

        Args:
            text: Input text to check

        Returns:
            True if PII is detected
        """
        if self.email_pattern.search(text):
            return True
        for pattern in self.phone_patterns:
            if pattern.search(text):
                return True
        if self.ssn_pattern.search(text):
            return True
        if self.address_pattern.search(text):
            return True
        return False
