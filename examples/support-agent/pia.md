# PIA-142: AI support agent (fictional example)

**Owner:** Privacy Engineering · **Status:** Approved · **Company:** Acme Support Cloud (fictional)

## 1. Summary
We are launching an AI agent that drafts replies to customer support tickets.
A human support specialist reviews every draft before it is sent.

## 2. Data inventory
Ticket text, customer full name, customer email, internal account ID and request IP address.
Payment data (card last 4) and date of birth are **out of scope** for this launch.

## 3. Approved data uses

### 3.1 Drafting replies with an LLM
Ticket text and the customer's full name are sent to our LLM provider (Anthropic)
to draft a reply. Data is used for inference only and is not used to train models.
Provider retention is at most 30 days. Legal basis: performance of contract.

### 3.2 Operational logging
Account ID and request IP address may be logged to Datadog for debugging and
incident response, retained 15 days. **Email addresses must not be logged.**
Legal basis: legitimate interests.

### 3.3 Product analytics
Account ID only (no direct identifiers) may be sent to Segment to measure agent
adoption, retained 180 days. Legal basis: legitimate interests.

### 3.4 Ticket storage
Ticket text, full name, email and account ID are stored in our primary database
for up to 365 days to provide the support service. Legal basis: contract.

## 4. Risks and mitigations
- LLM output may include personal data in drafts: human review before send.
- Prompt injection could exfiltrate data via tools: the agent has no tools that
  read billing or identity data in this launch.

## 5. Out of scope
Marketing uses, model training, and any processing of payment data.
