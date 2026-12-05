"""Process a follow-up against a draft receipt and its outstanding question."""

from dataclasses import dataclass, field
import json

from pilot import DECISION_PROMPT, SCHEMA, prompt_messages, request_completion
from receipt import apply_decision, render_receipt

FOLLOW_UP = """A pending question contains a previous request and each candidate item.
If the latest message answers that question, apply the previous request to the chosen item.
If it cancels the request, leave the order unchanged. A new, self-contained request takes priority.
Include question_scope. For ask, use pending if the previous request still needs clarification,
or latest if the new request needs clarification. For edit or noop, use null."""
FOLLOW_UP_SCHEMA = {
    **SCHEMA,
    "properties": {**SCHEMA["properties"], "question_scope": {"enum": ["pending", "latest", None]}},
    "required": [*SCHEMA["required"], "question_scope"],
}


@dataclass
class Session:
    catalog: dict
    cart: dict
    pending: dict | None = None
    processed: dict = field(default_factory=dict)

    def submit(self, message_id, message, predict):
        if message_id in self.processed:
            return self.processed[message_id]
        prediction = predict(self.catalog, dict(self.cart), message, self.pending)
        scoped = isinstance(prediction, dict) and "question_scope" in prediction
        proposal = prediction.copy() if scoped else prediction
        scope = proposal.pop("question_scope") if scoped else "latest"
        result = {"message": message, "proposal": proposal, "choices": [],
                  "before": render_receipt(self.catalog, self.cart)}
        try:
            if scoped:
                valid_scopes = ("pending", "latest") if proposal.get("action") == "ask" else (None,)
                if scope not in valid_scopes or (scope == "pending" and self.pending is None):
                    raise ValueError("Invalid clarification scope")
            self.cart = apply_decision(self.catalog, self.cart, proposal)
        except ValueError as error:
            result.update(action="invalid", error=str(error))
        else:
            result["action"] = proposal["action"]
            if proposal["action"] == "ask":
                request = self.pending["request"] if scope == "pending" else message
                result["choices"] = [self.catalog[item]["name"] for item in proposal["choices"]]
                self.pending = {"request": request, "choices": list(proposal["choices"])}
            else:
                self.pending = None
        result["receipt"] = render_receipt(self.catalog, self.cart)
        result["pending"] = self.pending
        self.processed[message_id] = result
        return result


def turn_prompt(catalog, cart, message, pending):
    if pending is None:
        return prompt_messages(catalog, cart, message, DECISION_PROMPT)
    context = json.dumps({"pending_question": pending, "latest_customer_message": message},
                         ensure_ascii=False)
    system = DECISION_PROMPT.replace("Return JSON with exactly three fields: action, updates and choices.",
                                     "Return action, updates, choices, and question_scope.")
    return prompt_messages(catalog, cart, context, system + "\n" + FOLLOW_UP)


def predict_turn(url, model, seed, catalog, cart, message, pending):
    return request_completion(url, model, turn_prompt(catalog, cart, message, pending),
                              FOLLOW_UP_SCHEMA if pending else SCHEMA, seed)
