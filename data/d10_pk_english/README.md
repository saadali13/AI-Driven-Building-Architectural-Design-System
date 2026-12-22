# Pakistani-English requirement messages

`messages.jsonl`: 240 synthetic client messages written the way Pakistani clients write (AOA, 'bed with attach bath', 'drawing dining', 'double story', 'servant quarter', crore/lakh budgets, Roman Urdu mix), each with the expected spec. Use for parser tests and few-shot examples, not as facts.

`lexicon.json`: local term -> standard spec term (also used by the RAG tokenizer).

Note: Bahria Town Lahore appears in messages; the system has no Bahria Lahore rules and must say so.
