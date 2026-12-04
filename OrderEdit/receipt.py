"""Apply a model decision to a draft order without letting it set prices."""

from dataclasses import dataclass, field


def apply_decision(catalog: dict, cart: dict, decision: object) -> dict:
    if not isinstance(decision, dict) or set(decision) != {"action", "updates", "choices"}:
        raise ValueError("Expected an action, updates and choices")
    action, updates, choices = (decision[key] for key in ("action", "updates", "choices"))
    if not isinstance(updates, dict) or not isinstance(choices, list):
        raise ValueError("Expected a map of updates and a list of choices")
    if action == "ask":
        if updates or len(choices) < 2 or any(
            not isinstance(choice, str) or choice not in catalog for choice in choices
        ) or len(set(choices)) != len(choices):
            raise ValueError("A question needs distinct catalog choices and no updates")
        return dict(cart)
    if action == "noop":
        if updates or choices:
            raise ValueError("A no-op cannot have updates or choices")
        return dict(cart)
    if action != "edit" or not updates or choices:
        raise ValueError("An edit needs updates and no choices")
    updated = dict(cart)
    for item, quantity in updates.items():
        if item not in catalog or type(quantity) is not int or not 0 <= quantity <= 99:
            raise ValueError("Invalid item or quantity")
        if quantity:
            updated[item] = quantity
        else:
            updated.pop(item, None)
    if updated == cart:
        raise ValueError("Use noop when the draft is already correct")
    return updated


def render_receipt(catalog: dict, cart: dict) -> dict:
    lines = [
        {"id": item, "name": catalog[item]["name"], "quantity": quantity,
         "subtotal_pkr": quantity * catalog[item]["price_pkr"]}
        for item, quantity in sorted(cart.items())
    ]
    return {"lines": lines, "total_pkr": sum(line["subtotal_pkr"] for line in lines)}


@dataclass
class DraftOrder:
    catalog: dict
    cart: dict
    processed: set[str] = field(default_factory=set)

    def receive(self, message_id: str, decision: dict) -> dict:
        if message_id not in self.processed:
            self.cart = apply_decision(self.catalog, self.cart, decision)
            self.processed.add(message_id)
        return render_receipt(self.catalog, self.cart)
