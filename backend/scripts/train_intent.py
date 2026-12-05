"""Fine-tune a BERT intent classifier for the EduGuide chat.

The model only predicts the *intent label* that ``app.services.intent``
hands to the chat orchestrator. Requirement extraction (opportunity types,
purpose, destination) stays in the deterministic rules, as do eligibility,
match scores and rankings.

Training examples are generated from curated templates so the labels match
the exact ``INTENT_*`` constants used by the application. The trained model
is written to ``models/intent_classifier/`` where ``app.services.bert_intent``
loads it; until then the application keeps using the rule-based engine.

Usage::

    python -m scripts.train_intent
    python -m scripts.train_intent --epochs 2 --base-model prajjwal1/bert-tiny
"""

from __future__ import annotations

import argparse
import random
from pathlib import Path

from app.services.intent import (
    INTENT_ASK_ABOUT,
    INTENT_CHANGE_REQUIREMENT,
    INTENT_COMPARE,
    INTENT_EXPLAIN,
    INTENT_FIND,
    INTENT_GREETING,
    INTENT_HELP,
    INTENT_KNOWLEDGE,
    INTENT_PROFILE_UPDATE,
    INTENT_UNKNOWN,
)

BACKEND_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_OUTPUT = BACKEND_ROOT / "models" / "intent_classifier"

# ---------------------------------------------------------------------------
# Training templates
# ---------------------------------------------------------------------------

TEMPLATES: dict[str, list[str]] = {
    INTENT_GREETING: [
        "hi",
        "hello",
        "hey",
        "hii",
        "heyy",
        "namaste",
        "namaskar",
        "hi there",
        "hello there",
        "hey there",
        "good morning",
        "good afternoon",
        "good evening",
        "morning",
        "evening",
        "hola",
        "howdy",
        "yo",
        "greetings",
        "hi team",
        "hello everyone",
        "hey hi",
        "hi hi",
        "ok hello",
        "hello good morning",
        "namaste ji",
        "hiya",
        "heyy there",
        "hi how are you",
        "hello how are you",
        "hey what's up",
    ],
    INTENT_FIND: [
        "I need a scholarship",
        "I need an education loan",
        "show me government schemes",
        "looking for scholarships",
        "looking for a student loan",
        "can you find fellowships for me",
        "I want to apply for a grant",
        "show me everything",
        "find me some grants",
        "I'm searching for financial help for college",
        "any scholarships available for bsc students",
        "please show me funding options",
        "I need money for my studies",
        "help me fund my engineering degree",
        "are there any schemes for girls",
        "merit scholarships",
        "I want help paying my tuition",
        "search for phd stipends",
        "help me get financial aid",
        "I am looking for a scholarship",
        "i need some funding for my course",
        "do you have any education loans",
        "show available fellowships",
        "what scholarships can I get",
        "where can I find a student loan",
        "i want a government scheme for my studies",
        "need help with college fees",
        "looking to fund my masters",
        "I want to find a grant for research",
        "can you show me some options",
        "i really need a scholarship for btech",
        "are there loans for higher studies",
        "find scholarships for obc students",
        "i am searching for some financial support",
        "kindly show me the schemes",
        "i want funding for my pg",
        "help me find something for my daughter",
        "any aid for single girl child",
        "i need support for my tuition fees",
        "please suggest funding options",
        "what financial help is there",
        "i want to study but i have no money",
        "show me anything that can help me study",
        "scholorship",
        "scamships",
        "I need an edcation loan",
        "show me schmes",
        "looking for scholarshps",
        "i want a sholarship for my course",
        "funding for my studies abroad",
        "I need a loan to study overseas",
        "any fellowship for research work",
        "grant for my startup studies",
        "i need something to pay my fees",
        "help me with funding for college",
        "list all scholarships",
        "what kind of loans do you have",
        "show fellowships and grants",
        "i want to check eligibility for schemes",
        "find me something in tamil nadu",
        "are there any state schemes for me",
        "i need a scholarship for my msc",
        "pls find a loan for me",
        "need an education loan asap",
        "i am looking for grants",
        "can i get any scholarship",
        "how do i find a scholarship",
    ],
    INTENT_PROFILE_UPDATE: [
        "I'm doing MSc Data Analytics",
        "I scored 82%",
        "my family income is 2.5 lakhs",
        "I am 21 years old",
        "I study in Tamil Nadu",
        "I'm a female student",
        "I belong to OBC category",
        "I live in a village",
        "my percentage is 90",
        "I'm pursuing BTech",
        "I'm from Kerala",
        "I study at a private college",
        "my annual income is 400000",
        "I am22",
        "my marks are 78 percent",
        "I am doing my BSc",
        "i'm a guy from delhi",
        "I am in final year of MBA",
        "my family earns 6 lakh per year",
        "i belong to scheduled caste",
        "i am a student from a government college",
        "my percentage is 85.5",
        "i scored 92 in my boards",
        "i am 19",
        "i am pursuing diploma in civil engineering",
        "my income is 3 lakhs",
        "we earn around 2 lakh annually",
        "i am from a rural area",
        "i live in a city",
        "i am a pwd candidate",
        "i am physically challenged",
        "i am doing phd in chemistry",
        "i study in karnataka",
        "currently i am doing bca",
        "i am in second year of engineering",
        "i completed my ma english",
        "i am an obc candidate",
        "my caste is general",
        "i am a minority student",
        "i am 24 years old",
        "age is 20",
        "my age is 18",
        "i study in a private university",
        "my institution is government aided",
        "i am from a backward class family",
        "i am female",
        "i am male",
        "i'm a girl",
        "my score is 76%",
        "i got 88 percent",
        "family income 1.2 lakh",
        "i am doing my masters",
        "i am pursuing btech in cse",
        "i study computer science",
        "i am from bihar",
        "i live in rajasthan",
        "i am doing mca",
        "i am in 12th standard",
        "i completed higher secondary",
        "my percentage last year was 81",
        "i am a research scholar",
        "i am pursuing phd",
        "i am from a small village in odisha",
    ],
    INTENT_ASK_ABOUT: [
        "tell me about the CSSS scholarship",
        "what is the post matric scholarship",
        "details about that scheme",
        "more about the education loan",
        "learn more about the fellowship",
        "what's the Maulana Azad scholarship",
        "tell me about it",
        "what is that grant",
        "tell me about this opportunity",
        "what is the begum hazrat mahal scholarship",
        "more details about the scheme",
        "can you tell me about csss",
        "what is central sector scheme",
        "tell me about the loan you mentioned",
        "i want to know about the fellowship",
        "what about the scholarship details",
        "explain the scheme details",
        "give me information about it",
        "what can you tell me about this",
        "tell me about post matric scholarship for sc",
        "what is this scheme about",
        "more info on the education loan",
        "tell me more about csss",
        "details of the grant",
        "what is it about",
        "describe the scholarship",
        "tell me about the government scheme",
        "what are the details of this opportunity",
        "tell me about national fellowship",
        "what is the concept of this scheme",
        "tell me about that",
        "what's that scheme",
        "tell me about the benefits",
    ],
    INTENT_EXPLAIN: [
        "why did you recommend this?",
        "how did you rank these?",
        "why is this the best match",
        "explain why you scored it that way",
        "what made this a good match",
        "can you walk me through the ranking",
        "why does this rank first",
        "why did you pick this one",
        "how did you choose these",
        "why is this recommended for me",
        "what is the reason for this ranking",
        "why am I seeing this",
        "why these results",
        "how did you decide the score",
        "why did you give it 90 percent",
        "what criteria did you use",
        "explain your reasoning",
        "why is this number one",
        "how did you come up with this",
        "why this order",
        "why did you select this",
        "what makes this a match",
        "how did you evaluate me",
        "why is this a good fit",
        "reason for this suggestion",
        "why do you think i qualify",
        "how did you work that out",
        "why am i eligible",
        "why did you suggest this",
        "what made you choose it",
        "how do you score these",
    ],
    INTENT_COMPARE: [
        "compare scholarships and loans",
        "what's the difference between CSSS and post matric",
        "which is better for me",
        "scholarships vs education loans",
        "compare the two options",
        "which one should I choose",
        "compare these schemes",
        "what is the difference between them",
        "which is better a loan or a scholarship",
        "difference between fellowship and grant",
        "compare csss with post matric",
        "which should i go for",
        "which one is worth it",
        "help me compare them",
        "compare the benefits",
        "are these two the same",
        "how do they differ",
        "compare central and state schemes",
        "which option suits me better",
        "loan vs grant which is better",
        "compare education loan and scholarship",
        "what would you pick",
        "compare the eligibility",
        "which one is easier to get",
        "difference between the two scholarships",
        "compare these two options for me",
        "which is a better deal",
        "pls compare them",
        "compare",
        "versus the other one",
        "how do the two compare",
    ],
    INTENT_CHANGE_REQUIREMENT: [
        "actually, I need an education loan instead",
        "wait, let's look at fellowships",
        "switch to government schemes",
        "no, I don't want scholarships",
        "I'd rather have grants",
        "change that to loans",
        "let's do fellowships instead",
        "not scholarships, I meant loans",
        "what about education loans",
        "actually change it to scholarships",
        "forget the loan, show me scholarships",
        "i want to change my preference",
        "instead of grants show me schemes",
        "wait i changed my mind",
        "let's try government schemes now",
        "no no i need a loan not a scholarship",
        "i don't want a grant anymore",
        "switch it to fellowships",
        "actually show me something else",
        "change my search to education loans",
        "i'd like to look at grants instead",
        "hold on i need something different",
        "rather than scholarships i want loans",
        "make that fellowships",
        "let's not do scholarships",
        "i changed my requirement",
        "update it to government schemes",
        "go with education loans instead",
        "wait give me loans",
        "i do not want scholarships",
        "instead show me the loans",
        "what about fellowships",
        "change to scholarships",
        "scratch that show me grants",
    ],
    INTENT_HELP: [
        "what can you do?",
        "help",
        "how does this work",
        "how do I use this",
        "what kinds of things can you help with",
        "can you help me",
        "how should I start",
        "help me",
        "what do you offer",
        "how does this app work",
        "tell me what you can do",
        "i need help",
        "how does it work",
        "what features do you have",
        "how can i use this",
        "guide me",
        "what am i supposed to do here",
        "how do i begin",
        "can you guide me",
        "how to use this",
        "what should i do first",
        "any instructions",
        "how does this site work",
        "what all can you do",
        "how can you help me",
        "can you assist me",
        "what is this about",
        "i don't know how to start",
        "how to proceed",
        "explain how this works",
    ],
    INTENT_KNOWLEDGE: [
        "what is the last date to apply",
        "documents required for the scholarship",
        "who is eligible for the CSSS scheme",
        "what are the eligibility criteria",
        "how much money does it give",
        "what's the deadline for post matric",
        "is there an age limit",
        "how do I apply",
        "what benefits does this offer",
        "how much income is allowed",
        "what percentage is required",
        "what is the deadline",
        "which documents do I need",
        "who can apply for this",
        "what is the selection process",
        "how many marks are needed",
        "what is the income ceiling",
        "is there a fee reimbursement",
        "how long is the course covered",
        "what is the renewal policy",
        "does it cover hostel fees",
        "what is the application process",
        "when does it close",
        "what is the maximum amount",
        "is the scholarship renewable",
        "what age is required",
        "can final year students apply",
        "do i need a caste certificate",
        "what is the family income limit",
        "how do they select candidates",
        "what is the bank interest rate",
        "is collateral required for the loan",
        "what is the repayment period",
        "what is the moratorium period",
        "how much loan can i get",
        "what is the eligibility for this scheme",
        "how do i check my status",
        "what is the official website",
        "is there an application fee",
        "what is the scholarship amount",
    ],
    INTENT_UNKNOWN: [
        "asdfghjkl qwerty",
        "what's the weather today",
        "tell me a joke",
        "banana apple orange",
        "1234567890",
        "lorem ipsum dolor sit amet",
        "the quick brown fox",
        "play some music",
        "who will win the match",
        "qwertyuiop",
        "blah blah blah",
        "send me the invoice",
        "happy birthday",
        "zzz zzz zzz",
        "ok",
        "nice",
        "thanks bye",
        "good night",
        "lol",
        "what time is it",
        "who is the president",
        "tell me a story",
        "i am bored",
        "random text here",
        "xyzzy",
        "asdf123",
        "hmm",
        "k",
        "yes",
        "no",
        "what",
        "test test",
        "hello world program",
        "convert to pdf",
        "what is the capital of france",
        "play cricket",
        "i like pizza",
        "call me tomorrow",
        "delete my account",
    ],
}

#: Filler phrases mixed into templates to make phrasing more natural.
_PREFIXES = ["", "", "", "please ", "can you ", "i want to ", "pls ", "kindly "]
_SUFFIXES = ["", "", "", " please", " thanks", "!", "?", "."]

#: Common typing errors used to make the classifier robust to typos.
_TYPO_MAP = {
    "scholarship": "scholorship",
    "education": "edcation",
    "scheme": "schem",
    "government": "goverment",
    "fellowship": "feelowship",
    "eligible": "elgible",
    "percentage": "percentge",
    "income": "inocme",
}


def _mutate(text: str, rng: random.Random) -> str:
    """Apply a light, realistic variation to a template."""
    roll = rng.random()
    if roll < 0.35:
        text = rng.choice(_PREFIXES) + text
    elif roll < 0.6:
        text = text + rng.choice(_SUFFIXES)
    if rng.random() < 0.15:
        for word, typo in _TYPO_MAP.items():
            if word in text.lower() and rng.random() < 0.5:
                index = text.lower().index(word)
                text = text[:index] + typo + text[index + len(word):]
                break
    if rng.random() < 0.1:
        text = text.upper()
    elif rng.random() < 0.1:
        text = text.lower()
    return text


def build_dataset(samples_per_class: int, seed: int = 42) -> tuple[list[str], list[str]]:
    """Return (texts, labels) built from the templates."""
    rng = random.Random(seed)
    texts: list[str] = []
    labels: list[str] = []
    for label, templates in TEMPLATES.items():
        if not templates:  # pragma: no cover - defensive
            continue
        for index in range(samples_per_class):
            base = templates[index % len(templates)]
            texts.append(_mutate(base, rng) if index >= len(templates) else base)
            labels.append(label)
    paired = list(zip(texts, labels))
    rng.shuffle(paired)
    texts, labels = zip(*paired)
    return list(texts), list(labels)


def train(
    base_model: str,
    output_dir: Path,
    epochs: float,
    samples_per_class: int,
    batch_size: int,
    max_length: int,
    seed: int,
) -> dict:
    """Fine-tune the model and return evaluation metrics."""
    import numpy as np
    import torch
    from sklearn.metrics import accuracy_score, classification_report
    from torch.utils.data import Dataset
    from transformers import (
        AutoModelForSequenceClassification,
        AutoTokenizer,
        DataCollatorWithPadding,
        Trainer,
        TrainingArguments,
        set_seed,
    )

    set_seed(seed)
    texts, labels = build_dataset(samples_per_class, seed)

    label_list = sorted(set(labels))
    label2id = {name: i for i, name in enumerate(label_list)}
    id2label = {i: name for name, i in label2id.items()}
    encoded_labels = [label2id[label] for label in labels]

    # Deterministic train/eval split (kept dependency-free on purpose).
    indices = list(range(len(texts)))
    random.Random(seed).shuffle(indices)
    eval_count = max(1, int(len(indices) * 0.15))
    eval_indices, train_indices = indices[:eval_count], indices[eval_count:]

    tokenizer = AutoTokenizer.from_pretrained(base_model)
    model = AutoModelForSequenceClassification.from_pretrained(
        base_model,
        num_labels=len(label_list),
        id2label=id2label,
        label2id=label2id,
    )

    class IntentDataset(Dataset):
        """Tokenised intent dataset for the HuggingFace Trainer."""

        def __init__(self, positions: list[int]) -> None:
            self._encodings = tokenizer(
                [texts[i] for i in positions],
                truncation=True,
                max_length=max_length,
            )
            self._labels = [encoded_labels[i] for i in positions]

        def __len__(self) -> int:
            return len(self._labels)

        def __getitem__(self, index: int) -> dict:
            item = {
                key: values[index] for key, values in self._encodings.items()
            }
            item["labels"] = self._labels[index]
            return item

    train_dataset = IntentDataset(train_indices)
    eval_dataset = IntentDataset(eval_indices)
    collator = DataCollatorWithPadding(tokenizer)

    args = TrainingArguments(
        output_dir=str(output_dir / "runs"),
        num_train_epochs=epochs,
        per_device_train_batch_size=batch_size,
        per_device_eval_batch_size=batch_size,
        learning_rate=2e-5,
        weight_decay=0.01,
        eval_strategy="epoch",
        save_strategy="no",
        logging_steps=20,
        seed=seed,
        report_to=[],
        use_cpu=True,
    )

    def compute_metrics(eval_pred):
        logits, truth = eval_pred
        predictions = np.argmax(logits, axis=-1)
        return {"accuracy": accuracy_score(truth, predictions)}

    trainer = Trainer(
        model=model,
        args=args,
        train_dataset=train_dataset,
        eval_dataset=eval_dataset,
        data_collator=collator,
        compute_metrics=compute_metrics,
    )
    trainer.train()

    predictions = trainer.predict(eval_dataset)
    predicted = np.argmax(predictions.predictions, axis=-1)
    report = classification_report(
        [id2label[i] for i in predictions.label_ids],
        [id2label[i] for i in predicted],
        zero_division=0,
    )
    accuracy = accuracy_score(predictions.label_ids, predicted)

    output_dir.mkdir(parents=True, exist_ok=True)
    trainer.save_model(str(output_dir))
    tokenizer.save_pretrained(str(output_dir))
    (output_dir / "label_map.json").write_text(
        __import__("json").dumps(id2label, indent=2), encoding="utf-8"
    )

    return {
        "accuracy": accuracy,
        "report": report,
        "train_samples": len(train_dataset),
        "eval_samples": len(eval_dataset),
        "labels": label_list,
        "output_dir": str(output_dir),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base-model", default="distilbert-base-uncased")
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--epochs", type=float, default=3.0)
    parser.add_argument("--samples-per-class", type=int, default=160)
    parser.add_argument("--batch-size", type=int, default=16)
    parser.add_argument("--max-length", type=int, default=128)
    parser.add_argument("--seed", type=int, default=42)
    options = parser.parse_args()

    print(f"Training {options.base_model} ...")
    result = train(
        base_model=options.base_model,
        output_dir=options.output,
        epochs=options.epochs,
        samples_per_class=options.samples_per_class,
        batch_size=options.batch_size,
        max_length=options.max_length,
        seed=options.seed,
    )
    print(f"\nHeld-out accuracy: {result['accuracy']:.3f} "
          f"({result['eval_samples']} samples)")
    print(f"Train samples:     {result['train_samples']}")
    print(f"Labels:            {', '.join(result['labels'])}")
    print(f"Saved to:          {result['output_dir']}")
    print("\nClassification report:\n")
    print(result["report"])


if __name__ == "__main__":
    main()
