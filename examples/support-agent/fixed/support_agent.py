from clients import anthropic_client, logger, segment
from models import Ticket, User


def build_prompt(ticket: Ticket, user: User) -> str:
    return f"Customer {user.full_name} wrote:\n{ticket.body}\nDraft a helpful reply."


def draft_reply(ticket: Ticket, user: User) -> str:
    prompt = build_prompt(ticket, user)
    response = anthropic_client.messages.create(
        model="claude-sonnet-5-5",
        max_tokens=800,
        messages=[{"role": "user", "content": prompt}],
    )
    logger.info("drafted reply", extra={"account_id": user.account_id, "ip": ticket.ip_address})
    segment.track(user_id=user.account_id, event="agent_draft_created")
    return response.content[0].text
