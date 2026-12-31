from clients import db
from models import Ticket, User


def save_ticket(ticket: Ticket, user: User) -> None:
    db.insert(
        "tickets",
        {"body": ticket.body, "account_id": user.account_id,
         "full_name": user.full_name, "email": user.email},
    )
