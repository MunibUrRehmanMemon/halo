# Independent bilingual evaluation

Ask at least three fluent Roman Urdu and English speakers to contribute roughly 20 imagined customer conversations each. Ask a second speaker to review the expected changes. Use invented menus and order details so the examples can be released with permission. A first reviewer should see only the task description and input format. Keep model predictions, training rows and project-authored example wording out of that review.

1. Write each menu, starting receipt and two to four customer turns. Use the spelling and mix of languages you would use in a chat with a local merchant. Give each item a stable identifier and price. Include both clear and ambiguous requests.
2. Include several conversations where a customer answers a question, cancels an outstanding request or starts a new request that itself needs clarification. Include direct quantity changes, substitutions and edits to multiple items. Write the starting receipt and expected changes first. Related scenarios should share a group ID.
3. For every turn, record the expected action, final quantities for changed items, and acceptable clarification choices. Use the exact candidate set when it is clear. Ask a second speaker to resolve disagreements before looking at predictions. Exclude unsettled items and report how many were excluded.
4. Assign an anonymous reviewer code and record whether the author permits the invented chat to appear in the public dataset. Freeze the cases, labels and file checksum. Use the held-out file once with the selected candidate and the frozen adapter. Report the number of speakers and scenario groups, final receipt accuracy, all-turn correctness, premature mutations and needless questions.

## File format

Each JSONL record has `id`, `group`, `branch`, `catalog`, `cart` and `turns`. The catalog maps item IDs to `name` and integer `price_pkr`. The cart maps item IDs to positive integer counts. A turn has `message` and a `gold` decision. A decision has `action` (`edit`, `ask` or `noop`), `updates` (changed IDs and final counts) and `choices` (candidate IDs). A follow-up question can add `question_scope` set to `pending` or `latest`.

Validate the file before serving the two models.

```bash
python OrderEdit/branching_eval.py --cases bilingual-blind.jsonl --validate
```
