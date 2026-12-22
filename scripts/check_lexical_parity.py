"""Emit fixed coefficients and Python reference scores for the offline Chrome test."""

import json

from subtext_training.lexical import LexicalModel


def main() -> None:
    model = LexicalModel(
        intercept=-0.25,
        weights={
            "landing": (1.0, 4.0),
            "canoe": (-2.0, 1.0),
            "0": (1.0, 2.0),
            "we '": (1.0, 3.0),
            '~" b': (0.5, 2.0),
        },
    )
    threshold = 0.25
    body = "The red boat crossed the river before sunset. " * 7
    endings = ("No familiar features.", "A canoe.", "LANDING landing.", "We’re “Blue” since 2026.")
    scores = {body + end: model.score(body + end) for end in endings}
    serialized = model.export(threshold).decode()
    print(json.dumps({"model": serialized, "threshold": threshold, "scores": scores}))


if __name__ == "__main__":
    main()
