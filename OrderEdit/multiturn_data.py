"""Generate follow-up examples for an equal-budget supervised comparison."""

import random

from conversation import turn_prompt
from pilot import gold_decision
from receipt import apply_decision
from training_data import MENUS


def followups(count, seed):
    rng = random.Random(seed)
    for index in range(count):
        (group, first, second), (other_group, third, fourth) = rng.sample(MENUS, 2)
        first_id, second_id, third_id, fourth_id = rng.sample(range(100, 1000), 4)
        original = [f"sku{first_id}", f"sku{second_id}"]
        replacement = [f"sku{third_id}", f"sku{fourth_id}"]
        items = list(zip(original + replacement, (first, second, third, fourth)))
        rng.shuffle(items)
        catalog = {item: {"name": name, "price_pkr": rng.randrange(100, 451, 25)}
                   for item, name in items}
        cart = {item: rng.randint(1, 6) for item, _ in items}
        amount = rng.randint(1, min(3, *[cart[item] for item in original]))
        request = rng.choice((
            f"{group} mein se {amount} kam kardo",
            f"Could you take {amount} {group} off?",
            f"{amount} {group} remove pls, baqi same",
        ))
        pending = {"request": request, "choices": list(reversed(original)) if rng.randrange(2) else original}
        variants = (
            ("resolve", rng.choice((f"{first}, please", f"woh {first} wala", f"{first} ki baat kar rhi hun")),
             f"{original[0]}={cart[original[0]] - amount}", None),
            ("cancel", rng.choice(("rehne do, order same hai", "drop that change pls", "na karen, sab sahi")), "-", None),
            ("replace_clear", rng.choice((f"Usko chhor dein, {third} ke 2 aur",
                                          f"New change instead: add 2 {third}")),
             f"{replacement[0]}={cart[replacement[0]] + 2}", None),
            ("replace_ambiguous", rng.choice((f"Sorry woh nahi, ek {other_group} aur add kr do",
                                              f"Scratch that, add one {other_group} to my order")),
             "?" + ",".join(replacement), "latest"),
            ("repeat", rng.choice(("options dobara bata den", "which options are there again?",
                                   "samajh nhi aya, names kia hain")), "?" + ",".join(original), "pending"),
        )
        family, message, label, scope = variants[index % len(variants)]
        decision = gold_decision(label)
        apply_decision(catalog, cart, decision)
        yield family, turn_prompt(catalog, cart, message, pending), {**decision, "question_scope": scope}
