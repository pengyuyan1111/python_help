from dataclasses import dataclass


@dataclass
class CreateOrderPayload:
    customer_name: str
    phone: str
    address: str
    recognition_token: str


@dataclass
class LegacySubmitPayload:
    data: dict
