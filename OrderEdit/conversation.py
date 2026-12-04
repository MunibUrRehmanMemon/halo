"""Process a follow-up against a draft receipt and its outstanding question."""

from dataclasses import dataclass, field

from pilot import DECISION_PROMPT, SCHEMA, prompt_messages, request_completion
from receipt import apply_decision, render_receipt

FOLLOW_UP = """A pending question contains a previous request and each candidate item.
If the latest message answers that question, apply the previous request to the chosen item.
If it cancels the request, leave the order unchanged. A new, self-contained request takes priority."""


@dataclass
class Session:
    catalog: dict
    cart: dict
    pending: dict | None = None
    processed: dict = field(default_factory=dict)

    def submit(self, message_id, message, predict):
        if message_id in self.processed:
            return self.processed[message_id]
        proposal = predict(self.catalog, dict(self.cart), message, self.pending)
        result = {"message": message, "proposal": proposal, "choices": [],
                  "before": render_receipt(self.catalog, self.cart)}
        try:
            self.cart = apply_decision(self.catalog, self.cart, proposal)
        except ValueError as error:
            result.update(action="invalid", error=str(error))
        else:
            result["action"] = proposal["action"]
            if proposal["action"] == "ask":
                request = self.pending["request"] if self.pending else message
                result["choices"] = [self.catalog[item]["name"] for item in proposal["choices"]]
                self.pending = {"request": request, "choices": proposal["choices"]}
            else:
                self.pending = None
        result["receipt"] = render_receipt(self.catalog, self.cart)
        self.processed[message_id] = result
        return result


def predict_turn(url, model, seed, catalog, cart, message, pending):
    system = DECISION_PROMPT
    if pending:
        import json
        system += "\n" + FOLLOW_UP
        message = json.dumps({"pending_question": pending, "latest_customer_message": message},
                             ensure_ascii=False)
    messages = prompt_messages(catalog, cart, message, system)
    return request_completion(url, model, messages, SCHEMA, seed)
