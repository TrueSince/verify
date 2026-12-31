from dataclasses import dataclass


@dataclass
class User:
    account_id: str
    full_name: str
    email: str
    phone_number: str          # not in the data registry -> flagged by the scanner
    date_of_birth: str
    card_last4: str
    password_hash: str


@dataclass
class Ticket:
    id: str
    body: str
    ip_address: str
